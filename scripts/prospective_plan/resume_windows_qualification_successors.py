"""Continue the two frozen controllers whose ODE predecessor was replaced."""

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import psutil


ODE_COMMIT = '6e0cb2b31548d22130f10d883075d9d0962431d2'
PHASES = {
    'longest': ('longest-campaign-source', 'cd9feea73a8502ff42b7010aae9a6395708580fe',
                'longest-qualification-campaign-01', 'windows_longest_campaign',
                ('ode-proxy-qualification', 'qualification-auxiliary-4096')),
    'profiler': ('profiler-qualification-source', '42f8996ac5cdd08a12e0771dd981b0bbffce407d',
                 'profiler-qualification-results-01', 'windows_profile_campaign',
                 ('longest-qualification', 'ode-proxy-qualification')),
}
ORIGINAL_INTENTS = {
    'longest': '1339f0b83fafd6574f3557de1cb97e6bb0a7a9c13b0e6286e2a4f838795baeb4',
    'profiler': '4ae2ea9d505a8940b3f374a4ecb776fa7c5004c33544fcc8678e73c691247040',
}


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def save(path, value):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def now():
    return datetime.now().astimezone().isoformat()


def git_identity(root, expected):
    def run(*args):
        return subprocess.check_output(['git', *args], cwd=root, text=True).strip()

    if run('rev-parse', 'HEAD') != expected or run('status', '--porcelain'):
        raise ValueError(f'Frozen source differs: {root}')


def original_invocation(base, phase):
    source, commit, output, module, waits = PHASES[phase]
    checkout = base / source
    git_identity(checkout, commit)
    root = base / output
    original = root / 'intent.json'
    if sha(original) != ORIGINAL_INTENTS[phase]:
        raise ValueError(f'Original {phase} intent changed')
    intent = read(original)
    if (Path(intent['source']) != checkout or intent['source_commit'] != commit
            or Path(intent['python']) != Path(sys.executable) or intent['formal_held_out_calls'] != 0
            or intent['r_library'] != os.environ.get('R_LIBS_USER')):
        raise ValueError(f'{phase} environment or checkout differs')
    named = {key: Path(value) for key, value in intent['arguments'].items() if key != 'wait'}
    wait_paths = [base / f'{name}-launch-01.json' for name in waits]
    if str(wait_paths) != intent['arguments']['wait'] or named['output'] != root:
        raise ValueError(f'Original {phase} proof paths differ')
    argv = []
    for key, value in named.items():
        argv.extend((f'--{key.replace("_", "-")}', str(value)))
    for path in wait_paths:
        argv.extend(('--wait', str(path)))
    return checkout, module, [*argv, '--resume'], dict(zip(waits, wait_paths, strict=True))


def wait_for_recovered_ode(base, record):
    recovery = base / 'ode-proxy-w32-recovery-01'
    launch = read(recovery / 'process.json')
    started_path = recovery / 'started.json'
    started = read(started_path)
    runner = recovery / 'launch.ps1'
    if (started['source_commit'] != ODE_COMMIT or started['pid'] != launch['pid']
            or started['formal_held_out_calls'] != 0 or Path(launch['runner']) != runner
            or sha(runner) != launch['runner_sha256']):
        raise ValueError('Unrecognized ODE recovery launcher')
    try:
        proc = psutil.Process(launch['pid'])
        created = proc.create_time()
        command = proc.cmdline()
    except psutil.NoSuchProcess:
        proc = None
    if proc is not None:
        expected = datetime.fromisoformat(launch['creation_time']).timestamp()
        if abs(created - expected) >= .1 or not any(Path(arg) == runner for arg in command if arg):
            raise ValueError('Recovered ODE controller PID was reused or cannot be identified')
        save(record / 'ode-wait.json', dict(observed=now(), pid=proc.pid, created=created, command=command,
                                            source_commit=ODE_COMMIT, waiting_on_native_process=True))
        proc.wait()
    finished_path = recovery / 'finished.json'
    finished = read(finished_path)
    if finished['exit_code'] != 0:
        raise ValueError('Recovered ODE controller did not close successfully')
    return dict(state='verified_replacement_exit', source_commit=ODE_COMMIT, pid=launch['pid'],
                observed=now(), started_sha256=sha(started_path), finished_sha256=sha(finished_path))


