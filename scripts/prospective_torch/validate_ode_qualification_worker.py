"""Exercise the new ODE worker's native marshaling and adaptive maps on fixed short tapes."""

import argparse
from functools import partial
import itertools
from pathlib import Path

import numpy as np

from gaussian_first_use import configure_device, config
from nuts_long import save, save_arrays, sha
from ode_proxy_first_use import AuditedMaps, BoundedRefinement, WaveJournal, deliver, run_native
from ode_proxy_replay import reference
from parallelbayes.reference import numpy_reference
from validate_ode_retry import fixture


def run_model(root, device, model_name, rscript):
    root.mkdir()
    center, observations, initial = fixture(41007, model_name == 'fast')
    # A separate technical address, with no qualification or holdout arrays.
    generator = np.random.default_rng(np.random.SeedSequence([20261123, 41003, int(model_name == 'fast')]))
    shape = (4, 2, 8)
    tape = dict(noise=generator.normal(0., .25, shape), log_uniform=np.full(shape[:2], -1.7),
                directions=np.where(generator.integers(0, 2, size=shape) == 1, 1., -1.))
    source = root / 'actual-inputs.npz'
    save_arrays(source, center=center, observations=observations, initial=initial, **tape)
    model = reference(dict(center=center, observations=observations))
    solver = BoundedRefinement(observations, center, device)
    model.backend, model.device = 'torch', solver.device
    model.constrain_device = lambda q: q
    cases = []
    with (root / 'solve-waves.jsonl').open('x', encoding='utf-8', newline='\n') as stream:
        journal = solver.evidence = WaveJournal(stream)
        call_numbers = itertools.count(1)
        for kernel, scale in (('rwm', .01), ('mala', 1e-5)):
            expected, events = map(np.stack, zip(*(numpy_reference(model, kernel, q, z, u, scale)
                for q, z, u in zip(initial, tape['noise'], tape['log_uniform'], strict=True)), strict=True))
            maps = AuditedMaps(solver, kernel, scale)
            sampler = partial(run_native, maps=maps, journal=journal, call_numbers=call_numbers)
            for window in (None, 2):
                outcome = sampler(model, config(device, kernel, initial, 2, scale, window, 16), tape)
                name = kernel + ('-sequential' if window is None else '-w2')
                branch_path = root / (name + '.npz')
                actual = outcome['unconstrained'] if outcome['status'] == 'completed' else outcome['failed_trajectory']
                decisions = outcome['accept']
                save_arrays(branch_path, path=actual, accept=decisions, reference=expected, reference_accept=events)
                normal = np.abs(actual - expected) / (1e-8 + 1e-8 * np.abs(expected))
                error = float(normal.max()) if np.isfinite(normal).all() else None
                mismatch = int(np.count_nonzero(decisions != events))
                previous = np.concatenate((initial[:, None, :], actual[:, :-1]), axis=1)
                self_changes = int(np.count_nonzero(np.any(previous[~decisions] != actual[~decisions], axis=1)))
                passed = (outcome['status'] == 'completed' and outcome['diagnostics']['confirmed'] == decisions.size
                          and error is not None and error <= 1 and mismatch == 0 and self_changes == 0)
                cases.append(dict(passed=passed, name=name, error=error, acceptance_mismatches=mismatch,
                                  rejection_self_transition_mismatches=self_changes, timing=outcome['timing'],
                                  memory=outcome['memory'], tape_sha256=outcome['tape_sha256'],
                                  raw_sha256=sha(branch_path), diagnostics=outcome['diagnostics']))
                print(name, passed, flush=True)
        if cases[-1]['passed']:
            receipt = deliver(actual, model.names, root / 'r-diagnostics', rscript, solver=solver)
        else:
            receipt = None
    return dict(passed=bool(receipt) and all(row['passed'] for row in cases), inputs_sha256=sha(source),
                cases=cases, device=device, target=model_name, delivery=receipt,
                statistical_repetitions=0, qualification_calls=0, formal_held_out_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--device', choices=('cpu', 'cuda'), required=True)
    parser.add_argument('--rscript', type=Path, required=True)
    args = parser.parse_args()
    configure_device(args.device)
    args.output.mkdir()
    results = [run_model(args.output / name, args.device, name, args.rscript) for name in ('normal', 'fast')]
    save(args.output / 'receipt.json', dict(passed=all(row['passed'] for row in results), models=results))
    return 0 if all(row['passed'] for row in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
