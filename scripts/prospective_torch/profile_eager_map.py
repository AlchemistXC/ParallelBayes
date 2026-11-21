"""Bounded eager CUDA map and JVP profiler on a development target."""
import argparse
import json
from pathlib import Path
import time
import traceback

import numpy as np
import torch

from gaussian_cost import build as gaussian
from ode_adapter import build as ode
from ode_candidate import OdeCandidate
from parallelbayes.reference import numpy_reference
from parallelbayes.torch_backend.kernels import transition


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--ode-input', type=Path)
    parser.add_argument('--ode-bounded-profile', action='store_true',
                        help='Time the full map and JVP but trace only one ODE RHS')
    args = parser.parse_args()
    if args.ode_bounded_profile and not args.ode_input:
        parser.error('--ode-bounded-profile requires --ode-input')
    args.output.mkdir()
    if not torch.cuda.is_available() or 'RTX 5080' not in torch.cuda.get_device_name(0):
        raise RuntimeError('Requires the native RTX 5080')
    if args.ode_input:
        with np.load(args.ode_input, allow_pickle=False) as source:
            arrays = {name: source[name] for name in source.files}
        model = ode(arrays['observations'], arrays['center'], 'cuda')
        initial = arrays['center']
        noise, logu, direction = (arrays[name][0, 0] for name in ('noise', 'log_uniform', 'directions'))
    else:
        model, (design, response, diagonal, linear) = gaussian(128, 256, 'cuda')
        initial = np.linspace(-.3, .3, 128)
        noise, logu, direction = np.linspace(.6, -.6, 128), -.5, np.ones(128)
        arrays = dict(design=design, response=response, diagonal=diagonal, linear=linear)
    scale = 1e-6
    q, z, u, v = [torch.as_tensor(value, dtype=torch.float64, device='cuda')
                   for value in (initial, noise, logu, direction)]
    with (args.output / 'inputs.npz').open('xb') as stream:
        np.savez(stream, **arrays, profile_initial=initial, profile_noise=noise,
                 profile_log_uniform=logu, profile_direction=direction, profile_scale=scale)
    step = transition(model.log_density, 'mala')
    expected, events = numpy_reference(model, 'mala', initial, noise[None, :], [logu], scale)
    activities = [torch.profiler.ProfilerActivity.CPU, torch.profiler.ProfilerActivity.CUDA]
    row = dict(scope='single eager MALA map and surrogate JVP; not a planned profiler call',
               target='ode_normal_candidate' if args.ode_input else 'gaussian_d128_m256',
               device=torch.cuda.get_device_name(0), torch=torch.__version__, activities=['CPU', 'CUDA'])
    started = time.perf_counter()
    try:
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        def jvp():
            return torch.func.jvp(lambda x: step(x, z, u, scale, True)[0], (q,), (v,))

        def timed(function):
            torch.cuda.synchronize()
            start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
            wall = time.perf_counter()
            start.record()
            value = function()
            host_return = time.perf_counter()
            end.record()
            end.synchronize()
            return value, dict(synchronized_wall_seconds=time.perf_counter()-wall,
                               host_call_seconds=host_return-wall,
                               cuda_stream_span_seconds=start.elapsed_time(end)/1000.)

        if args.ode_bounded_profile:
            (path, accept, finite), map_time = timed(lambda: step(q, z, u, scale))
            (primal, tangent), jvp_time = timed(jvp)
            row['full_unprofiled_scopes'] = dict(mala_hard_map=map_time, mala_surrogate_jvp=jvp_time)
            row['stream_span_scope'] = 'CUDA event span includes gaps between launches; not device busy time.'
            with torch.profiler.profile(activities=activities) as profile:
                with torch.profiler.record_function('single_ode_rhs_at_actual_initial_state'):
                    OdeCandidate._rhs(q[4:6], q[:4].exp())
                    torch.cuda.synchronize()
            row['operator_profile_scope'] = 'One RHS at the saved initial state; full MALA/JVP measured separately.'
        else:
            with torch.profiler.profile(activities=activities) as profile:
                with torch.profiler.record_function('mala_hard_map'):
                    path, accept, finite = step(q, z, u, scale)
                    torch.cuda.synchronize()
                with torch.profiler.record_function('mala_surrogate_jvp'):
                    primal, tangent = jvp()
                    torch.cuda.synchronize()
            row['operator_profile_scope'] = 'Full single map and surrogate JVP.'
        row['profiled_seconds'] = time.perf_counter() - started
        row['peak_allocated_bytes'] = torch.cuda.max_memory_allocated()
        row['peak_reserved_bytes'] = torch.cuda.max_memory_reserved()
        rows = [dict(name=event.key, calls=event.count, self_cpu_microseconds=event.self_cpu_time_total,
                     self_device_microseconds=event.self_device_time_total,
                     cpu_total_microseconds=event.cpu_time_total, device_total_microseconds=event.device_time_total)
                for event in profile.key_averages()]
        with (args.output / 'output.npz').open('xb') as stream:
            np.savez(stream, path=path.cpu().numpy(), accept=accept.cpu().numpy(),
                     reference=expected[0], reference_accept=events[0],
                     primal=primal.cpu().numpy(), tangent=tangent.cpu().numpy())
        row['events_match'] = bool(accept) == bool(events[0])
        row['path_error'] = float(np.max(np.abs(path.cpu().numpy() - expected[0])))
        row['passed'] = bool(finite) and row['events_match'] and row['path_error'] <= 1e-8
        row['passed'] &= torch.equal(primal, path) and bool(torch.isfinite(tangent).all())
        row['has_device_events'] = any(event['self_device_microseconds'] > 0 for event in rows)
        row['passed'] &= row['has_device_events']
        row['profiler_aggregates'] = rows
        row['timing_scope'] = 'Profiled host and device intervals overlap; do not sum or use as primary wall-clock data.'
    except Exception as error:
        row.update(passed=False, error_type=type(error).__name__, error=str(error),
                   failed_seconds=time.perf_counter() - started)
        (args.output / 'profiler-error.log').write_text(traceback.format_exc(), encoding='utf-8')
    (args.output / 'receipt.json').write_text(json.dumps(row, indent=2, allow_nan=False), encoding='utf-8')
    if not row['passed']:
        raise SystemExit('Eager map profiler probe failed; see receipt')


if __name__ == '__main__':
    main()
