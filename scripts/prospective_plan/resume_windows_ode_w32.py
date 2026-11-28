"""Resume the explicitly interrupted Nov 27 synthetic ODE calibration on Windows."""

import argparse
from datetime import datetime
from pathlib import Path
import shutil
import stat
import subprocess
import sys


COMMIT = '6e0cb2b31548d22130f10d883075d9d0962431d2'
STOP = 'prospective-native-user-stop-20261127-230148-2745/native-stop-verification.json'
STOP_SHA256 = '59c4991a2da36b2fe907bce68a45680f3272b66310531224e35fc9cb03171733'
BASELINE_SHA256 = '51d419bb92eee78e49c858213777488f78ba5ddb8ac3225464b4e4bef576d92a'
WORKER_SHA256 = '0cced1c7508d6d753201c0f1b0f9aad8a786bf8210ff5dfe7eedea1f3242e2a5'


def snapshot(path, file_hash):
    """Hash files without traversing directory junctions or symbolic links."""
    info = path.lstat()
    if path.is_symlink() or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f'Reparse point in recovery evidence: {path}')
    if path.is_dir():
        return {child.name: snapshot(child, file_hash) for child in sorted(path.iterdir())}
    if not path.is_file():
        raise ValueError(f'Recovery evidence is not a regular file: {path}')
    return dict(bytes=info.st_size, sha256=file_hash(path))


def preserve(moves, inventory, file_hash):
    """Move exact files/directories, continuing safely after a partial move."""
    for original, saved in moves:
        if original.exists() == saved.exists():
            raise ValueError(f'Expected exactly one copy of {saved.name}')
        actual = original if original.exists() else saved
        if snapshot(actual, file_hash) != inventory[saved.name]:
            raise ValueError(f'Interrupted artifact changed: {actual}')
        if actual == original:
            original.rename(saved)  # On Windows rename does not replace an existing destination.


