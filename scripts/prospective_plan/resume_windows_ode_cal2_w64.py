"""Preserve the December 1 interrupted window 64 attempt and continue the sealed Windows campaign."""

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import sys

import psutil

from resume_windows_ode_w32 import COMMIT, WORKER_SHA256, preserve, snapshot


STOP_SHA256 = 'a7166561f464defdc14e81aea9448c334beea00a8ad4cbf297f4b46897d6d843'
PAIR_SHA256 = 'a830406fe0fb8115907ae51f7374caea3b41f1d93f261ac67d4111f05b0cff88'
ARCHIVE = 'ode-proxy-cal2-w64-interrupted-originals-01'
ATTEMPT = 'calibration-2-w64'


def configure(source):
    sys.path[:0] = [str(source / part) for part in (
        'scripts/prospective_plan', 'scripts/prospective_torch', 'scripts/completion',
        'scripts/windows', 'r-package/inst/python')]
    import windows_ode_campaign as campaign

    if source != campaign.ROOT or campaign.git_identity() != COMMIT:
        raise ValueError('Recovery requires the clean frozen scientific checkout')
    return campaign


def preserve_interruption(source, archive, lock):
    from audit_real_calibration import verify_attempt
    from formal_runtime import atomic_json, file_hash, host_lease
    from gaussian_evidence import json_read
    from job_objects import observe_named_job
    from ode_proxy_inputs import declaration, verify_input

    base = source.parent
    shared = base.parent.parent / 'output'
    root = base / 'ode-proxy-qualification-campaign-01'
    run = root / 'calibrations/ode_normal-n1024'
    work = run / 'campaign'
    attempt = work / 'cpu-mala' / ATTEMPT
    owner = run / 'owned/development-calibration'
    previous = base / 'ode-proxy-w32-recovery-01'
    stop = base / 'prospective-native-user-stop-20261201-214340/native-stop-verification.json'
    pair = previous / 'calibration-2-sequential-closed-01.json'
    if (archive != base / ARCHIVE or lock != shared / 'runtime/windows-shared-host.lock'
            or not lock.is_file() or file_hash(stop) != STOP_SHA256 or file_hash(pair) != PAIR_SHA256):
        raise ValueError('Pause evidence, shared lock or preservation destination differs')
    stopped = json_read(stop)
    bound = json_read(pair)
    if (Path(stopped['attempt']) != attempt or stopped['attempt_status'] != 'interrupted_without_terminal'
            or stopped['formal_held_out_calls'] != 0 or stopped['original_task_processes_remaining']
            or stopped['calibration_full_counts'] != {'completed': 77, 'not_started': 882, 'attempt_without_terminal': 1}
            or stopped['calibration_probe_counts'] != {'completed': 11, 'not_started': 133}
            or stopped['qualification_counts'] != {'completed': 576, 'not_started': 304}):
        raise ValueError('Unexpected scope or progress at the pause')
    actions = stop.with_name('process-actions.jsonl')
    if file_hash(actions) != stopped['process_actions_sha256']:
        raise ValueError('Pause actions changed')
    records = [json.loads(line) for line in actions.read_bytes().splitlines()]
    recorded = records[0]
    if (recorded['action'] != 'pause_intent' or recorded['job'] != stopped['original_job']['job_name']
            or records[-1]['action'] != 'quiescence' or records[-1]['original_job_members_remaining']):
        raise ValueError('Pause native quiescence is not bound to this Job')
    processes = [recorded[key] for key in ('driver', 'owner', 'worker')]
    processes.extend(row for row in records if row['action'] == 'stop_verified_dispatcher')
    for row in processes:
        try:
            live = psutil.Process(row['pid'])
            if abs(live.create_time() - row['created']) < .1:
                raise ValueError(f'Original process still exists: {live.pid}')
        except psutil.NoSuchProcess:
            pass
    job = observe_named_job(stopped['original_job']['job_name'])
    if job['state'] != 'absent':
        raise ValueError('Original managed Job still exists')
    inputs = work / 'inputs/calibration-2'
    arrays = verify_input(inputs, declaration('calibration', 'ode_normal', 1024, 2))
    if (file_hash(inputs / 'manifest.json') != stopped['input_manifest_sha256']
            or stopped['input_manifest_sha256'] != bound['original_input_sha256']
            or arrays != bound['actual_array_sha256s']
            or file_hash(source / 'scripts/prospective_torch/ode_proxy_first_use.py') != WORKER_SHA256):
        raise ValueError('Frozen actual arrays or numerical worker differ')
    wrappers = tuple(previous / name for name in ('launch.ps1', 'process.json', 'started.json',
                                                 'finished.json', 'stdout.log', 'stderr.log'))
    queue = (base / 'qualification-successors-recovery-01',
             base / 'qualification-successors-launch-evidence-01',
             shared / 'prospective-qualification-closeout-recovery-01',
             shared / 'prospective-qualification-closeout-launch-02')
    originals = (attempt, owner, owner.with_suffix('.stdout'), owner.with_suffix('.stderr'), *wrappers, *queue)
    if owner.with_suffix('.json').exists() or (archive / owner.with_suffix('.json').name).exists():
        originals = (*originals, owner.with_suffix('.json'))
    moves = tuple((path, archive / path.name) for path in originals)
    for old, new in moves:
        if old.resolve() != old or new.resolve() != new or old.drive != new.drive:
            raise ValueError(f'Preservation requires original same-volume paths: {old}')
    with host_lease(root / 'controller.lock', 'preserve paused ODE controller'):
        with host_lease(lock, 'preserve second CPU/MALA calibration window 64'):
            if shutil.disk_usage(root).free < 4 * 1024**3:
                raise ValueError('At least 4 GiB free is required before recovery')
            if (archive / 'preserved.json').exists():
                raise ValueError('Preservation already completed; use the existing receipt')
            pending = archive / 'preservation-intent.json'
            if pending.exists():
                receipt = json_read(pending)
                if (receipt['source_commit'], receipt['stop_receipt_sha256'], receipt['adapter_sha256']) != (
                        COMMIT, STOP_SHA256, file_hash(Path(__file__))):
                    raise ValueError('Pending preservation identity differs')
            else:
                if archive.exists() or not all(path.exists() for path in originals):
                    raise ValueError('Expected all paused originals and a fresh preservation directory')
                partial = {path.relative_to(attempt).as_posix(): snapshot(path, file_hash)
                           for path in attempt.rglob('*') if path.is_file()}
                if partial != stopped['original_partial_assets']:
                    raise ValueError('The partial task changed after the pause')
                started = json_read(owner / 'started.json')
                finish = json_read(owner / 'finished.json')
                intent = json_read(attempt / 'intent.json')
                if (file_hash(owner / 'finished.json') != stopped['original_owner_receipt_sha256']
                        or finish['exit_code'] != 0xE029 or finish['job_final']['active_processes'] != 0
                        or (owner / 'ownership.ndjson').stat().st_size != stopped['original_owner_observation_bytes']
                        or json_read(owner / 'job-intent.json')['name'] != job['job_name']
                        or started['source_commit'] != COMMIT or started['command'][-1] != '--resume'
                        or intent['binding']['input_manifest'] != stopped['input_manifest_sha256']
                        or intent['binding']['worker'] != WORKER_SHA256
                        or (work / 'cpu-mala/calibration-3-00-prediction/intent.json').exists()):
                    raise ValueError('The interrupted native Job or paused attempt differs')
                terminals = {}
                for terminal in sorted(work.glob('*/*/terminal.json')):
                    case = terminal.parent
                    address = '-'.join(case.name.split('-')[:2])
                    verify_attempt(case, work / 'inputs' / address, case.parent.name.split('-')[1], False)
                    terminals[terminal.relative_to(work).as_posix()] = file_hash(terminal)
                if (len(terminals) != 88 or terminals.get('cpu-mala/calibration-2-sequential/terminal.json')
                        != bound['baseline_terminal_sha256']):
                    raise ValueError('Closed attempt frame differs from the pause')
                frozen_frame = stop.with_name('calibration-snapshot.json')
                if file_hash(frozen_frame) != stopped['calibration_snapshot_sha256']:
                    raise ValueError('Original pause ledger changed')
                frozen_terminals = {
                    Path(row['attempt']).relative_to('calibrations/ode_normal-n1024/campaign').joinpath('terminal.json').as_posix():
                    row['terminal_sha256']
                    for cell in json_read(frozen_frame)['cells'] for row in cell['attempts']
                    if row['terminal_sha256'] is not None
                }
                if terminals != frozen_terminals:
                    raise ValueError('Previously sealed terminal bytes changed since pause')
                journal = owner / 'ownership.ndjson'
                first, end = stopped['original_owner_observation_tail_range']
                if not 0 <= first < end == journal.stat().st_size or end - first > 1024**2:
                    raise ValueError('Unexpected native ownership tail bounds')
                with journal.open('rb') as stream:
                    stream.seek(first)
                    tail_sha = hashlib.sha256(stream.read(end - first)).hexdigest()
                if tail_sha != stopped['original_owner_observation_tail_sha256']:
                    raise ValueError('Native ownership log changed after the pause')
                inventory = {saved.name: snapshot(original, file_hash) for original, saved in moves}
                receipt = dict(source_commit=COMMIT, stop_receipt_sha256=STOP_SHA256,
                               adapter_sha256=file_hash(Path(__file__)), original_job=job,
                               original_locations={saved.name: str(original) for original, saved in moves},
                               original_assets=inventory, reused_terminal_sha256s=terminals,
                               original_task_intent=intent, original_stage_command=started['command'],
                               input_manifest_sha256=stopped['input_manifest_sha256'], input_assets=arrays,
                               qualification_completed=576, original_attempt_wall_seconds=None,
                               original_owned_job_wall_seconds=finish['seconds'], formal_held_out_calls=0)
                archive.mkdir()
                atomic_json(pending, receipt)
            if receipt['original_locations'] != {saved.name: str(original) for original, saved in moves}:
                raise ValueError('Pending path bindings changed')
            preserve(moves, receipt['original_assets'], file_hash)
            atomic_json(archive / 'preserved.json', dict(receipt, observed=datetime.now().astimezone().isoformat()))


