"""Native torch pointwise refinement, including a bounded CUDA MALA comparison."""
import argparse
from pathlib import Path
import time

import numpy as np
import torch

from nuts_long import save, save_arrays, sha
from ode_candidate import OdeCandidate
from ode_reference import density_and_gradient, states_and_sensitivities
from ode_retry_cpu import OdeFailure, proposal_result
from validate_ode_retry import difference, fixture


class DeviceRefinement:
    """Development candidate for a scalar point, outside vmap/graph capture."""
    def __init__(self, obs, center, device):
        self.ode = OdeCandidate(obs,center,device=device,prior_scale=.30)
        self.device = self.ode.center.device

    def sync(self):
        if self.device.type=='cuda':
            torch.cuda.synchronize(self.device)

    def point(self, coordinates, substeps, direction=None):
        self.ode.substeps = substeps
        q = torch.tensor(coordinates, dtype=torch.float64, device=self.device, requires_grad=True)
        states = self.ode.trajectory(q)
        standardized = (self.ode.observations-states)*torch.exp(-q[6:])
        value = (-standardized.square().sum()/2 -21*q[6:].sum()
                 -((q-self.ode.center)/.30).square().sum()/2)
        gradient, = torch.autograd.grad(value,q,create_graph=direction is not None)
        hv = None
        if direction is not None:
            force = torch.as_tensor(direction,dtype=torch.float64,device=self.device)
            hv, = torch.autograd.grad(torch.dot(gradient,force),q)
            hv = hv.detach().cpu().numpy()
        self.sync()
        return float(value.detach().cpu()),gradient.detach().cpu().numpy(),states.detach().cpu().numpy(),hv

    def solve(self, q, budgets=(40,80,160,320)):
        if any(type(n) is not int or n<1 for n in budgets) or tuple(sorted(set(budgets)))!=budgets:
            raise ValueError('Expected increasing positive refinement budgets')
        old = None
        rows = []
        for budget in budgets:
            start = time.perf_counter()
            value,gradient,states,_ = self.point(q,budget)
            finite = np.isfinite(value) and np.isfinite(gradient).all() and np.isfinite(states).all()
            sample = (value,gradient,states)
            errors = None
            if finite and old is not None:
                previous,prev_grad,prev_state = old
                # Comparing successive refinements conservatively uses the full
                # change, without dividing by an assumed leading-order constant.
                errors = dict(state=float(np.max(np.abs(prev_state-states))/1e-6),
                              value=abs(value-previous)/1e-5,
                              gradient=float(np.max(np.abs(gradient-prev_grad)/(1e-6+1e-5*np.abs(gradient)))))
            done = errors is not None and max(errors.values())<=1.
            rows.append(dict(substeps=budget, finite=bool(finite), normalized_refinement_errors=errors,
                             status='completed' if done else 'recompute',
                             seconds=time.perf_counter()-start))
            if done:
                return value,gradient,states,rows
            old = sample if finite else None
        raise OdeFailure(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--device',choices=('cpu','cuda'),required=True)
    args = p.parse_args()
    if args.device=='cuda' and (not torch.cuda.is_available() or 'RTX 5080' not in torch.cuda.get_device_name(0)):
        raise RuntimeError('Expected the native RTX 5080')
    torch.set_num_threads(1)
    args.output.mkdir()
    receipts = []
    for fast in (False,True):
        center,obs,_ = fixture(0,fast)
        direction = np.array([1,-1,1,-1,1,-1,1,-1],dtype=float)/np.sqrt(8)
        rng = np.random.default_rng(np.random.SeedSequence([20261122,7676,int(fast)]))
        # A small move with fixed actual noise, finite proposal and independent oracle.
        z = rng.normal(size=8)*.15
        logu = -1.2
        folder = args.output/('fast' if fast else 'normal')
        folder.mkdir()
        save_arrays(folder/'inputs.npz',center=center,obs=obs,direction=direction,noise=z,log_uniform=logu)
        target = DeviceRefinement(obs,center,args.device)
        started = time.perf_counter()
        try:
            val,grad,states,solve = target.solve(center)
            exact,gradient = density_and_gradient(center,obs,center,.30)
            expected_states,_ = states_and_sensitivities(center)
            _,_,_,hv = target.point(center,solve[-1]['substeps'],direction)
            ref = lambda q:density_and_gradient(q,obs,center,.30)[1]
            expected_hv = difference(center,direction,ref,5e-5)
            state_error = float(np.max(np.abs(states-expected_states)))
            density_error = abs(val-exact)
            gradient_error = float(np.max(np.abs(grad-gradient)/(1e-6+1e-5*np.abs(gradient))))
            hv_error = float(np.max(np.abs(hv-expected_hv)/(1e-5+1e-4*np.abs(expected_hv))))
            def oracle(q):
                v,g = density_and_gradient(q,obs,center,.30)
                return v,g,None,[]
            dev = proposal_result(center,z,logu,1e-5,'mala',target.solve)
            independent = proposal_result(center,z,logu,1e-5,'mala',oracle)
            path_error = float(np.max(np.abs(dev['state']-independent['state']))) if dev['state'] is not None else None
            passed = (state_error<=1e-6 and density_error<=1e-5 and gradient_error<=1 and hv_error<=1
                      and dev['status']=='completed' and dev['accept']==independent['accept']
                      and path_error is not None and path_error<=1e-8)
            save_arrays(folder/'states-and-path.npz',states=states,reference_states=expected_states,
                        gradient=grad,reference_gradient=gradient,hessian_vector=hv,
                        reference_hessian_vector=expected_hv,
                        path=dev['state'] if dev['state'] is not None else np.empty(0),reference=independent['state'])
            row = dict(passed=passed,selected=solve[-1]['substeps'],solver_attempts=solve,
                       state_error=state_error,density_error=density_error,gradient_normalized=gradient_error,
                       hvp_normalized=hv_error,mala_path_error=path_error,
                       mala_accept=dev['accept'],reference_accept=independent['accept'],
                       proposal_records=dev['records'],failed_attempts=dev.get('failed_attempts',[]))
        except OdeFailure as error:
            row = dict(passed=False,error=str(error),solver_attempts=error.attempts)
        row.update(target=folder.name,elapsed_seconds=time.perf_counter()-started,
                   input_sha256=sha(folder/'inputs.npz'))
        save(folder/'receipt.json',row)
        print(row['target'],row['passed'],flush=True)
        receipts.append(row)
    passed = all(row['passed'] for row in receipts)
    save(args.output/'receipt.json',dict(scope='scalar native torch refinement and MALA check',
         device=args.device,gpu=torch.cuda.get_device_name(0) if args.device=='cuda' else None,
         torch_version=torch.__version__,passed=passed,rows=receipts,
         vectorized_window_executor_validated=False))
    if not passed:
        raise SystemExit('ODE pointwise device refinement failed')


if __name__=='__main__':
    main()
