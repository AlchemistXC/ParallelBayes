"""Preserve the interrupted fifth CPU/MALA ODE window 8 and resume its campaign."""

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
import shutil
import sys

import psutil

from resume_windows_ode_cal2_w64 import configure
from resume_windows_ode_w32 import COMMIT, WORKER_SHA256, preserve, snapshot


STOP = 'prospective-native-user-stop-20261205-185448/native-stop-verification.json'
STOP_SHA256 = '91db36f8d0496ad082468bca1a5179c5c0d0e17a9869a6a612bb19fe1bb487a0'
ARCHIVE = 'ode-proxy-cal5-w8-interrupted-originals-01'
ATTEMPT = 'calibration-5-w8'


def location(base):
    campaign = base / 'ode-proxy-qualification-campaign-01'
    return campaign, campaign / 'calibrations/ode_normal-n1024'


def verify_quiescence(action, job):
    if job['state'] != 'absent':
        raise ValueError('The previous native Job still exists')
    recorded = [*action['dispatchers'], action['runner_owner']]
    recorded.extend(dict(pid=row['pid'], created=row['creation_filetime'] / 10**7 - 11644473600)
                    for row in action['native_members'])
    for row in recorded:
        try:
            p = psutil.Process(row['pid'])
            if abs(p.create_time() - row['created']) < .1:
                raise ValueError(f'The previous process still exists: {p.pid}')
        except psutil.NoSuchProcess:
            pass
    scripts = ('/resume_windows_ode_cal2_w64.py', '/resume_windows_ode_cal3_prediction.py',
               '/resume_windows_ode_cal5_w8.py',
               '/resume_windows_qualification_successors.py', '/resume_windows_qualification_closeout.py',
               '/ode-proxy-w32-recovery-01/launch.ps1', '/ode-proxy-qualification-campaign-01')
    for process in psutil.process_iter(('cmdline',)):
        if process.pid in (psutil.Process().pid, psutil.Process().ppid()):
            continue
        args = (arg.casefold().replace('\\', '/') for arg in (process.info['cmdline'] or [])[1:]
                if len(arg) < 500 and '\n' not in arg and not arg.startswith('--'))
        if any(arg.endswith(scripts) or '/ode-proxy-qualification-campaign-01/' in arg for arg in args):
            raise ValueError(f'A related process is still running: {process.pid}')


def json_read_bytes_first_line(path):
    with path.open('rb') as stream:
        return json.loads(stream.readline())


