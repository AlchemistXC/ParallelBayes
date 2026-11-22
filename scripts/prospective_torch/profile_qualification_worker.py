"""Measure scoped profiler regions within one sealed four-chain qualification path."""

import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import sys
import time
import traceback

import numpy as np
import torch

from gaussian_first_use import clean, config, configure_device, gaussian_delivery
from gaussian_cost import DenseGaussian
from gaussian_corner_two import verify_owned_entry
from gaussian_evidence import json_read, oracle, source_array
from nuts_long import save, save_arrays, sha
from ode_proxy_first_use import AuditedMaps, BoundedRefinement, WaveJournal, deliver
from ode_proxy_replay import reference
from prepare_profiler_qualification import GAUSSIAN, ODE
from parallelbayes.torch_backend.executors import execute
from parallelbayes.torch_backend.kernels import transition
from parallelbayes.torch_backend.sampling import settings, tape_hash


class Regions:
    """Measure one invocation per region and keep profiling overhead out of normal timings."""

    def __init__(self, destination, device):
        self.destination, self.device = destination, device
        self.rows = {}

    def wrap(self, name, function):
        invocation = 0

        def measured(*args):
            nonlocal invocation
            invocation += 1
            if invocation != 2:
                return function(*args)
            activities = [torch.profiler.ProfilerActivity.CPU]
            if self.device.type == 'cuda':
                activities.append(torch.profiler.ProfilerActivity.CUDA)
                torch.cuda.synchronize(self.device)
            began = time.perf_counter()
            with torch.profiler.profile(activities=activities) as profile:
                with torch.profiler.record_function(name):
                    result = function(*args)
                    if self.device.type == 'cuda':
                        torch.cuda.synchronize(self.device)
            events = [dict(operator=x.key, calls=x.count, self_cpu_us=x.self_cpu_time_total,
                           self_device_us=x.self_device_time_total, cpu_total_us=x.cpu_time_total,
                           device_total_us=x.device_time_total) for x in profile.key_averages()]
            path = self.destination / f'{name}.trace.json'
            profile.export_chrome_trace(str(path))
            row = dict(invocation=invocation, events=events, trace_sha256=sha(path),
                       profile_seconds=time.perf_counter() - began,
                       has_device_events=any(row['self_device_us'] > 0 for row in events))
            self.rows[name] = row
            save(self.destination / f'{name}.profile.json', row)
            return result

        return measured


class GaussianRegions:
    def __init__(self, regions, compiled):
        self.regions, self.compiled = regions, compiled
        self.requested = []

    def __call__(self, name, function):
        self.requested.append(name)
        candidate = torch.compile(function, backend='inductor', fullgraph=True) if self.compiled else function
        return self.regions.wrap(name, candidate)


class CompiledOdeMaps:
    """Request full-graph compilation at the adaptive hard-map and JVP boundaries."""

    def __init__(self, maps):
        self.hard = torch.compile(maps.hard, backend='inductor', fullgraph=True)
        self.linearized = torch.compile(maps.linearized, backend='inductor', fullgraph=True)


def run_path(output, arrays, controls, *, step=None, optimize=None, point_maps=None):
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    path, accept, evidence = execute(step, *arrays, controls, optimize=optimize, point_maps=point_maps)
    torch.cuda.synchronize()
    profile_work_seconds = time.perf_counter() - started
    memory = dict(peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated(),
                  peak_cuda_reserved_bytes=torch.cuda.max_memory_reserved())
    begin_transfer = time.perf_counter()
    path, accept = path.cpu().numpy(), accept.cpu().numpy()
    transfer_seconds = time.perf_counter() - begin_transfer
    save_arrays(output / 'path.npz', path=path, accept=accept)
    return path, evidence, dict(profile_work_seconds=profile_work_seconds, memory=memory,
                                transfer_seconds=transfer_seconds)


