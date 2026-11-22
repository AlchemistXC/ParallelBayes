"""Batched native torch ODE maps with a deterministic numerical failure policy."""
import time

import numpy as np
import torch

from ode_candidate import OdeCandidate
from ode_retry_cpu import OdeFailure


class Refinement:
    """The same pointwise accuracy criteria and budgets apply to every wave."""
    def __init__(self, obs, center, device, budgets=(40,80,160,320)):
        self.target = OdeCandidate(obs,center,device=device,prior_scale=.30)
        self.device = self.target.center.device
        self.budgets = budgets
        self.evidence = []

    def evaluate(self, q, substeps, direction=None):
        self.target.substeps = substeps
        q = q.detach().requires_grad_(True)
        states = self.target.trajectory(q)
        standardized = (self.target.observations-states)*torch.exp(-q[...,None,6:])
        value = (-standardized.square().sum(dim=(-2,-1))/2-21*q[...,6:].sum(dim=-1)
                 -((q-self.target.center)/.30).square().sum(dim=-1)/2)
        grad, = torch.autograd.grad(value.sum(),q,create_graph=direction is not None)
        hv = None
        if direction is not None:
            hv, = torch.autograd.grad((grad*direction).sum(),q)
        return value.detach(),grad.detach(),states.detach(),None if hv is None else hv.detach()

    def solve(self, q, *, return_states=False):
        if q.ndim!=2 or q.shape[1]!=8 or q.device!=self.device or q.dtype!=torch.float64:
            raise ValueError('Expected a native float64 batch of eight log coordinates')
        if not bool(torch.isfinite(q).all()):
            raise OdeFailure([dict(reason='nonfinite coordinates')])
        n = len(q)
        todo = torch.arange(n,device=self.device)
        value = torch.empty(n,dtype=q.dtype,device=self.device)
        grad = torch.empty_like(q)
        chosen = torch.full((n,),-1,dtype=torch.int64,device=self.device)
        selected_states = q.new_empty((n,21,2)) if return_states else None
        prior = None
        records = []
        for budget in self.budgets:
            started = time.perf_counter()
            y,g,s,_ = self.evaluate(q[todo],budget)
            finite = torch.isfinite(y)&torch.isfinite(g).all(-1)&torch.isfinite(s).all((-1,-2))
            accept = torch.zeros_like(finite)
            if prior is not None:
                old_y,old_g,old_s,old_valid = prior
                accuracy = torch.stack(((s-old_s).abs().amax((-1,-2))/1e-6,(y-old_y).abs()/1e-5,
                    ((g-old_g).abs()/(1e-6+1e-5*g.abs())).amax(-1)),dim=-1)
                accept = finite & old_valid & (accuracy<=1).all(-1)
            else:
                accuracy = None
            yes,no = todo[accept],~accept
            value[yes],grad[yes],chosen[yes] = y[accept],g[accept],budget
            if return_states:
                selected_states[yes] = s[accept]
            on_cpu = None if accuracy is None else np.where(
                torch.isfinite(accuracy).cpu().numpy(),accuracy.cpu().numpy(),np.inf)
            records.append(dict(budget=budget,points=todo.cpu().tolist(),passed=yes.cpu().tolist(),
                         finite=finite.cpu().tolist(),normalized=None if on_cpu is None else
                           [[float(x) if np.isfinite(x) else None for x in row] for row in on_cpu],
                         seconds=time.perf_counter()-started))
            todo = todo[no]
            if todo.numel()==0:
                self.evidence.append(records)
                return (value,grad,selected_states,chosen) if return_states else (value,grad,chosen)
            prior = (y[no],g[no],s[no],finite[no])
        self.evidence.append(records)
        raise OdeFailure(records)

    def hvp(self,q,v,chosen):
        result = torch.empty_like(q)
        for budget in self.budgets:
            mask = chosen==budget
            if bool(mask.any()):
                _,_,_,hv = self.evaluate(q[mask],budget,v[mask])
                result[mask] = hv
        if not bool(torch.isfinite(result).all()):
            raise OdeFailure([dict(reason='nonfinite HVP on selected solve')])
        return result


class WindowMaps:
    def __init__(self, solve, kernel, scale, zero_density=None):
        if kernel not in ('mala','rwm'):
            raise ValueError('Unknown MH kernel')
        self.solve, self.kernel, self.scale, self.zero_density = solve,kernel,scale,zero_density

    def hard(self,q,z,u,scale):
        if scale!=self.scale:
            raise ValueError('Window scale differs')
        return self._map(q,z,u,None)

    def linearized(self,q,z,u,v):
        return self._map(q,z,u,v)

    def _map(self,q,z,u,v):
        frame = q.shape
        q,z,u = q.reshape(-1,8),z.reshape(-1,8),u.flatten()
        if v is not None:
            v = v.reshape(-1,8)
        if self.zero_density and bool(self.zero_density(q).any()):
            raise OdeFailure([dict(reason='current point outside explicit mathematical support')])
        lp,g,level = self.solve.solve(q)
        h = self.scale
        y = q+h*z if self.kernel=='rwm' else q+h*g+(2*h)**.5*z
        if not bool(torch.isfinite(y).all()):
            raise OdeFailure([dict(reason='nonfinite proposal')])
        zero = self.zero_density(y) if self.zero_density else torch.zeros_like(lp,dtype=torch.bool)
        ok = ~zero
        ratio = torch.full_like(lp,-torch.inf)
        tangent = v.clone() if v is not None else None
        if bool(ok.any()):
            y_ok,q_ok,g_ok = y[ok],q[ok],g[ok]
            lp2,g2,level2 = self.solve.solve(y_ok)
            r = lp2-lp[ok]
            if self.kernel=='mala':
                fwd,rev = y_ok-q_ok-h*g_ok,q_ok-y_ok-h*g2
                r -= (rev.square().sum(-1)-fwd.square().sum(-1))/(4*h)
            if not bool(torch.isfinite(r).all()):
                raise OdeFailure([dict(reason='nonfinite ratio within support')])
            ratio[ok] = r
            if v is not None:
                v_ok = v[ok]
                dy = v_ok
                derivative = ((g2-g_ok)*v_ok).sum(-1)
                if self.kernel=='mala':
                    hv = self.solve.hvp(q_ok,v_ok,level[ok])
                    dy = v_ok+h*hv
                    hv2 = self.solve.hvp(y_ok,dy,level2)
                    d_rev,d_fwd = v_ok-dy-h*hv2,dy-v_ok-h*hv
                    derivative = ((g2*dy-g_ok*v_ok).sum(-1)
                                  -((rev*d_rev-fwd*d_fwd).sum(-1)/(2*h)))
                accept_ok = (u[ok]<r)[:,None]
                smooth = torch.sigmoid(r-u[ok])
                tangent[ok] = torch.where(accept_ok,dy,v_ok)+(y_ok-q_ok)*(
                    smooth*(1-smooth)*derivative)[:,None]
        accept = u<ratio
        hard = torch.where(accept[:,None],y,q).reshape(frame)
        if tangent is not None:
            if not bool(torch.isfinite(tangent).all()):
                raise OdeFailure([dict(reason='nonfinite transition tangent')])
            return hard,tangent.reshape(frame)
        return hard,accept.reshape(frame[:-1]),torch.ones_like(accept).reshape(frame[:-1])