def prepare(source, archive, lock):
    from audit_real_calibration import verify_attempt
    from formal_runtime import atomic_json, file_hash, host_lease
    from gaussian_evidence import json_read
    from job_objects import observe_named_job
    from ode_proxy_inputs import declaration, verify_input

    base = source.parent
    shared = base.parent.parent / 'output'
    campaign, stage = location(base)
    work = stage / 'campaign'
    prior = base / 'ode-proxy-w32-recovery-01'
    owner = stage / 'owned/development-calibration'
    attempt = work / 'cpu-mala' / ATTEMPT
    stop_path = shared / STOP
    if archive != base / ARCHIVE or lock != shared / 'runtime/windows-shared-host.lock' or file_hash(stop_path) != STOP_SHA256:
        raise ValueError('Pause evidence, lock or archive path differs')
    stop = json_read(stop_path)
    actions = stop_path.with_name('process-actions.jsonl')
    if file_hash(actions) != stop['process_actions_sha256']:
        raise ValueError('The stop action log differs')
    action = json_read_bytes_first_line(actions)
    job = observe_named_job(stop['native_job']['job_name'])
    if (action['job'] != job['job_name'] or stop['native_job_exit_code'] != 0xE029
            or stop['native_job_last_active_processes'] or stop['dispatched_new_tasks']
            or stop['complete_calibration_counts'] != {'completed': 92, 'not_started': 867, 'attempt_without_terminal': 1}
            or stop['probe_counts'] != {'completed': 14, 'not_started': 130}
            or stop['qualification_counts'] != {'completed': 576, 'not_started': 304}):
        raise ValueError('Unexpected paused campaign frame')
    verify_quiescence(action, job)
    originals = (attempt, owner, owner.with_suffix('.stdout'), owner.with_suffix('.stderr'),
                 *(prior / name for name in ('launch.ps1', 'process.json', 'started.json', 'finished.json', 'stdout.log', 'stderr.log')),
                 base / 'qualification-successors-recovery-01', base / 'qualification-successors-launch-evidence-01',
                 shared / 'prospective-qualification-closeout-recovery-01',
                 shared / 'prospective-qualification-closeout-launch-02')
    moves = [(path, archive / path.name) for path in originals]
    if any(old.resolve() != old or saved.resolve() != saved or old.drive != saved.drive for old, saved in moves):
        raise ValueError('Preservation requires the same-volume original paths')
    with host_lease(campaign / 'controller.lock', 'preserve interrupted ODE window 8'):
        with host_lease(lock, 'preserve interrupted ODE window 8'):
            if shutil.disk_usage(campaign).free < 4 * 1024**3:
                raise ValueError('At least 4 GiB free is required before recovery')
            finished, pending = archive / 'preserved.json', archive / 'preservation-intent.json'
            if finished.exists():
                raise ValueError('Already preserved; use the existing receipt')
            binding = dict(source_commit=COMMIT, stop_receipt_sha256=STOP_SHA256,
                           adapter_sha256=file_hash(Path(__file__)),
                           original_locations={saved.name: str(old) for old, saved in moves})
            if pending.exists():
                receipt = json_read(pending)
                if any(receipt[key] != value for key, value in binding.items()):
                    raise ValueError('Pending preservation identity differs')
            else:
                if archive.exists() or not all(path.exists() for path in originals):
                    raise ValueError('Expected all original artifacts and a new destination')
                old_intent = json_read(attempt / 'intent.json')
                inputs = work / 'inputs/calibration-5'
                arrays = verify_input(inputs, declaration('calibration', 'ode_normal', 1024, 5))
                partial = {p.relative_to(attempt).as_posix(): snapshot(p, file_hash)
                           for p in attempt.rglob('*') if p.is_file()}
                if (Path(stop['attempt']) != attempt or stop['attempt_status'] != 'interrupted_without_terminal'
                        or partial != stop['original_partial_assets'] or (attempt / 'terminal.json').exists()
                        or (work / 'cpu-mala/calibration-5-w16/intent.json').exists()
                        or file_hash(inputs / 'manifest.json') != stop['original_input_manifest_sha256']
                        or arrays != stop['original_actual_input_hashes']
                        or old_intent['binding']['input_manifest'] != stop['original_input_manifest_sha256']
                        or old_intent['binding']['worker'] != WORKER_SHA256
                        or file_hash(source / 'scripts/prospective_torch/ode_proxy_first_use.py') != WORKER_SHA256):
                    raise ValueError('Interrupted window 8 or original actual input differs')
                finish = json_read(owner / 'finished.json')
                started = json_read(owner / 'started.json')
                observation = owner / 'ownership.ndjson'
                first, last = stop['original_owner_observation_tail_range']
                with observation.open('rb') as stream:
                    stream.seek(first)
                    tail = hashlib.sha256(stream.read(last - first)).hexdigest()
                if (file_hash(owner / 'finished.json') != stop['owner_terminal_sha256']
                        or file_hash(prior / 'finished.json') != stop['outer_terminal_sha256']
                        or finish['exit_code'] != 0xE029 or finish['job_final']['active_processes'] != 0
                        or observation.stat().st_size != stop['original_owner_observation_bytes']
                        or tail != stop['original_owner_observation_tail_sha256']
                        or json_read(owner / 'job-intent.json')['name'] != job['job_name']
                        or started['source_commit'] != COMMIT or started['command'][-1] != '--resume'):
                    raise ValueError('The previous owner termination evidence differs')
                inventory = {saved.name: snapshot(old, file_hash) for old, saved in moves}
                pause_frame = stop_path.with_name('calibration-snapshot.json')
                if file_hash(pause_frame) != stop['calibration_snapshot_sha256']:
                    raise ValueError('Pause accounting frame changed')
                expected = {Path(row['attempt']).relative_to('calibrations/ode_normal-n1024/campaign')
                            .joinpath('terminal.json').as_posix(): row['terminal_sha256']
                            for cell in json_read(pause_frame)['cells'] for row in cell['attempts']
                            if row['terminal_sha256'] is not None}
                terminals = {}
                for terminal in sorted(work.glob('*/*/terminal.json')):
                    case = terminal.parent
                    address = '-'.join(case.name.split('-')[:2])
                    verify_attempt(case, work / 'inputs' / address, case.parent.name.split('-')[1], False)
                    terminals[terminal.relative_to(work).as_posix()] = file_hash(terminal)
                if terminals != expected or len(terminals) != 106 or stop['formal_held_out_calls'] != 0:
                    raise ValueError('The closed attempt frame differs from the pause')
                receipt = dict(binding, original_assets=inventory, original_job=job,
                               reused_terminal_sha256s=terminals, original_task_intent=old_intent,
                               original_stage_command=started['command'], input_assets=arrays,
                               input_manifest_sha256=stop['original_input_manifest_sha256'], original_attempt_wall_seconds=None,
                               original_owned_job_wall_seconds=finish['seconds'], qualification_completed=576,
                               formal_held_out_calls=0)
                archive.mkdir()
                atomic_json(pending, receipt)
            preserve(moves, receipt['original_assets'], file_hash)
            atomic_json(finished, dict(receipt, observed=datetime.now().astimezone().isoformat()))


