"""Run the adaptive ODE maps through actual sequential and window executors."""
import argparse
from pathlib import Path
import sys
import time

import numpy as np
import torch

from nuts_long import save,save_arrays,sha
from ode_reference import density_and_gradient
from ode_retry_cpu import OdeFailure,proposal_result
from ode_window_maps import Refinement,WindowMaps
from validate_ode_retry import fixture

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'r-package/inst/python'))
from parallelbayes.torch_backend.executors import execute


def run(device, budget, folder, center, observations, kernel, executor, tape, cutoff):
    numerical = Refinement(observations,center,device,budget)
    scale = .01 if kernel=='rwm' else 1e-5
    support = lambda q:q[:,0]>cutoff
    maps = WindowMaps(numerical,kernel,scale,zero_density=support)
    controls = dict(executor=executor,step_size=scale,window=2,max_iter=16,jacobian_clip=1.,
                    atol=1e-10,rtol=1e-10)
    values = tuple(torch.as_tensor(a,dtype=torch.float64,device=device) for a in (center[None],*tape))
    started = time.perf_counter()
    try:
        path,accept,evidence = execute(None,*values,controls,point_maps=maps)
        if device=='cuda':
            torch.cuda.synchronize()
    except OdeFailure as error:
        save(folder/'receipt.json',dict(status='quarantined',passed=False,reason=str(error),
                                        failure=error.attempts,solve_waves=numerical.evidence,
                                        seconds=time.perf_counter()-started))
        return False
    work = time.perf_counter()-started
    path,accept = path.cpu().numpy(),accept.cpu().numpy()
    def oracle(q):
        value,gradient = density_and_gradient(q,observations,center,.30)
        return value,gradient,None,[]
    current = center
    expected, events = [],[]
    for z,u in zip(tape[0][0],tape[1][0],strict=True):
        row = proposal_result(current,z,u,scale,kernel,oracle,zero_density=lambda q:q[0]>cutoff)
        if row['status']!='completed':
            raise RuntimeError('Independent SciPy path is not available')
        current = row['state']
        expected.append(current)
        events.append(row['accept'])
    expected = np.asarray(expected)
    prior = np.concatenate((center[None],path[0,:-1]),axis=0)
    reject = ~accept[0]
    error = float(np.max(np.abs(path[0]-expected))) if np.isfinite(path).all() else None
    mismatches = int(np.count_nonzero(accept[0]!=events))
    self_errors = int(np.count_nonzero(np.any(path[0,reject]!=prior[reject],axis=-1)))
    save_arrays(folder/'path.npz', path=path,accept=accept,reference=expected,reference_accept=events)
    passed = evidence['status']==0 and error is not None and error<=1e-8 and not mismatches and not self_errors
    save(folder/'receipt.json',dict(status='completed' if passed else 'quarantined',passed=passed,
         path_sha256=sha(folder/'path.npz'),support_rejection=not bool(accept[0,1]),
         solver=evidence,solve_waves=numerical.evidence,acceptance_mismatches=mismatches,
         rejection_self_transition_mismatches=self_errors,max_path_error=error,seconds=work))
    return passed


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--device',choices=('cpu','cuda'),required=True)
    p.add_argument('--target',choices=('normal','fast'),required=True)
    args = p.parse_args()
    if args.device=='cuda' and (not torch.cuda.is_available() or 'RTX 5080' not in torch.cuda.get_device_name()):
        raise RuntimeError('Actual RTX 5080 is required')
    torch.set_num_threads(1)
    args.output.mkdir()
    center,observations,_ = fixture(0,args.target=='fast')
    rng = np.random.default_rng(711674)
    noise = rng.normal(0,.2,(1,3,8))
    noise[0,1,0] = 8.
    tape = noise,np.full((1,3),-1.2),np.where(rng.integers(0,2,size=noise.shape)==1,1.,-1.)
    cutoff = center[0]+.008
    data = args.output/'actual-inputs.npz'
    save_arrays(data,center=center,observations=observations,noise=noise,log_uniform=tape[1],directions=tape[2],cutoff=cutoff)
    outcomes = {}
    for kernel,executor in (('rwm','sequential'),('rwm','online_picard'),
                            ('mala','sequential'),('mala','quasi_deer')):
        label = f'{kernel}-{executor}'
        directory = args.output/label
        directory.mkdir()
        outcomes[label] = run(args.device,(40,80,160,320),directory,center,observations,kernel,executor,tape,cutoff)
        print(label,outcomes[label],flush=True)
    failed = args.output/'forced-exhaustion'
    failed.mkdir()
    fail_closed = not run(args.device,(1,2),failed,center,observations,'mala','sequential',tape,cutoff)
    passed = all(outcomes.values()) and fail_closed
    save(args.output/'receipt.json',dict(passed=passed,paths=outcomes,forced_exhaustion_quarantined=fail_closed,
         input_sha256=sha(data),device=args.device,target=args.target,
         scope='three-step adaptive ODE fixed tape with explicit restricted-support fixture',
         production_target=False,qualification_count=0))
    if not passed:
        raise SystemExit('Adaptive window path checks failed')


if __name__=='__main__':
    main()
