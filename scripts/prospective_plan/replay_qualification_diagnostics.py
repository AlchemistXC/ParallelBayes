"""Rebuild R/posterior diagnostics from archived four-chain qualification draws."""

import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from audit_qualification import audit, file_hash
from qualification_batches import batches
from qualification_inventory import tasks


R_DRIVER = Path(__file__).resolve().parents[1] / 'completion' / 'posterior_diagnostics.R'
METRICS = ('mean', 'sd', 'rhat', 'ess_bulk', 'ess_tail', 'mcse_mean')


def read_json(path):
    return json.loads(path.read_bytes())


def save_json(path, value):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def compare_reports(original, rebuilt, transport):
    fields = ('scope', 'independent_unit')
    if any(original[key] != transport[key] or rebuilt[key] != transport[key] for key in fields):
        raise ValueError('The R diagnostic scope or independent unit changed')
    names = transport['fits'][0]['names']
    rows = [report['results']['joint'] for report in (original, rebuilt)]
    if any([row['variable'] for row in report] != names for report in rows):
        raise ValueError('The R diagnostic variable frame changed')
    differences = []
    undefined = Counter()
    for old, new in zip(*rows, strict=True):
        for metric in METRICS:
            a, b = old[metric], new[metric]
            if a is None and b is None:
                undefined[metric] += 1
            else:
                if any(value is not None and (type(value) not in (int, float) or not math.isfinite(value))
                       for value in (a, b)):
                    raise ValueError('Nonfinite or nonnumeric R diagnostic outside the null representation')
                if a is None or b is None or abs(b - a) > 1e-9 + 1e-8 * abs(a):
                    differences.append(dict(variable=old['variable'], metric=metric, original=a, rebuilt=b))
    return dict(variables=len(names), undefined=dict(undefined), differences=differences)


def verify_transport(record, batch_root, task):
    work = batch_root / f"attempt-{record['task_id']}" / 'work'
    diagnostics = work / 'r-diagnostics'
    assets = {entry['path']: entry['sha256'] for entry in record['artifacts']}
    required = [work / 'result.json', work / 'path.npz']
    required.extend(diagnostics / name for name in ('draws.f64', 'draws.f64.roundtrip', 'transport.json', 'posterior.json'))
    hashes = {path.name: assets[path.relative_to(batch_root).as_posix()] for path in required}
    result = read_json(work / 'result.json')
    delivery = result['delivery']
    transport = read_json(diagnostics / 'transport.json')
    fit, = transport['fits']
    names = fit['names']
    shape = fit['shape']
    if (transport['scope'] != 'synthetic prospective development'
            or transport['independent_unit'] != 'one four-chain input'
            or fit['id'] != 'joint' or fit['input'] != 'draws.f64'
            or shape != [task['steps'], 4, len(names)] or not names or len(set(names)) != len(names)
            or result['status'] != 'completed' or result['path_sha256'] != hashes['path.npz']
            or delivery['variables'] != len(names) or delivery['r_exit'] != 0
            or not hashes['draws.f64'] == hashes['draws.f64.roundtrip'] == delivery['roundtrip_sha256']
            or hashes['posterior.json'] != delivery['diagnostics_sha256']):
        raise ValueError('Saved diagnostic transport and completed result disagree')
    with np.load(work / 'path.npz', allow_pickle=False) as saved:
        kept = saved['path'][:, -task['steps']:].transpose(1, 0, 2)
    binary = diagnostics / 'draws.f64'
    if binary.stat().st_size != 8 * math.prod(shape):
        raise ValueError('Saved diagnostic payload has the wrong length')
    values = np.memmap(binary, dtype='<f8', mode='r', shape=tuple(shape), order='F')
    if (kept.shape[:2] != tuple(shape[:2]) or kept.shape[2] > shape[2]
            or not np.array_equal(values[..., :kept.shape[2]], kept)):
        raise ValueError('R diagnostic coordinates differ from the preserved retained path')
    return diagnostics, transport, hashes


