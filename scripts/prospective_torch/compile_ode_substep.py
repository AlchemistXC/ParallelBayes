"""Native Inductor feasibility for one RK4 substep of the normal synthetic ODE."""
import argparse
import os
from pathlib import Path
import time
import traceback

import numpy as np
import torch

from nuts_long import save,save_arrays,sha
from ode_candidate import OdeCandidate
from validate_ode_retry import fixture


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    args = p.parse_args()
    if not torch.cuda.is_available() or 'RTX 5080' not in torch.cuda.get_device_name(0):
        raise RuntimeError('Requires RTX 5080')
    args.output.mkdir()
    os.environ['TORCHINDUCTOR_CACHE_DIR'] = str((args.output/'cache-inductor').resolve())
    os.environ['TRITON_CACHE_DIR'] = str((args.output/'cache-triton').resolve())
    torch._dynamo.config.suppress_errors = False
    center,observations,_ = fixture(0)
    step = 1/80
    direction = np.array([1,-1,1,-1,-1,1.],dtype=float)/np.sqrt(6)
    save_arrays(args.output/'inputs.npz',center=center,observations=observations,
                direction=direction,rk_substep=step)

    def rk(q):
        rates, state = q[:4].exp(),q[4:6]
        rhs = OdeCandidate._rhs
        a = rhs(state,rates)
        b = rhs(state+a*(step/2),rates)
        c = rhs(state+b*(step/2),rates)
        d = rhs(state+c*step,rates)
        return state+(a+2*b+2*c+d)*(step/6)

    def both(q,v):
        return torch.func.jvp(rk,(q,),(v,))

    def cpu_formula(z):
        a,b,g,d = np.exp(z[:4])
        def rhs(u):
            x,y = np.exp(u)
            return np.array((a-b*y,d*x-g))
        q = z[4:6]
        k1 = rhs(q)
        k2 = rhs(q+k1*step/2)
        k3 = rhs(q+k2*step/2)
        k4 = rhs(q+k3*step)
        return q+step*(k1+2*k2+2*k3+k4)/6

    q,v = [torch.as_tensor(x,dtype=torch.float64,device='cuda') for x in (center[:6],direction)]
    expected = cpu_formula(center[:6])
    h = 1e-4
    oracle_jvp = (-cpu_formula(center[:6]+2*h*direction)+8*cpu_formula(center[:6]+h*direction)
                  -8*cpu_formula(center[:6]-h*direction)+cpu_formula(center[:6]-2*h*direction))/(12*h)
    runs = []
    answer = dict(scope='one RK4 substep and directional derivative; partial compiler coverage',
                  eager_native=False,actual_compile_attempt=False,input_sha256=sha(args.output/'inputs.npz'),
                  device=torch.cuda.get_device_name(0),runs=runs,full_ode_path_compiled=False)
    compiled = None
    for name in ('eager','cold','reused'):
        torch.cuda.synchronize()
        start = time.perf_counter()
        try:
            if name=='cold':
                answer['actual_compile_attempt'] = True
                compiled = torch.compile(both,backend='inductor',fullgraph=True)
            state,jvp = (both if name=='eager' else compiled)(q,v)
            torch.cuda.synchronize()
            wall = time.perf_counter()-start
            state,jvp = state.cpu().numpy(),jvp.cpu().numpy()
            status = bool(np.allclose(state,expected,atol=1e-11,rtol=1e-11) and
                          np.allclose(jvp,oracle_jvp,atol=1e-8,rtol=1e-8))
            save_arrays(args.output/f'{name}.npz',state=state,jvp=jvp,
                        oracle_state=expected,oracle_jvp=oracle_jvp)
            runs.append(dict(name=name,seconds=wall,passed=status))
            if name=='eager':
                answer['eager_native'] = status
        except Exception as error:
            (args.output/f'{name}-error.log').write_text(traceback.format_exc(),encoding='utf-8')
            runs.append(dict(name=name,seconds=time.perf_counter()-start,
                             passed=False,error_type=type(error).__name__,error=str(error)))
            break
    answer['passed'] = len(runs)==3 and all(x['passed'] for x in runs)
    save(args.output/'receipt.json',answer)
    if not answer['passed']:
        raise SystemExit('Partial ODE compiler candidate did not pass')


if __name__=='__main__':
    main()
