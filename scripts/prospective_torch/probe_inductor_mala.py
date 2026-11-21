"""Probe native CUDA Inductor on a single fixed Gaussian MALA map."""
import argparse
from importlib.util import find_spec
import json
import os
from pathlib import Path
import time
import traceback

import numpy as np
import torch

from gaussian_cost import build
from parallelbayes.torch_backend.kernels import transition


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    if not torch.cuda.is_available() or 'RTX 5080' not in torch.cuda.get_device_name(0):
        raise RuntimeError('Requires the native RTX 5080')
    os.environ['TORCHINDUCTOR_CACHE_DIR'] = str((args.output / 'inductor-cache').resolve())
    torch._dynamo.config.suppress_errors = False
    target, (x, y, diagonal, linear) = build(128, 256, 'cuda')
    coords = np.linspace(-.3, .3, 128)
    noise = np.linspace(.6, -.6, 128)
    tensors = [torch.as_tensor(value, dtype=torch.float64, device='cuda') for value in (coords, noise, -.5)]
    with (args.output / 'inputs.npz').open('xb') as stream:
        np.savez(stream, design=x, response=y, diagonal=diagonal, linear=linear,
                 q=coords, noise=noise, log_uniform=-.5, step_size=1e-6)
    step = transition(target.log_density, 'mala')

    def evaluate(q, z, u):
        return step(q, z, u, 1e-6)

    def run(function):
        torch.cuda.synchronize()
        start = time.perf_counter()
        result = function(*tensors)
        torch.cuda.synchronize()
        return result, time.perf_counter() - start

    eager, eager_time = run(evaluate)
    with (args.output / 'eager.npz').open('xb') as stream:
        np.savez(stream, path=eager[0].cpu().numpy(), accept=eager[1].cpu().numpy(), finite=eager[2].cpu().numpy())
    row = dict(scope='single Gaussian MALA map; compiler feasibility, not a qualification call',
               device=torch.cuda.get_device_name(0), torch=torch.__version__, cuda=torch.version.cuda,
               triton_importable=find_spec('triton') is not None, fullgraph=True, suppress_errors=False,
               eager_seconds=eager_time, cold_seconds=None, reused_seconds=None, status='failed')
    started = time.perf_counter()
    try:
        compiled = torch.compile(evaluate, backend='inductor', fullgraph=True)
        initial, _ = run(compiled)
        row['cold_seconds'] = time.perf_counter() - started
        cached, row['reused_seconds'] = run(compiled)
        for name, values in (('inductor-first', initial), ('inductor-reused', cached)):
            with (args.output / f'{name}.npz').open('xb') as stream:
                np.savez(stream, path=values[0].cpu().numpy(), accept=values[1].cpu().numpy(), finite=values[2].cpu().numpy())
            if not (torch.allclose(eager[0], values[0], atol=1e-8, rtol=1e-8) and
                    torch.equal(eager[1], values[1]) and torch.equal(eager[2], values[2])):
                raise ValueError('Compiled map output differs from eager output')
        row['status'] = 'completed'
    except Exception as error:
        row.update(error_type=type(error).__name__, error=str(error), failed_seconds=time.perf_counter()-started)
        (args.output / 'compile-error.log').write_text(traceback.format_exc(), encoding='utf-8')
    (args.output / 'receipt.json').write_text(json.dumps(row, indent=2), encoding='utf-8')
    if row['status'] != 'completed':
        raise SystemExit('Native Inductor MALA probe failed; eager output retained')


if __name__ == '__main__':
    main()