def run(args, row, source):
    started = time.perf_counter()
    backend = row['backend_requested']
    requested_compile = backend == 'inductor'
    qualification_input = args.inputs / row['source_directory']
    if sha(qualification_input / 'manifest.json') != row['manifest_sha256']:
        raise ValueError('The profiler input is outside its bound original manifest')
    manifest = json_read(qualification_input / 'manifest.json')
    if manifest['files']['tape.npz'] != row['tape_file_sha256']:
        raise ValueError('The profiler actual array identity changed')
    configure_device('cuda')
    args.output.mkdir()
    os.environ['TORCHINDUCTOR_CACHE_DIR'] = str((args.output / 'cache-inductor').resolve())
    os.environ['TRITON_CACHE_DIR'] = str((args.output / 'cache-triton').resolve())
    os.environ['TORCHINDUCTOR_COMPILE_THREADS'] = '1'
    if requested_compile:
        torch._dynamo.config.suppress_errors = False
    save(args.output / 'decision-before-tape.json', dict(call_id=row['call_id'], backend=backend,
         selected_window=row['window'], input_manifest_sha256=row['manifest_sha256'], fixed_configuration=True))
    target = source_array(qualification_input, manifest, 'target.npz')
    tape = source_array(qualification_input, manifest, 'tape.npz')
    initial = target['initial']
    scale = manifest['fixed_steps']['mala']
    controls = settings(config('cuda', 'mala', initial, row['retained'] + row['discard'], scale, row['window']))
    arrays = tuple(torch.as_tensor(a, dtype=torch.float64, device='cuda') for a in (
        initial, tape['noise'], tape['log_uniform'], tape['directions']))
    regions = Regions(args.output, arrays[0].device)
    compile_error = None
    compile_failure_seconds = None
    compilation_regions = []
    fallback = False
    with ExitStack() as stack:
        if row['model'] == GAUSSIAN:
            model = oracle(target)
            model.names = [f'q{i}' for i in range(initial.shape[1])]
            dense = DenseGaussian(target['design'], target['response'], 'cuda')
            traced = GaussianRegions(regions, requested_compile)
            compilation_regions = traced.requested
            path, evidence, clocks = run_path(args.output, arrays, controls,
                step=transition(dense.log_density, 'mala'), optimize=traced)
            delivery = gaussian_delivery
        else:
            model = reference(target)
            solver = BoundedRefinement(target['observations'], target['center'], 'cuda')
            solver.evidence = WaveJournal(stack.enter_context((args.output / 'ode-solve-waves.jsonl').open(
                'x', encoding='utf-8', newline='\n')))
            solver.evidence.phase = 'profiled_path'
            point_maps = AuditedMaps(solver, 'mala', scale)
            if requested_compile:
                compilation_regions = ['adaptive_hard_map'] + (['adaptive_surrogate_jvp'] if row['window'] else [])
                began = time.perf_counter()
                try:
                    path, evidence, clocks = run_path(args.output, arrays, controls,
                                                     point_maps=CompiledOdeMaps(point_maps))
                except torch.cuda.OutOfMemoryError:
                    raise
                except torch._dynamo.exc.TorchDynamoException as error:
                    compile_failure_seconds = time.perf_counter() - began
                    compile_error = type(error).__name__ + ': ' + str(error)
                    (args.output / 'compile-error.log').write_text(traceback.format_exc(), encoding='utf-8')
                    save(args.output / 'compile-failure.json', dict(reason=compile_error, seconds=compile_failure_seconds,
                         actual_compile_attempt=True, same_tape_used_for_fallback=True))
                    fallback = True
            if not requested_compile or fallback:
                # The actual solver's second RHS invocation is a bounded CUDA trace.
                solver.target._rhs = regions.wrap('adaptive_ode_rhs', solver.target._rhs)
                path, evidence, clocks = run_path(args.output, arrays, controls, point_maps=point_maps)
            delivery = lambda draws, names, folder, rscript: deliver(draws, names, folder, rscript, solver=solver)
        passed = bool(evidence['status'] == 0 and np.isfinite(path).all())
        begin = time.perf_counter()
        r = delivery(path[:,row['discard']:], model.names, args.output / 'r-diagnostics', args.rscript) if passed else None
        clocks['delivery_seconds'] = time.perf_counter() - begin
    scope = ('Gaussian operator regions with Python round control' if row['model'] == GAUSSIAN else
             'one actual adaptive ODE RHS; outer path and deliverables are retained')
    has_events = bool(regions.rows) and all(item['has_device_events'] for item in regions.rows.values())
    compiler = ({group: dict(counters) for group, counters in torch._dynamo.utils.counters.items()}
                if requested_compile else {})
    actual_compile = bool(compiler.get('stats', {}).get('unique_graphs', 0))
    usable = passed and has_events and not fallback and (not requested_compile or actual_compile)
    receipt = dict(status='completed' if passed else 'failed', stopping_reason=(
        'output_standard_met' if passed else 'solver_or_output_failed'), fallback=False, compile_fallback=fallback,
        backend_requested=backend, backend_used='eager' if fallback else backend,
        compile_error=compile_error, compile_failure_seconds=compile_failure_seconds,
        attempted_compile_regions=compilation_regions if requested_compile else [], input_plan_sha256=sha(source),
        compiler_counters=compiler, captured_graph_observed=actual_compile,
        profile_usable=usable, profile_scope=scope, regions_with_completed_traces=list(regions.rows),
        device=torch.cuda.get_device_name(0), torch=torch.__version__, dtype='float64',
        separate_from_ordinary_timing=True, overlap_cpu_cuda_no_addition=True, qualification_repetitions_added=0,
        formal_held_out_calls=0, timing=clocks, wall_since_worker_entry_seconds=time.perf_counter()-started,
        diagnostics=evidence, effective_window=controls['window'] if row['window'] else None, delivery=r,
        call_id=row['call_id'], input_manifest_sha256=row['manifest_sha256'], tape_sha256=tape_hash(tape),
        decision_sha256=sha(args.output/'decision-before-tape.json'), path_sha256=sha(args.output/'path.npz'))
    save(args.output / 'result.json', clean(receipt))
    return usable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('inputs', 'plan', 'output', 'owned-command', 'rscript'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--call-id', required=True)
    args = parser.parse_args()
    verify_owned_entry(args.owned_command)
    plan = json_read(args.plan)
    rows = [row for row in plan['calls'] if row['call_id'] == args.call_id]
    if len(rows) != 1 or plan['formal_held_out_calls'] != 0 or rows[0]['model'] not in (GAUSSIAN, ODE):
        raise ValueError('Expected a call from the sealed qualification profile plan')
    return 0 if run(args, rows[0], args.plan) else 1


if __name__ == '__main__':
    sys.exit(main())
