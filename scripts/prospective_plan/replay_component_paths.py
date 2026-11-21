"""Replay completed Windows development paths from saved arrays on NumPy/SciPy."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

from audit_qualification import file_hash

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'r-package/inst/python'), str(ROOT / 'scripts/prospective_torch')]
from parallelbayes.reference import Model, numpy_reference
from ode_reference import density_and_gradient

ARMS = {('rwm', 'sequential'), ('rwm', 'online_picard'),
        ('mala', 'sequential'), ('mala', 'quasi_deer')}
SCALES = {'rwm': .001, 'mala': 1e-6}


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def read_arrays(path, expected):
    if file_hash(path) != expected:
        raise ValueError(f'Array file checksum differs: {path}')
    with np.load(path, allow_pickle=False) as data:
        return {name: data[name] for name in data.files}


def audit(path_file, row, model, inputs):
    stored = read_arrays(path_file, row['path_sha256'])
    path, accept = stored['path'], stored['accept']
    initial, noise = inputs['initial'], inputs['noise']
    if path.shape != noise.shape or path.dtype != np.float64 or accept.dtype != np.bool_:
        raise ValueError(f'Unexpected path or acceptance layout: {path_file}')
    if accept.shape != noise.shape[:2] or initial.shape != (noise.shape[0], noise.shape[-1]):
        raise ValueError(f'Unexpected initial or tape layout: {path_file}')
    if not np.isfinite(path).all() or not np.array_equal(accept, row['accept']):
        raise ValueError(f'Path or acceptance receipt differs: {path_file}')
    expected = [numpy_reference(model, row['kernel'], q, z, u, SCALES[row['kernel']])
                for q, z, u in zip(initial, noise, inputs['log_uniform'], strict=True)]
    ref, events = (np.stack(column) for column in zip(*expected, strict=True))
    prior = np.concatenate((initial[:, None, :], path[:, :-1]), axis=1)
    event_mismatches = int(np.count_nonzero(events != accept))
    self_transition_mismatches = int(np.count_nonzero(np.any(prior[~accept] != path[~accept], axis=-1)))
    error = np.abs(ref - path)
    normalized = float(np.max(error / (1e-8 + 1e-8 * np.abs(ref))))
    stats = row['diagnostics']
    rounds = stats['rounds']
    valid = stats['status'] == 0 and stats['confirmed'] == accept.size
    if row['executor'] == 'quasi_deer':
        terminal = {item['offset']: item['residual'] for item in rounds}
        valid &= list(terminal) == list(range(0, path.shape[1], 2)) and all(x <= 1 for x in terminal.values())
    if row['executor'] == 'online_picard':
        end = 0
        for item in rounds:
            count = item['confirmed_prefix']
            valid &= item['offset'] == end and 0 < count <= min(2, path.shape[1] - end)
            end += count
        valid &= end == path.shape[1]
    return dict(file=path_file.name, sha256=row['path_sha256'], executor=row['executor'],
                kernel=row['kernel'], shape=list(path.shape), max_abs_error=float(error.max()),
                max_normalized_error=normalized, event_mismatches=event_mismatches,
                rejected_transitions=int(np.count_nonzero(~accept)),
                rejection_self_transition_mismatches=self_transition_mismatches, solver_receipt_valid=valid,
                passed=valid and normalized <= 1 and event_mismatches == self_transition_mismatches == 0)


def gaussian(root, device):
    static_root = root / f'gaussian-static-{device}'
    path_root = root / f'gaussian-path-{device}'
    static = {(r['dimension'], r['rows']): r for r in read_json(static_root / 'receipt.json')['rows']}
    rows = read_json(path_root / 'receipt.json')['rows']
    if any(not r['passed'] for r in rows) or len(rows) != 8:
        raise ValueError(f'Gaussian forward checks did not all pass on {device}')
    results = []
    for d, m in ((8, 256), (128, 65536)):
        record = static[d, m]
        design = read_arrays(static_root / f'd{d}-m{m}.npz', record['actual_input_sha256'])
        x, y = design['design'], design['response']
        precision, linear = x.T @ x + np.eye(d), x.T @ y
        density = lambda q: float(q @ linear - .5 * q @ precision @ q)
        gradient = lambda q: linear - precision @ q
        model = Model({}, d, density, density, gradient, np.asarray, [])
        selected = [row for row in rows if (row['dimension'], row['rows']) == (d, m)]
        index = {(row['kernel'], row['executor']): row for row in selected}
        if len(selected) != 4 or set(index) != ARMS:
            raise ValueError(f'Gaussian path frame differs on {device} d{d}-m{m}')
        first = selected[0]
        tape = read_arrays(path_root / f'd{d}-m{m}-tape.npz', first['tape_file_sha256'])
        for (kernel, arm), row in sorted(index.items()):
            if row['tape_file_sha256'] != first['tape_file_sha256'] or row['static_input_sha256'] != record['actual_input_sha256']:
                raise ValueError('Gaussian pair does not share the actual input files')
            result = audit(path_root / f'd{d}-m{m}-{kernel}-{arm}.npz', row, model, tape)
            results.append(dict(result, device=device, model=f'gaussian_d{d}_m{m}',
                                input_sha256=record['actual_input_sha256'], tape_sha256=first['tape_file_sha256']))
    return results


def ode(root, device):
    path_root = root / f'ode-path-{device}'
    record = read_json(path_root / 'receipt.json')
    data = read_arrays(path_root / 'actual-inputs.npz', record['input_sha256'])
    center, obs = data['center'], data['observations']
    data['initial'] = np.broadcast_to(center, (record['chains'], len(center)))
    density = lambda q: density_and_gradient(q, obs, center, .5)[0]
    gradient = lambda q: density_and_gradient(q, obs, center, .5)[1]
    model = Model({}, len(center), density, density, gradient, np.asarray, [])
    rows = {(row['kernel'], row['executor']): row for row in record['rows']}
    if len(record['rows']) != 4 or set(rows) != ARMS or not record['passed']:
        raise ValueError(f'ODE path checks did not all pass on {device}')
    return [dict(audit(path_root / f'{kernel}-{arm}.npz', row, model, data),
                 device=device, model='ode_synthetic_normal', input_sha256=record['input_sha256'])
            for (kernel, arm), row in sorted(rows.items())]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('components', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    rows = []
    errors = []
    for replay in (gaussian, ode):
        for device in ('cpu', 'cuda'):
            try:
                rows.extend(replay(args.components, device))
            except (OSError, ValueError, KeyError, FloatingPointError) as error:
                errors.append(dict(model=replay.__name__, device=device, reason=str(error)))
    report = dict(scope='independent NumPy/SciPy replay of saved Windows development paths',
                  sampler_calls=0, files_replayed=len(rows), errors=errors, rows=rows,
                  passed=len(rows) == 24 and all(row['passed'] for row in rows) and not errors)
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write('\n')
    if not report['passed']:
        raise SystemExit('Independent development replay did not pass; see report')


if __name__ == '__main__':
    main()
