"""Audited synthetic CPU ODE primary/retry/fallback and MH outcome cases."""
import argparse
from pathlib import Path
import time

import numpy as np

from nuts_long import save, save_arrays, sha
from ode_reference import density_and_gradient, states_and_sensitivities
from ode_retry_cpu import ATTEMPTS, SolveAttempt, proposal_result, value_gradient


def fixture(rep, fast=False):
    rng = np.random.default_rng(np.random.SeedSequence([20261122,829037,rep,int(fast)]))
    center = np.log(np.r_[np.array([.5,.025,.75,.025])*(2 if fast else 1),[24.,12.,.2,.2]])
    exact,_ = states_and_sensitivities(center)
    observations = exact + rng.normal(0,.2,exact.shape)
    return center,observations,rng.normal(0,.015,(4,8))+center


def difference(q, direction, gradient, h):
    return (-gradient(q+2*h*direction)+8*gradient(q+h*direction)
            -8*gradient(q-h*direction)+gradient(q-2*h*direction))/(12*h)


def static(fast, root, *, fallback_only=False):
    center,observations,starts = fixture(0,fast)
    points = np.stack([center,*(center+.1*np.eye(8)),*(center-.1*np.eye(8)),*starts])
    directions = np.array([[1,-1,1,-1,0,0,0,0],[0,0,0,0,1,-1,0,0],[1,1,-1,1,-1,1,1,-1]],dtype=float)
    directions /= np.linalg.norm(directions,axis=1,keepdims=True)
    save_arrays(root/'inputs.npz',center=center,observations=observations,points=points,directions=directions)
    def evaluate(q):
        if fallback_only:
            return value_gradient(q,observations,center,.30,(ATTEMPTS[2],))
        return value_gradient(q,observations,center,.30)
    def refgrad(q):
        return density_and_gradient(q,observations,center,.30)[1]
    origin = evaluate(center)[0]
    ref_origin = density_and_gradient(center,observations,center,.30)[0]
    receipts,raw = [],[]
    for index,q in enumerate(points):
        start = time.perf_counter()
        value,gradient,states,attempts = evaluate(q)
        expected_state,_ = states_and_sensitivities(q)
        expected_value,expected_gradient = density_and_gradient(q,observations,center,.30)
        hv_max,ref_max = 0.,0.
        hessian_vectors,reference_vectors = [],[]
        for v in directions:
            candidate = difference(q,v,lambda z:evaluate(z)[1],5e-5)
            expected = difference(q,v,refgrad,5e-5)
            hessian_vectors.append(candidate)
            reference_vectors.append(expected)
            tol = 1e-5+1e-4*np.abs(expected)
            hv_max = max(hv_max,float(np.max(np.abs((candidate-expected)/tol))))
            ref_max = max(ref_max,float(np.max(np.abs((difference(q,v,refgrad,1e-4)-expected)/tol))))
        row = dict(index=index,state_error=float(np.max(np.abs(states-expected_state))),
                   density_delta_error=float(abs((value-origin)-(expected_value-ref_origin))),
                   gradient_normalized=float(np.max(np.abs(gradient-expected_gradient)/(1e-6+1e-5*np.abs(expected_gradient)))),
                   hvp_normalized=hv_max, reference_hvp_stability=ref_max, attempts=attempts,
                   seconds=time.perf_counter()-start)
        row['passed'] = bool(row['state_error']<=1e-6 and row['density_delta_error']<=1e-5
                             and row['gradient_normalized']<=1 and hv_max<=1 and ref_max<=.1)
        receipts.append(row)
        raw.append((value,gradient,states,np.stack(hessian_vectors),
                    expected_value,expected_gradient,expected_state,np.stack(reference_vectors)))
    names = ('density','gradient','states','hessian_vectors',
             'oracle_density','oracle_gradient','oracle_states','oracle_hessian_vectors')
    save_arrays(root/'outputs.npz',**{key:np.stack(block) for key,block in zip(names,zip(*raw,strict=True),strict=True)})
    save(root/'static.json',dict(points=receipts,passed=all(row['passed'] for row in receipts),
                                  input_sha256=sha(root/'inputs.npz'),outputs_sha256=sha(root/'outputs.npz')))
    return receipts