def rebuild(record, batch_root, task, output, rscript, r_library):
    source, transport, hashes = verify_transport(record, batch_root, task)
    output.mkdir()
    r_environment = dict(os.environ, R_LIBS_USER=str(r_library))
    with TemporaryDirectory(prefix='r-transport-', dir=output) as tmp:
        scratch = Path(tmp)
        for name in ('transport.json', 'draws.f64'):
            copied = scratch / name
            shutil.copyfile(source / name, copied)
            if file_hash(copied) != hashes[name]:
                raise ValueError('Archived R input changed during copy')
        command = [str(rscript), '--vanilla', str(R_DRIVER), str(scratch)]
        save_json(output / 'command.json', dict(argv=command, R_LIBS_USER=str(r_library), input_sha256=hashes))
        with (output / 'stdout.log').open('xb') as stdout, (output / 'stderr.log').open('xb') as stderr:
            result = subprocess.run(command, env=r_environment, stdout=stdout, stderr=stderr, check=False)
        if result.returncode:
            return dict(status='r_failed', exit_code=result.returncode)
        fresh = output / 'posterior.json'
        shutil.copyfile(scratch / fresh.name, fresh)
        roundtrip = file_hash(scratch / 'draws.f64.roundtrip')
    if roundtrip != hashes['draws.f64']:
        raise ValueError('Rebuilt R roundtrip differs from the actual saved binary')
    old, new = read_json(source / 'posterior.json'), read_json(fresh)
    compared = compare_reports(old, new, transport)
    status = 'different' if compared['differences'] else 'reproduced'
    return dict(status=status, exit_code=0, original_R=old['R'], rebuilt_R=new['R'],
                original_posterior=old['posterior'], rebuilt_posterior=new['posterior'],
                roundtrip_sha256=roundtrip, rebuilt_diagnostics_sha256=file_hash(fresh), **compared)


def replay_batch(number, batch_root, output, rscript, r_library):
    plan = next(row for row in batches() if row['batch'] == number)
    task_map = {task['task_id']: task for task in tasks() if task['task_id'] in plan['task_ids']}
    if output.resolve().is_relative_to(batch_root.resolve()):
        raise ValueError('Diagnostic output must be separate from the archived batch')
    ledger = batch_root / 'qualification_ledger.jsonl'
    audited = audit(ledger, batch_root)
    persisted = ledger.read_bytes()
    rows = [json.loads(line) for line in persisted.splitlines()]
    if (hashlib.sha256(persisted).hexdigest() != audited['ledger_sha256']
            or any(row['task_id'] not in task_map for row in rows)):
        raise ValueError('Batch ledger changed or contains an out-of-frame task')
    latest = {row['task_id']: row for row in rows}
    output.mkdir()
    outcomes = []
    for index, task_id in enumerate(plan['task_ids'], 1):
        record = latest.get(task_id)
        if record is None:
            outcome = dict(status='no_terminal_ledger_row')
        elif record['status'] != 'completed':
            outcome = dict(status='source_failed', reason=record['reason'])
        else:
            try:
                outcome = rebuild(record, batch_root, task_map[task_id], output / f'row-{index:03d}', rscript, r_library)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                outcome = dict(status='evidence_gap', reason=f'{type(exc).__name__}: {exc}')
        outcomes.append(dict(task_id=task_id, ledger_attempt=None if record is None else record['attempt'], **outcome))
    counts = dict(Counter(row['status'] for row in outcomes))
    report = dict(scope='read-only R diagnostic replay', batch=number, planned=len(task_map), counts=counts,
                  ledger_sha256=audited['ledger_sha256'], r_driver_sha256=file_hash(R_DRIVER), outcomes=outcomes,
                  new_sampling_calls=0, formal_held_out_calls=0)
    save_json(output / 'report.json', report)
    return counts.get('reproduced', 0) == len(task_map)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=int, choices=[row['batch'] for row in batches()], required=True)
    for name in ('evidence', 'output', 'rscript', 'r-library'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    args = parser.parse_args()
    rscript = args.rscript.resolve(strict=True)
    r_library = args.r_library.resolve(strict=True)
    if not rscript.is_file() or not r_library.is_dir():
        parser.error('Provide the explicit Rscript file and posterior library directory')
    return 0 if replay_batch(args.batch, args.evidence, args.output, rscript, r_library) else 1


if __name__ == '__main__':
    raise SystemExit(main())
