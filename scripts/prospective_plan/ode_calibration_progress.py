"""Read the prespecified ODE development calibration frame and paid worker costs."""

import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
import sys

from first_use_policy import WINDOWS, number
from qualification_inventory import COMBINATIONS, tasks
from qualification_progress import native_observation


def planned_attempts():
    for index in range(1, 4):
        for arm in ('sequential', 'w32'):
            yield f'fit-{index}', arm, arm
    for index in range(1, 10):
        yield f'calibration-{index}', '00-prediction', 'probe_only'
        for arm in ('sequential', *(f'w{w}' for w in WINDOWS)):
            yield f'calibration-{index}', arm, arm


def worker_observation(group, observe_jobs):
    root = group / 'campaign'
    try:
        job = native_observation(group / 'owned' / 'development-calibration', observe_jobs)
    except OSError as error:
        return dict(state='observation_unavailable', error=str(error)), {}
    if job is None:
        return None, {}
    workers = {}
    for member in job['members']:
        if not member['member_of_owned_job']:
            continue
        command = member['command']
        for index, argument in enumerate(command[:-2]):
            if Path(argument).name != 'ode_proxy_first_use.py':
                continue
            work = Path(command[index + 2]).resolve()
            if work.name != 'work' or not work.is_relative_to(root):
                raise ValueError(f'An owned ODE worker is outside the group: {work}')
            target = Path(command[index + 1]).resolve()
            assignment = tuple(command[command.index(flag) + 1] for flag in ('--device', '--kernel', '--arm'))
            workers.setdefault(work.parent, []).append((member['pid'], target, assignment))
            break
    return {key: value for key, value in job.items() if key not in ('members', 'live_tasks')}, workers


def attempt_observation(path, manifest, device, kernel, arm, pids):
    row = dict(status='not_started', terminal_sha256=None, reason=None, worker_seconds=None,
               native_worker_pids=sorted(set(pids)))
    terminal = path / 'terminal.json'
    try:
        data = terminal.read_bytes()
    except FileNotFoundError:
        if pids:
            row['status'] = 'native_active'
        elif path.is_dir():
            row['status'] = 'attempt_without_terminal'
        return row
    try:
        end = json.loads(data)
    except (json.JSONDecodeError, UnicodeDecodeError):
        row['status'] = 'terminal_unreadable'
        return row
    if (end['device'], end['kernel'], end['arm']) != (device, kernel, arm):
        raise ValueError(f'Terminal assignment differs: {terminal}')
    if end['binding']['input_manifest'] != sha256(manifest.read_bytes()).hexdigest():
        raise ValueError(f'Terminal input manifest differs: {terminal}')
    status = end['status']
    reason = end['reason']
    if (status not in ('completed', 'failed') or bool(reason) != (status == 'failed')
            or (status == 'completed' and end['exit_code'] != 0)):
        raise ValueError(f'Inconsistent terminal status: {terminal}')
    row.update(status=status, terminal_sha256=sha256(data).hexdigest(), reason=reason,
               worker_seconds=number(end['elapsed_seconds'], 'worker elapsed seconds', positive=True))
    return row


def totals(rows):
    paid = [row['worker_seconds'] for row in rows if row['worker_seconds'] is not None]
    return dict(planned=len(rows), counts=dict(Counter(row['status'] for row in rows)),
                known_closed_worker_seconds=fsum(paid) if paid else None)


def snapshot(campaign, *, observe_jobs=False):
    campaign = campaign.resolve(strict=True)
    intent_bytes = (campaign / 'intent.json').read_bytes()
    intent = json.loads(intent_bytes)
    if (intent['planned_tasks'], intent['batches'], intent['formal_held_out_calls']) != (232, list(range(17, 26)), 0):
        raise ValueError('The evidence does not describe the original fixed-budget ODE campaign')
    groups = {(r['model'], r['steps']) for r in tasks() if r['stage'] in ('ode_1024', 'ode_4096')}
    cells, owners = [], {}
    for model, budget in sorted(groups):
        name = f'{model}-n{budget}'
        group = campaign / 'calibrations' / name
        owners[name], live = worker_observation(group, observe_jobs)
        root = group / 'campaign'
        for device, kernel in COMBINATIONS:
            cell = root / f'{device}-{kernel}'
            rows = []
            for input_name, attempt_arm, terminal_arm in planned_attempts():
                attempt = cell / f'{input_name}-{attempt_arm}'
                source_input = root / 'inputs' / input_name
                pids = []
                for pid, observed_input, assignment in live.pop(attempt, ()):
                    if observed_input != source_input or assignment != (device, kernel, terminal_arm):
                        raise ValueError(f'Native ODE worker binding differs: {attempt}')
                    pids.append(pid)
                row = attempt_observation(attempt, source_input / 'manifest.json', device, kernel, terminal_arm, pids)
                rows.append(dict(input=input_name, arm=terminal_arm,
                                 attempt=attempt.relative_to(campaign).as_posix(), **row))
            cells.append(dict(model=model, retained=budget, device=device, kernel=kernel, attempts=rows,
                              calibration_receipt_present=(cell / 'calibration.json').is_file()))
        if live:
            raise ValueError(f'Out-of-frame native ODE worker: {next(iter(live))}')
    full = totals([r for c in cells for r in c['attempts'] if r['arm'] != 'probe_only'])
    probe = totals([r for c in cells for r in c['attempts'] if r['arm'] == 'probe_only'])
    if (len(cells), full['planned'], probe['planned']) != (16, 960, 144):
        raise ValueError('The development frame differs from the prespecified counts')
    return dict(identity='prospective-first-use-v1', scope='ODE development calibration receipts',
                observed=datetime.now().astimezone().isoformat(), native_source_commit=intent['source_commit'],
                campaign_intent_sha256=sha256(intent_bytes).hexdigest(), full=full, probe_only=probe,
                cells=cells, native_owner_observations=owners, full_artifact_verification=False,
                additional_audit_and_open_costs_known=False, new_sampler_calls=0, formal_held_out_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign', type=Path, required=True)
    parser.add_argument('--snapshot', type=Path, required=True)
    parser.add_argument('--observe-native-jobs', action='store_true')
    args = parser.parse_args()
    if args.observe_native_jobs and sys.platform != 'win32':
        parser.error('Live native observation requires Windows')
    body = snapshot(args.campaign, observe_jobs=args.observe_native_jobs)
    with args.snapshot.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(body, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({key: body[key] for key in ('observed', 'full', 'probe_only', 'formal_held_out_calls')}))


if __name__ == '__main__':
    main()