def forced_outcomes(root):
    center,obs,_ = fixture(0)
    # Failure budgets are injected only in this test. The mathematical zero
    # comes from a separate restricted-support fixture, not from solver failure.
    def baseline(q):
        return value_gradient(q,obs,center,.30)
    short = SolveAttempt('DOP853',1)
    def retry(q):
        return value_gradient(q,obs,center,.30,(short,ATTEMPTS[1]))
    def always_fail(q):
        return value_gradient(q,obs,center,.30,(short,SolveAttempt('RK45',1)))
    cutoff = center[0]+.005
    bound = lambda q:q[0]>cutoff
    pressure = np.zeros(8); pressure[0]=4.
    mild = np.linspace(-.20,.20,8)
    save_arrays(root/'branch-inputs.npz',center=center,observations=obs,zero_noise=pressure,
                mild_noise=mild,log_uniform=-1.2,cutoff=cutoff)
    out = []
    for kernel,scale in (('rwm',.01),('mala',1e-5)):
        zero = proposal_result(center,pressure,-1.2,scale,kernel,baseline,zero_density=bound)
        normal = proposal_result(center,mild,-1.2,scale,kernel,baseline)
        ok = proposal_result(center,mild,-1.2,scale,kernel,retry)
        fail = proposal_result(center,mild,-1.2,scale,kernel,
                               lambda q:baseline(q) if np.array_equal(q,center) else always_fail(q))
        out.append(dict(kernel=kernel,zero=zero,recovered=ok,failed=fail,
             passed=bool(zero['reason']=='strict_zero_density' and zero['accept'] is False
                         and np.array_equal(zero['state'],center) and len(zero['records'])==1
                         and ok['status']==normal['status']=='completed' and ok['accept']==normal['accept']
                         and np.array_equal(ok['state'],normal['state'])
                         and all([p['status'] for p in r['attempts']]==['failed','completed'] for r in ok['records'])
                         and fail['status']=='failed' and fail['accept'] is None and fail['state'] is None
                         and len(fail['failed_attempts'])==2)))
    # Exercise the independent fallback method at the same error standard.
    v,g,states,rows = value_gradient(center,obs,center,.30,(short,ATTEMPTS[2]))
    rv,rg,refstate,_ = baseline(center)
    fallback = dict(attempts=rows,state_error=float(np.max(np.abs(states-refstate))),
                    density_error=abs(v-rv),gradient_error=float(np.max(np.abs(g-rg))))
    fallback['passed'] = fallback['state_error']<=1e-6 and fallback['density_error']<=1e-5 and np.all(
        np.abs(g-rg)<=1e-6+1e-5*np.abs(rg))
    for row in out:
        for branch in ('zero','recovered','failed'):
            for key,value in row[branch].items():
                if isinstance(value,np.ndarray):
                    row[branch][key] = value.tolist()
    fallback['passed'] = bool(fallback['passed'])
    save(root/'branch-checks.json',dict(cases=out,fallback=fallback,
        explicit_support='separate restricted proxy test only; the ordinary log-coordinate proxy has no finite cutoff',
        passed=all(r['passed'] for r in out) and fallback['passed']))
    return all(r['passed'] for r in out) and fallback['passed']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    outcomes = {}
    for name,fast,fallback in (('normal',False,False),('fast',True,False),
                              ('normal-fallback',False,True),('fast-fallback',True,True)):
        root = args.output/name
        root.mkdir()
        result = static(fast,root,fallback_only=fallback)
        outcomes[name] = dict(passed=sum(r['passed'] for r in result),failed=sum(not r['passed'] for r in result))
        print(name, outcomes[name], flush=True)
    branches = forced_outcomes(args.output)
    passed = branches and all(item==dict(passed=21,failed=0) for item in outcomes.values())
    save(args.output/'receipt.json',dict(scope='synthetic CPU adaptive ODE validation',device='cpu',passed=passed,
         static=outcomes,branches=branches,solver_sha256=sha(Path(__file__).with_name('ode_retry_cpu.py')),
         numerical_sources={key:sha(Path(__file__).with_name(key)) for key in ('ode_reference.py','ode_retry_cpu.py')},
         eligible_for_torch_cuda_vectorized_sampler=False))
    if not passed:
        raise SystemExit('ODE numerical development qualification failed')


if __name__=='__main__':
    main()
