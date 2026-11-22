"""Native float64 first-use worker for the sealed synthetic ODE, with raw solve evidence."""

from functools import partial
import json
import time

import numpy as np
import torch

from gaussian_first_use import arguments, configure_device, run_workflow, verify_policy
from gaussian_evidence import json_read, source_array
from nuts_long import r_diagnostics, save
from ode_proxy_inputs import FILES, declaration, frame
from ode_proxy_replay import reference
from ode_retry_cpu import OdeFailure
from ode_window_maps import Refinement, WindowMaps
from parallelbayes.torch_backend.executors import PointMapError
from parallelbayes.torch_backend.sampling import sample


# Bound live autograd graphs in one map, including wide windows with four chains.
POINT_CHUNK = 16


class WaveJournal:
    def __init__(self, stream):
        self.stream = stream
        self.phase = None

    def append(self, waves):
        normal_count = sum(len(row['points']) for row in waves)
        entry = dict(phase=self.phase, refinement_evaluations=normal_count, waves=waves)
        self.stream.write(json.dumps(entry, allow_nan=False, separators=(',', ':')) + '\n')
        self.stream.flush()


class BoundedRefinement(Refinement):
    def evaluate(self, q, substeps, direction=None):
        if len(q) <= POINT_CHUNK:
            return super().evaluate(q, substeps, direction)
        outputs = []
        for offset in range(0, len(q), POINT_CHUNK):
            part = slice(offset, offset + POINT_CHUNK)
            v = None if direction is None else direction[part]
            outputs.append(super().evaluate(q[part], substeps, v))
        return tuple(None if values[0] is None else torch.cat(values) for values in zip(*outputs, strict=True))


class AuditedMaps(WindowMaps):
    def _map(self, q, z, u, v):
        try:
            return super()._map(q, z, u, v)
        except OdeFailure as exc:
            evidence = dict(failed_solves=exc.attempts, mapped_states=q.detach().cpu().tolist(),
                            linearized=v is not None)
            raise PointMapError(str(exc), evidence) from exc


def check_manifest(args, manifest):
    role = manifest['scope'].removeprefix('ode_proxy_')
    expected = declaration(role, manifest['model'], manifest['retained'], manifest['replicate'])
    if {key: value for key, value in manifest.items() if key != 'files'} != expected or set(manifest['files']) != FILES:
        raise ValueError('The synthetic ODE declaration or its files differ')
    if role != 'qualification':
        if args.qualification_task or args.arm in ('first_use', 'short_race'):
            raise ValueError('Development inputs cannot run an ODE qualification arm')
        return
    matching = [(row['task_id'], row['device'], row['kernel'], row['arm'])
                for group in frame()[manifest['batch']] for row in group['tasks']
                if row['task_id'] in manifest['task_ids']]
    if (args.preprobe_window or (args.qualification_task, args.device, args.kernel, args.arm) not in matching):
        raise ValueError('The call is outside the prespecified synthetic ODE qualification assignment')


def run_native(model, config, tape, *, maps, journal, call_numbers):
    call = next(call_numbers)
    journal.phase = dict(call=call, draws=config['draws'], executor=config['executor'], window=config['window'],
                         iteration_limit=config['max_iter'])
    return sample(model, config, tape, point_maps=maps)


def deliver(draws, names, directory, rscript, *, solver):
    import itertools
    solver.evidence.phase = 'retained_estimands'
    flat = torch.as_tensor(draws.reshape(-1, 8), dtype=torch.float64, device=solver.device)
    endpoints = []
    try:
        for block in flat.split(POINT_CHUNK):
            _, _, states, _ = solver.solve(block, return_states=True)
            endpoints.append(states[:, -1, 0].cpu().numpy())
        functions = np.exp(np.column_stack((draws[..., 0].flatten(), np.concatenate(endpoints))))
        if not np.isfinite(functions).all():
            raise ValueError('Nonfinite ODE output function')
    except (OdeFailure, ValueError) as exc:
        save(directory.parent / 'ode-delivery-failure.json',
             dict(reason=str(exc), attempts=getattr(exc, 'attempts', []), phase='retained_estimands'))
        raise
    variables = list(itertools.chain(names, ('alpha', 'hare_t20')))
    values = np.concatenate((draws, functions.reshape((*draws.shape[:2], 2))), axis=-1)
    return r_diagnostics(values.transpose(1, 0, 2), variables, directory, rscript)


def main():
    import itertools
    entered = time.perf_counter()
    args = arguments(__doc__)
    manifest = json_read(args.inputs / 'manifest.json')
    check_manifest(args, manifest)
    policy = verify_policy(args, manifest, 'ode_proxy_calibration')
    configure_device(args.device)
    args.output.mkdir()
    target = source_array(args.inputs, manifest, 'target.npz')
    initial = target['initial']
    if (initial.shape != (4, 8) or initial.dtype != np.float64 or not np.isfinite(initial).all()):
        raise ValueError('Synthetic ODE requires four finite eight-coordinate starts')
    solver = BoundedRefinement(target['observations'], target['center'], args.device)
    maps = AuditedMaps(solver, args.kernel, manifest['fixed_steps'][args.kernel])
    model = reference(target)
    model.backend, model.device = 'torch', solver.device
    model.constrain_device = lambda q: q
    with (args.output / 'ode-solve-waves.jsonl').open('x', encoding='utf-8', newline='\n') as stream:
        journal = solver.evidence = WaveJournal(stream)
        sampler = partial(run_native, maps=maps, journal=journal, call_numbers=itertools.count(1))
        run_workflow(args, manifest, model, initial, entered, policy, partial(deliver, solver=solver), sampler=sampler)


if __name__ == '__main__':
    main()