def resume(source, archive, argv, campaign):
    from formal_runtime import file_hash
    from gaussian_evidence import json_read
    from ode_proxy_inputs import declaration, verify_input

    campaign_path, stage = location(source.parent)
    receipt = json_read(archive / 'preserved.json')
    attempt = stage / 'campaign/cpu-mala' / ATTEMPT
    inputs = stage / 'campaign/inputs/calibration-5'
    if (archive != source.parent / ARCHIVE or receipt['stop_receipt_sha256'] != STOP_SHA256
            or receipt['source_commit'] != COMMIT or receipt['adapter_sha256'] != file_hash(Path(__file__))
            or any(not (archive / item).exists() for item in receipt['original_assets'])
            or Path(argv[argv.index('--output') + 1]) != campaign_path or attempt.exists()
            or file_hash(inputs / 'manifest.json') != receipt['input_manifest_sha256']
            or verify_input(inputs, declaration('calibration', 'ode_normal', 1024, 5)) != receipt['input_assets']
            or any(file_hash(stage / 'campaign' / key) != value for key, value in receipt['reused_terminal_sha256s'].items())):
        raise ValueError('The original preservation receipt, frozen inputs or completed frame differ')

    class RecoveryCampaign(campaign.OdeCampaign):
        def stage(self, owner, child):
            if owner == stage / 'owned/development-calibration':
                child = [*child, '--resume']
                if [sys.executable, '-B', *map(str, child)] != receipt['original_stage_command']:
                    raise ValueError('The managed calibration command changed on resume')
            return super().stage(owner, child)

    campaign.OdeCampaign = RecoveryCampaign
    sys.argv[1:] = argv
    campaign.main()


def main():
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument('--preservation', type=Path, required=True)
    parser.add_argument('--prepare', type=Path)
    args, remaining = parser.parse_known_args()
    source = Path.cwd()
    archive = args.preservation.absolute()
    if sys.platform != 'win32' or archive.resolve() != archive:
        raise ValueError('Use the original native Windows paths')
    campaign = configure(source)
    if args.prepare:
        if remaining:
            raise ValueError('Preservation cannot dispatch tasks')
        prepare(source, archive, args.prepare.resolve(strict=True))
    elif '--resume' in remaining:
        resume(source, archive, remaining, campaign)
    else:
        raise ValueError('Existing campaign requires explicit resume')


if __name__ == '__main__':
    main()