def setup(source, archive):
    import windows_ode_campaign as campaign
    from audit_real_calibration import verify_attempt
    from formal_runtime import atomic_json, file_hash, host_lease
    from gaussian_evidence import json_read
    from job_objects import observe_named_job
    from ode_proxy_inputs import declaration, verify_input

    if source != campaign.ROOT or Path.cwd() != source or campaign.git_identity() != COMMIT:
        raise ValueError('Recovery requires the clean, original execution checkout')

    class RecoveryCampaign(campaign.OdeCampaign):
        def stage(self, owner, child):
            root = self.root / 'calibrations/ode_normal-n1024'
            if owner == root / 'owned/development-calibration':
                same_stage = [sys.executable, '-B', *map(str, child)]
                completed = archive / 'preserved.json'
                if completed.exists():
                    receipt = json_read(completed)
                    if (receipt['source_commit'] != COMMIT or receipt['original_command'] != same_stage
                            or receipt['stop_receipt_sha256'] != STOP_SHA256
                            or receipt['recovery_adapter_sha256'] != file_hash(Path(__file__))
                            or any(not (archive / name).exists() for name in receipt['original_assets'])):
                        raise ValueError('Archived recovery binding differs')
                else:
                    with host_lease(self.args.host_lock, 'preserve interrupted ODE calibration'):
                        self.preserve_original(root, owner, same_stage)
                child = [*child, '--resume']
            return super().stage(owner, child)

        def preserve_original(self, root, owner, command):
            stop_path = self.root.parent / STOP
            baseline_path = self.root.parent / 'ode-proxy-normal-n1024-cpu-mala-fit-1-sequential-closed-01.json'
            if (archive.parent != self.root.parent.resolve() or archive == self.root.resolve()
                    or archive == source or self.root.resolve() != self.root
                    or file_hash(stop_path) != STOP_SHA256 or file_hash(baseline_path) != BASELINE_SHA256):
                raise ValueError('Stop evidence or recovery destination differs')
            if shutil.disk_usage(self.root).free < 4 * 1024**3:
                raise ValueError('At least 4 GiB free is required before recovery')
            original_files = json_read(stop_path)
            observations = [observe_named_job(name) for name in original_files['checked_jobs']]
            if any(job['state'] != 'absent' for job in observations):
                raise ValueError('An original Job still exists; leave all attempts in place')
            baseline = json_read(baseline_path)
            work = root / 'campaign'
            attempt = work / 'cpu-mala/fit-1-w32'
            frozen = work / 'inputs/fit-1'
            worker = source / 'scripts/prospective_torch/ode_proxy_first_use.py'
            if (str(attempt) != original_files['current_attempt']
                    or file_hash(worker) != WORKER_SHA256
                    or file_hash(frozen / 'manifest.json') != baseline['input_manifest_sha256']
                    or verify_input(frozen, declaration('fit', 'ode_normal', 1024, 1)) != baseline['input_assets']):
                raise ValueError('Interrupted attempt or frozen actual arrays differ')
            lock = self.args.host_lock.resolve(strict=True)
            if lock != (source.parents[2] / 'output/runtime/windows-shared-host.lock').resolve(strict=True):
                raise ValueError('Recovery must use the original project host lock')
            moves = tuple((path, archive / path.name) for path in
                          (attempt, owner, owner.with_suffix('.stdout'), owner.with_suffix('.stderr')))
            for old, new in moves:
                if old.resolve() != old or new.resolve() != new or old.drive != new.drive:
                    raise ValueError(f'Recovery move crosses the expected Windows paths: {old}')
            pending = archive / 'preservation-intent.json'
            if pending.exists():
                receipt = json_read(pending)
                if (receipt['source_commit'] != COMMIT or receipt['original_command'] != command
                        or receipt['stop_receipt_sha256'] != STOP_SHA256
                        or receipt['recovery_adapter_sha256'] != file_hash(Path(__file__))):
                    raise ValueError('Pending preservation is for a different command')
            else:
                started = json_read(owner / 'started.json')
                attempt_intent = json_read(attempt / 'intent.json')
                if (started['command'] != command or started['source_commit'] != COMMIT
                        or json_read(owner / 'job-intent.json')['name'] not in original_files['checked_jobs']
                        or attempt_intent['binding']['input_manifest'] != baseline['input_manifest_sha256']
                        or attempt_intent['binding']['worker'] != WORKER_SHA256
                        or (owner / 'finished.json').exists() or owner.with_suffix('.json').exists()):
                    raise ValueError('The interrupted stage no longer matches its original launch')
                for relative, expected in original_files['attempt_artifacts'].items():
                    path = attempt / relative
                    actual = snapshot(path, file_hash) if path.exists() else None
                    if actual != expected:
                        raise ValueError(f'Interrupted attempt changed after stop: {relative}')
                terminals = {}
                for terminal in sorted(work.glob('*/*/terminal.json')):
                    case = terminal.parent
                    address = '-'.join(case.name.split('-')[:2])
                    verify_attempt(case, work / 'inputs' / address, case.parent.name.split('-')[1], False)
                    terminals[terminal.relative_to(work).as_posix()] = file_hash(terminal)
                if len(terminals) != 70 or terminals.get('cpu-mala/fit-1-sequential/terminal.json') != baseline['terminal_sha256']:
                    raise ValueError('Closed attempts differ from the stop inventory')
                receipt = dict(source_commit=COMMIT, recovery_adapter_sha256=file_hash(Path(__file__)),
                               stop_receipt_sha256=STOP_SHA256, original_command=command,
                               resumed_command=[*command, '--resume'], stop_observations=observations,
                               attempt_class='user_interruption_without_terminal', original_elapsed_seconds=None,
                               frozen_input_manifest_sha256=baseline['input_manifest_sha256'],
                               frozen_input_assets=baseline['input_assets'], reused_terminal_sha256s=terminals,
                               qualification_completed_before_resume=original_files['qualification']['completed'],
                               formal_held_out_calls=0, original_locations={new.name: str(old) for old, new in moves},
                               original_assets={new.name: snapshot(old, file_hash) for old, new in moves})
                archive.mkdir()
                atomic_json(pending, receipt)
            preserve(moves, receipt['original_assets'], file_hash)
            atomic_json(archive / 'preserved.json', dict(receipt, observed=datetime.now().astimezone().isoformat()))

    campaign.OdeCampaign = RecoveryCampaign
    return campaign


def main():
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument('--preservation', type=Path, required=True)
    wrapper, remaining = parser.parse_known_args()
    source = Path.cwd()
    sys.path[:0] = [str(source / 'scripts' / name) for name in ('prospective_plan', 'completion', 'windows')]
    archive = wrapper.preservation.absolute()
    if archive.resolve() != archive or archive.name != 'ode-proxy-w32-interrupted-originals-01':
        raise ValueError('Use the named recovery evidence directory next to the old campaign')
    sys.argv[1:] = remaining
    setup(source, archive).main()


if __name__ == '__main__':
    main()
