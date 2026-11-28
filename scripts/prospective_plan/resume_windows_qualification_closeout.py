"""Resume the Windows qualification closeout after the replacement scientific queue."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import psutil

from resume_windows_qualification_successors import PHASES, git_identity, now, read, save, sha


CLOSEOUT_COMMIT = '51612dd69d0e14ceacc84a00a63ccc5e6ffad54e'
READBACK_COMMIT = 'cf56d4c9706aad5282b9d4df0d59bb9dbfbee342'
ISSUER_COMMIT = '24761c2b1ad0d6483a19a69b3ca6358f93a2f8e0'
READBACK_SHA = '35c4b672a66f93f1cb60e30998dbe48be429b9d7544bf9efc5ce600b7308aaef'
EXPORTER_SHA = 'ea7b8d5979b62d547fb7f7721a6ea51666f9a10b6ceed32a937154489293466d'


def wait_for_science(root, started_at, record):
    base = root / 'output'
    queue = base / 'qualification-successors-recovery-01'
    registration = base / 'qualification-successors-launch-evidence-01/launch.json'
    outer = read(registration)
    started = read(queue / 'started.json')
    script = root / 'scripts/prospective_plan/resume_windows_qualification_successors.py'
    expected_tail = ['-B', str(script), '--evidence-output', str(base), '--record', str(queue)]
    if (outer['command'][1:] != expected_tail or started['coordinator_sha256'] != outer['script_sha256']
            or sha(script) != outer['script_sha256'] or started['stages'] != list(PHASES)
            or started['formal_held_out_calls'] != 0):
        raise ValueError('Unexpected scientific successor registration')
    try:
        process = psutil.Process(started['pid'])
        observed = dict(pid=process.pid, created=process.create_time(), command=process.cmdline(),
                        parent_pid=process.ppid())
    except psutil.NoSuchProcess:
        process = None
    if process is not None:
        if (abs(observed['created'] - started_at) >= .1 or observed['command'][1:] != expected_tail
                or observed['parent_pid'] != outer['pid']):
            raise ValueError('Scientific successor process no longer matches the verified launch')
        save(record / 'science-wait.json', dict(observed, observed=now(), waiting_on_native_process=True))
        process.wait()

    receipts = {}
    for phase, spec in PHASES.items():
        path = queue / f'{phase}-finished.json'
        closed = read(path)
        if closed['exit_code'] != 0 or closed['source_commit'] != spec[1]:
            raise ValueError(f'Scientific successor did not finish successfully: {phase}')
        receipts[phase] = dict(path=str(path), sha256=sha(path))
    return receipts


def fixed_checkout(root, path, commit):
    if not path.exists():
        subprocess.run(['git', 'worktree', 'add', '--detach', str(path), commit], cwd=root, check=True)
    git_identity(path, commit)


def run_stage(name, command, cwd, record, commit=None):
    save(record / f'{name}-started.json', dict(observed=now(), command=list(map(str, command)),
                                              cwd=str(cwd), source_commit=commit))
    clock = time.monotonic()
    with (record / f'{name}.stdout').open('xb') as stdout, (record / f'{name}.stderr').open('xb') as stderr:
        code = subprocess.run(command, cwd=cwd, stdout=stdout, stderr=stderr, check=False).returncode
    result = dict(exit_code=code, finished=now(), wall_seconds=time.monotonic()-clock, source_commit=commit,
                  new_sampling_calls=0, formal_held_out_calls=0)
    save(record / f'{name}-finished.json', result)
    return result


def closeout(root, record, delivery_commit, lock, rscript, r_library):
    base = root / 'output'
    source = base / 'qualification-closeout-source'
    git_identity(source, CLOSEOUT_COMMIT)
    sys.path.insert(0, str(source / 'scripts/prospective_plan'))
    from windows_gaussian_campaign import job_closed

    final = base / 'longest-qualification-campaign-01/batch-31'
    profile = base / 'profiler-qualification-results-01/independent-replay-owner'
    save(record / 'final-native-closures.json', dict(longest={name: job_closed(final / name) for name in
         ('qualification', 'independent-replay')}, profiler=job_closed(profile), observed=now()))
    python = [sys.executable, '-B']
    evidence = ['--evidence-output', str(base), '--host-lock', str(lock)]
    closing = run_stage('closeout', [*python, 'scripts/prospective_plan/qualification_closeout.py', *evidence,
                        '--output', str(base/'qualification-closeout-01')], source, record, CLOSEOUT_COMMIT)
    save(base/'qualification-closeout-exit-01.json', closing)
    if closing['exit_code']:
        return {'closeout': closing['exit_code']}

    output = base / 'private-transfer-03-corner-two'
    result = run_stage('corner-two-export', [*python, 'scripts/prospective_plan/export_second_corner.py',
                       '--scope', 'qualification', '--rscript', str(rscript), '--host-lock', str(lock),
                       '--output', str(output), '--metadata', str(base/'corner-two-return-metadata-01')], root, record)
    save(base/'corner-two-private-export-exit-01.json', result)

    r_source = base / 'qualification-r-readback-source'
    fixed_checkout(root, r_source, READBACK_COMMIT)
    r_output = base / 'qualification-r-readback-01'
    readback = base / 'run-qualification-r-after-closeout.py'
    r_args = ['--root', str(root), '--source', str(r_source), '--output', str(r_output), '--rscript', str(rscript),
              '--r-library', str(r_library), '--host-lock', str(lock), '--commit', READBACK_COMMIT, '--readback']
    owned = [*python, 'scripts/windows/run_owned_command.py', '--cwd', str(r_source), '--output',
             str(base/'qualification-r-readback-01-owned'), '--host-lock', str(lock), '--', *python, str(readback), *r_args]
    diagnostic = run_stage('r-readback', owned, r_source, record, READBACK_COMMIT)
    save(base/'qualification-r-readback-exit-01.json', diagnostic)

    plan_source = record / 'return-source'
    fixed_checkout(root, plan_source, delivery_commit)
    plan = run_stage('bounded-return', [*python, 'scripts/prospective_plan/plan_qualification_return.py', '--source',
                     str(base), '--output', str(record/'transfer'), '--source-commit', delivery_commit, '--host-lock',
                     str(lock)], plan_source, record, delivery_commit)
    codes = dict(closeout=0, corner_two_export=result['exit_code'], r_readback=diagnostic['exit_code'],
                 bounded_return=plan['exit_code'])
    if diagnostic['exit_code'] == 0:
        issuer_source = record / 'issuer-source'
        fixed_checkout(root, issuer_source, ISSUER_COMMIT)
        issuer = run_stage('qualification-issuer', [*python, 'scripts/prospective_plan/issue_windows_qualification.py',
                           *evidence, '--output', str(record/'windows_qualification.json')], issuer_source, record,
                           ISSUER_COMMIT)
        codes['qualification_issuer'] = issuer['exit_code']
    return codes


def preflight(root, record, delivery_commit):
    base = root / 'output'
    git_identity(base/'qualification-closeout-source', CLOSEOUT_COMMIT)
    for commit in (delivery_commit, READBACK_COMMIT, ISSUER_COMMIT):
        subprocess.run(['git', 'cat-file', '-e', f'{commit}^{{commit}}'], cwd=root, check=True)
    expected = ((base/'run-qualification-r-after-closeout.py', READBACK_SHA),
                (root/'scripts/prospective_plan/export_second_corner.py', EXPORTER_SHA))
    for path, digest in expected:
        if sha(path) != digest:
            raise ValueError(f'Original closeout entry point changed: {path}')
    outputs = [base/name for name in ('qualification-closeout-01', 'qualification-closeout-exit-01.json',
               'private-transfer-03-corner-two', 'corner-two-return-metadata-01', 'corner-two-private-export-exit-01.json',
               'qualification-r-readback-01', 'qualification-r-readback-01-owned', 'qualification-r-readback-exit-01.json')]
    if any(path.exists() for path in [record, *outputs]):
        raise ValueError('Closeout already contains evidence; preserve and classify it before resuming')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'record', 'host-lock', 'rscript', 'r-library'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    parser.add_argument('--delivery-commit', required=True)
    parser.add_argument('--successor-started-at', required=True, type=float)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    record = args.record.resolve()
    if (sys.platform != 'win32' or Path.cwd() != root or record.parent != root.parent/'output'
            or record.name != 'prospective-qualification-closeout-recovery-01'
            or args.host_lock.resolve(strict=True) != root.parent/'output/runtime/windows-shared-host.lock'
            or args.r_library.resolve(strict=True) != Path(os.environ['R_LIBS_USER']).resolve(strict=True)
            or not args.rscript.is_file()):
        raise ValueError('Use the original native paths and a separate new recovery receipt directory')
    preflight(root, record, args.delivery_commit)
    if args.check:
        print(json.dumps(dict(ready_for_native_wait=True, new_sampling_calls=0, formal_held_out_calls=0)))
        return 0
    record.mkdir()
    save(record / 'started.json', dict(pid=os.getpid(), observed=now(), command=sys.argv,
                                       source_sha256=sha(Path(__file__)), new_sampling_calls=0, formal_held_out_calls=0))
    try:
        save(record / 'science-closed.json', wait_for_science(root, args.successor_started_at, record))
        codes = closeout(root, record, args.delivery_commit, args.host_lock, args.rscript, args.r_library)
    except Exception as exc:
        save(record / 'failed.json', dict(error=f'{type(exc).__name__}: {exc}', observed=now()))
        raise
    save(record / 'finished.json', dict(stages=codes, observed=now(), formal_held_out_calls=0, new_sampling_calls=0))
    save(record / 'CLOSEOUT-SHA256.json', {path.name: dict(bytes=path.stat().st_size, sha256=sha(path))
                                        for path in sorted(record.iterdir()) if path.is_file()})
    return int(any(codes.values()))


if __name__ == '__main__':
    raise SystemExit(main())
