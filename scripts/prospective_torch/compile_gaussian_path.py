"""Bounded native full-path compilation of selected solver regions, one Gaussian fixture."""
import argparse
import os
from pathlib import Path
import time
import traceback

import numpy as np
import torch

from gaussian_cost import DenseGaussian, inputs
from nuts_long import save, save_arrays, sha
from parallelbayes.reference import Model, numpy_reference
from parallelbayes.torch_backend.executors import execute
from parallelbayes.torch_backend.kernels import transition


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--executor',choices=('sequential','quasi_deer'),required=True)
    p.add_argument('--steps',type=int,choices=(16,1024),default=1024)
    args = p.parse_args()
    if not torch.cuda.is_available() or 'RTX 5080' not in torch.cuda.get_device_name(0):
        raise RuntimeError('Expected native RTX 5080')
    args.output.mkdir()
    os.environ['TORCHINDUCTOR_CACHE_DIR'] = str((args.output/'cache-inductor').resolve())
    os.environ['TRITON_CACHE_DIR'] = str((args.output/'cache-triton').resolve())
    os.environ['TORCHINDUCTOR_COMPILE_THREADS'] = '1'
    torch._dynamo.config.suppress_errors = False
    d, rows, scale = 128, 256, .001
    x,y,_,_ = inputs(d,rows)
    q0 = np.zeros((4,d))
    rng = np.random.default_rng(np.random.SeedSequence([20261122,28731]))
    shape = (4,args.steps,d)
    z = rng.standard_normal(shape)
    logu = np.log(1-rng.random(shape[:2]))
    v = np.where(rng.integers(0,2,size=shape)==1,1.,-1.)
    save_arrays(args.output/'inputs.npz',design=x,response=y,initial=q0,
                noise=z,log_uniform=logu,directions=v)
    dense = DenseGaussian(x,y,'cuda')
    precision, linear = x.T@x+np.eye(d),x.T@y
    def lp(q):
        return float(q@linear-.5*q@precision@q)
    model = Model({},d,lp,lp,lambda q:linear-precision@q,np.asarray,[])
    ref = [numpy_reference(model,'mala',q,zz,uu,scale) for q,zz,uu in zip(q0,z,logu,strict=True)]
    expected, events = (np.stack(values) for values in zip(*ref,strict=True))
    arrays = tuple(torch.as_tensor(a,dtype=torch.float64,device='cuda') for a in (q0,z,logu,v))
    c = dict(executor=args.executor,step_size=scale,window=32,atol=1e-10,rtol=1e-10,
             jacobian_clip=1.,max_iter=2048)
    t = transition(dense.log_density,'mala')
    # The same compiled callable is reused when execute() reconstructs its closures.
    compiled = {}
    def optimization(name,func):
        if name not in compiled:
            compiled[name] = torch.compile(func,backend='inductor',fullgraph=True)
        return compiled[name]

    result = dict(scope='development Gaussian full path; compiled solver regions, Python round control retained',
                  device=torch.cuda.get_device_name(0), executor=args.executor, steps=args.steps,
                  input_sha256=sha(args.output/'inputs.npz'), runs=[], fullgraph_regions=True,
                  planned_profiler_count=0)
    for state,optimize in (('eager',None),('cold',optimization),('reused',optimization)):
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        try:
            path,accept,obs = execute(t,*arrays,c,optimize=optimize)
            torch.cuda.synchronize()
            elapsed = time.perf_counter()-start
            path, accept = path.cpu().numpy(),accept.cpu().numpy()
            save_arrays(args.output/f'{state}.npz',path=path,accept=accept)
            curve = np.abs(path-expected)/(1e-8+1e-8*np.abs(expected))
            error = float(curve.max()) if np.isfinite(curve).all() else None
            mismatch = int(np.count_nonzero(accept!=events))
            self_moves = int(np.count_nonzero(np.any(path[~accept] != np.concatenate(
                 (q0[:,None],path[:,:-1]),axis=1)[~accept],axis=-1)))
            passed = (obs['status']==0 and error is not None and error<=1 and not mismatch and not self_moves)
            result['runs'].append(dict(name=state,passed=passed,seconds=elapsed,max_normalized_error=error,
                 acceptance_mismatches=mismatch,rejection_self_transition_mismatches=self_moves,
                 solver_status=obs['status'],forward_evals=obs['forward_evals'],jvp_evals=obs['jvp_evals'],
                 observed_host_reads=obs['host_scalar_reads'],host_wait_seconds=obs['host_scalar_wait_seconds'],
                 peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated(),path_sha256=sha(args.output/f'{state}.npz')))
        except Exception as error:
            (args.output/f'{state}-error.log').write_text(traceback.format_exc(),encoding='utf-8')
            result['runs'].append(dict(name=state,passed=False,seconds=time.perf_counter()-start,
                                       error_type=type(error).__name__,reason=str(error)))
            break
    result.update(attempted_compile_regions=list(compiled),
                  passed=len(result['runs'])==3 and all(row['passed'] for row in result['runs']))
    save(args.output/'receipt.json',result)
    if not result['passed']:
        raise SystemExit('Compile comparison did not pass; original eager/compile evidence retained')


if __name__=='__main__':
    main()