def resume(source, archive, remaining, campaign):
    from formal_runtime import file_hash
    from gaussian_evidence import json_read

    receipt = json_read(archive / 'preserved.json')
    if (archive != source.parent / ARCHIVE or receipt['stop_receipt_sha256'] != STOP_SHA256
            or receipt['source_commit'] != COMMIT or receipt['adapter_sha256'] != file_hash(Path(__file__))
            or any(not (archive / item).exists() for item in receipt['original_assets'])):
        raise ValueError('Original stopped attempt preservation is missing or differs')

    class RecoveryCampaign(campaign.OdeCampaign):
        def stage(self, owner, child):
            dev = self.root / 'calibrations/ode_normal-n1024/owned/development-calibration'
            if owner == dev:
                child = [*child, '--resume']
                if [sys.executable, '-B', *map(str, child)] != receipt['original_stage_command']:
                    raise ValueError('The managed calibration command changed on resume')
            return super().stage(owner, child)

    campaign.OdeCampaign = RecoveryCampaign
    sys.argv[1:] = remaining
    campaign.main()


def main():
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument('--preservation', type=Path, required=True)
    parser.add_argument('--prepare', type=Path)
    args, remaining = parser.parse_known_args()
    source = Path.cwd()
    campaign = configure(source)
    archive = args.preservation.absolute()
    if sys.platform != 'win32' or archive.resolve() != archive:
        raise ValueError('Use the original native Windows paths')
    if args.prepare is not None:
        if remaining:
            raise ValueError('Preservation cannot dispatch tasks')
        preserve_interruption(source, archive, args.prepare.resolve(strict=True))
    else:
        if '--resume' not in remaining:
            raise ValueError('Existing campaign requires explicit resume')
        resume(source, archive, remaining, campaign)


if __name__ == '__main__':
    main()
