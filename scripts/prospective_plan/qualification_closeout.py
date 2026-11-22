"""Collect the final qualification ledger and independently bound batch receipts."""

import argparse
import json
from pathlib import Path
import sys

from audit_qualification import file_hash
from gaussian_evidence import json_read
from qualification_batches import batches
from qualification_progress import locations, snapshot
from reconcile_qualification_batches import reconcile
from run_gaussian_qualification import previous_binding
from step4_gate import verify as verify_step4
from windows_gaussian_campaign import wait_for_controller
from windows_profile_campaign import native_status
from nuts_long import save


ROOT = Path(__file__).resolve().parents[2]


def replay_path(number, folder):
    if number==1:
        return folder.parent/'first-block-replay.json'
    if number in (2,3):
        return folder.with_name(f'gaussian-corner-{number:02d}-execution-01')/'replay.json'
    return folder.parent/'replay.json'


def batch_receipts(root, state):
    planned = {row['batch']:row for row in batches()}
    observed = {row['batch']:row for row in state['batches']}
    sources, reports = [], []
    for number, folder, owner in locations(root):
        witness = observed[number]
        row = dict(batch=number,counts=witness['counts'],planned=witness['planned'],
                   native_job=witness['native_job'],numerical_replay=None,
                   first_terminal_missing=witness['counts'].get('not_started',0)
                         +witness['counts'].get('attempt_without_ledger_terminal',0))
        ledger = folder/'qualification_ledger.jsonl'
        if ledger.is_file():
            if witness['ledger_sha256']!=file_hash(ledger) or witness['possible_partial_append']:
                raise ValueError(f'Batch {number} ledger is still changing or has an unsealed append')
            sources.append((number,folder.relative_to(root).as_posix()))
        if owner and (owner/'finished.json').is_file():
            row['native_terminal'] = native_status(owner)
        replay = replay_path(number,folder)
        if (folder/'batch.json').is_file() and replay.is_file():
            if owner is not None and ('native_terminal' not in row or not row['native_terminal']['job_created']
                    or row['native_terminal']['child_exit_code']!=0 or row['native_terminal']['error'] is not None):
                raise ValueError(f'Batch {number} lacks a verified original native terminal state')
            row['numerical_replay'] = previous_binding(folder,replay,planned[number])
        reports.append(row)
    return sources,reports


def auxiliary(root):
    base = root/'step4-moved-replay-01/output'
    step4 = base/'step4-release-01.json'
    if not step4.is_file():
        return dict(step4=None,profiler=None,longest_forecasts={})
    verified = verify_step4(step4)
    reports = root/'profiler-qualification-results-01/independent-replay.json'
    profiler = None
    if reports.is_file():
        report = json_read(reports)
        if (len(report['calls'])!=24 or len({row['call_id'] for row in report['calls']})!=24
                or report['formal_held_out_calls']!=0 or report['new_sampler_calls']!=0):
            raise ValueError('Observed profiler report changed its separate denominator')
        profiler = dict(sha256=file_hash(reports),counts=report['counts'])
    forecasts = {}
    for name in ('gaussian_d8_m256','gaussian_d128_m65536','ode_fast'):
        report = root/'longest-qualification-campaign-01/forecasts'/name/'measured-comparison.json'
        if report.is_file():
            values = json_read(report)
            if len(values['observed'])!=24 or len(values['comparisons'])!=24 or values['new_sampling_calls']!=0:
                raise ValueError('Longest-chain comparison changed its actual 24-case model frame')
            forecasts[name] = file_hash(report)
    return dict(step4=dict(sha256=file_hash(step4),verified_calibration=verified),
                profiler=profiler,longest_forecasts=forecasts)


def closeout(root, destination, waits=()):
    root = root.resolve(strict=True)
    state = snapshot(root,observe_jobs=True)
    if any(row['native_job'] and row['native_job']['active'] for row in state['batches']):
        raise ValueError('A native qualification Job still has active processes')
    sources, reports = batch_receipts(root,state)
    if destination.exists() or any(destination.resolve().is_relative_to(root/folder) for _,folder in sources):
        raise ValueError('Closeout output must be fresh and outside every raw evidence directory')
    supplements = auxiliary(root)
    destination.mkdir()
    accounting = reconcile(root,sources,destination/'global')
    recorded = [row for row in reports if row['numerical_replay'] is not None]
    result = dict(identity=accounting['identity'],scope='qualification accounting and replay linkage',
                  planned=880,accounted=accounting['attempted'],first_attempt_failures=accounting['first_failures'],
                  ledger_sha256=accounting['ledger_sha256'],plan_sha256=accounting['plan_sha256'],
                  counts=state['counts'],verified_replay_batches=len(recorded),batches=reports,
                  auxiliary=supplements,controller_waits=list(waits),formal_held_out_calls=0,new_sampling_calls=0)
    save(destination/'closeout.json',result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('evidence-output','output','host-lock'):
        parser.add_argument(f'--{name}',type=Path,required=True)
    parser.add_argument('--wait',type=Path,action='append',default=[])
    args = parser.parse_args()
    if sys.platform!='win32':
        raise ValueError('Live closeout observes native Windows Job ownership')
    sys.path.insert(0,str(ROOT/'scripts/completion'))
    from formal_runtime import host_lease

    waits = [wait_for_controller(json_read(receipt)) for receipt in args.wait]
    with host_lease(args.host_lock,'prospective closed qualification evidence audit'):
        report = closeout(args.evidence_output,args.output,waits)
    print(json.dumps({name:report[name] for name in ('planned','accounted','verified_replay_batches','ledger_sha256') }))


if __name__=='__main__':
    main()