def saved_waits(base, record, phase, old_waits):
    """Bind unchanged historic intent strings to the actual replacement closures."""
    gate = read(record / 'ode-closed.json')
    recovery = base / 'ode-proxy-w32-recovery-01'
    if (gate['source_commit'] != ODE_COMMIT or gate['finished_sha256'] != sha(recovery/'finished.json')
            or read(recovery/'finished.json')['exit_code'] != 0):
        raise ValueError('ODE replacement exit proof changed')
    from windows_gaussian_campaign import job_closed

    ode = base / 'ode-proxy-qualification-campaign-01'
    closure = {}
    for name in ('qualification', 'independent-replay'):
        closure[name] = job_closed(ode / 'batch-25' / name)
    proofs = {'ode-proxy-qualification': dict(gate, final_batch=25, closure=closure)}
    if phase == 'longest':
        auxiliary = base / 'qualification-auxiliary-4096-execution-01'
        proofs['qualification-auxiliary-4096'] = dict(
            state='verified_native_closure',
            stages={name: job_closed(auxiliary / name) for name in
                    ('auxiliary-owned', 'independent-replay-owned', 'updated-forecast-owned')})
    else:
        receipt = record / 'longest-finished.json'
        longest = read(receipt)
        if longest['exit_code'] != 0 or longest['source_commit'] != PHASES['longest'][1]:
            raise ValueError('Recovered longest qualification did not close successfully')
        results = base / PHASES['longest'][2]
        proofs['longest-qualification'] = dict(
            state='verified_replacement_exit', finished_sha256=sha(receipt),
            final_batch=31, closure={name: job_closed(results/'batch-31'/name) for name in
                                    ('qualification', 'independent-replay')})
    bound = [(read(path), dict(proofs[alias], previous_launch_sha256=sha(path)))
             for alias, path in old_waits.items()]

    def wait(receipt):
        for historical, outcome in bound:
            if receipt == historical:
                return outcome
        raise ValueError('Frozen controller requested an unbound predecessor')

    return wait


def execute_child(base, record, phase):
    from importlib import import_module

    checkout, module, argv, old_waits = original_invocation(base, phase)
    if Path.cwd() != checkout:
        raise ValueError('Successor must run from its original fixed worktree')
    sys.path.insert(0, str(checkout / 'scripts/prospective_plan'))
    campaign = import_module(module)
    campaign.wait_for_controller = saved_waits(base, record, phase, old_waits)
    sys.argv[1:] = argv
    campaign.main()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-output', type=Path, required=True)
    parser.add_argument('--record', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--child', choices=tuple(PHASES))
    args = parser.parse_args()
    base = args.evidence_output.resolve(strict=True)
    record = args.record.resolve()
    if sys.platform != 'win32' or record.parent != base or record.name != 'qualification-successors-recovery-01':
        raise ValueError('Use the original Windows evidence root and separate recovery receipts')
    if args.child:
        execute_child(base, record, args.child)
        return 0

    checkouts = {phase: original_invocation(base, phase)[0] for phase in PHASES}
    if args.check:
        print(json.dumps(dict(verified_original_intents=list(checkouts), new_executions=0,
                              formal_held_out_calls=0)))
        return 0

    record.mkdir()
    save(record / 'started.json', dict(pid=os.getpid(), observed=now(), coordinator_sha256=sha(Path(__file__)),
                                       stages=list(checkouts), formal_held_out_calls=0))
    save(record / 'ode-closed.json', wait_for_recovered_ode(base, record))
    for phase, checkout in checkouts.items():
        command = [sys.executable, '-B', str(Path(__file__).resolve()), '--evidence-output', str(base),
                   '--record', str(record), '--child', phase]
        commit = PHASES[phase][1]
        save(record / f'{phase}-started.json', dict(command=command, source_commit=commit, observed=now()))
        with (record / f'{phase}.stdout').open('xb') as out, (record / f'{phase}.stderr').open('xb') as err:
            code = subprocess.run(command, cwd=checkout, stdout=out, stderr=err, check=False).returncode
        save(record / f'{phase}-finished.json', dict(exit_code=code, source_commit=commit, observed=now()))
        if code:
            return code
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
