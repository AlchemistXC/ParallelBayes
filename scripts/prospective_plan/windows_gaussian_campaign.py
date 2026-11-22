"""Serial native controller for prespecified Gaussian qualification batches 4–13."""

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import psutil

from audit_qualification import file_hash
from gaussian_evidence import json_read
from gaussian_qualification_plan import ROOT, grouped_plan
from prepare_gaussian_qualification import verify
from nuts_long import save
from qualification_batches import batches
from run_gaussian_qualification import calibration_binding, previous_binding, step_four_calibration


ALL_BATCHES = tuple(range(4, 14))
EXISTING = {('gaussian_d8_m256', 1024), ('gaussian_d8_m65536', 1024), ('gaussian_d128_m256', 1024)}
SHORT_REPLICATES = (8, 9, 10)
WINDOWS_SCRIPTS = ROOT / 'scripts/windows'


def block_plan():
    acquired = set(EXISTING)
    blocks = []
    for row in grouped_plan():
        if row['batch'] not in ALL_BATCHES:
            continue
        keys = sorted({(item['model'], item['retained']) for item in row['inputs']})
        blocks.append(dict(batch=row['batch'], task_count=row['task_count'], calibration=keys,
                           new_calibration=[key for key in keys if key not in acquired],
                           requires_short_forecasts=row['batch'] >= 11))
        acquired.update(keys)
    if (tuple(block['batch'] for block in blocks) != ALL_BATCHES
            or sum(block['task_count'] for block in blocks) != 400):
        raise ValueError('Unexpected Gaussian campaign inventory')
    return blocks


def wait_for_controller(receipt):
    pid = receipt['pid']
    try:
        proc = psutil.Process(pid)
        created = proc.create_time()
        actual = proc.cmdline()
    except psutil.NoSuchProcess:
        return dict(pid=pid, state='absent_when_checked')
    argv = receipt.get('argv', receipt.get('args'))
    if not argv or '-File' not in argv:
        raise ValueError('Recorded controller identity is incomplete')
    script = argv[argv.index('-File') + 1]
    expected = datetime.fromisoformat(receipt['creation_time']).timestamp()
    if abs(expected - created) >= .1 or not any(
            os.path.normcase(argument) == os.path.normcase(script) for argument in actual):
        raise ValueError('Live controller identity differs from its launch receipt')
    proc.wait()
    return dict(pid=pid, state='exited_after_wait', creation_time=created, script=script)


def job_closed(owner):
    sys.path.insert(0, str(WINDOWS_SCRIPTS))
    from job_objects import observe_named_job

    result = json_read(owner / 'finished.json')
    name = json_read(owner / 'job-intent.json')['name']
    live = observe_named_job(name)
    if (result['exit_code'] != 0 or result['error'] is not None or result['job_final']['active_processes'] != 0
            or (live['state'] != 'absent' and live['active_processes'] != 0)):
        raise ValueError(f'The owned stage did not reach a verified closed terminal state: {owner}')
    if set(result['logs']) != {'stdout.log', 'stderr.log'} or any(
            file_hash(owner / log) != digest for log, digest in result['logs'].items()):
        raise ValueError(f'The native stage logs differ: {owner}')
    return dict(name=name, activity=live['state'], finished_sha256=file_hash(owner / 'finished.json'))


def git_identity():
    git = lambda *args: subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()
    sha = git('rev-parse', 'HEAD')
    if git('status', '--porcelain'):
        raise ValueError('Native campaign source checkout has uncommitted changes')
    return sha


def run_campaign(args, source, inputs, blocks):
    wait_path = args.output / 'predecessors.json'
    waiting = [wait_for_controller(json_read(path)) for path in args.wait]
    if not wait_path.exists():
        save(wait_path, waiting)
    for name in ('qualification-owned', 'independent-replay-owned'):
        job_closed(args.previous_owned / name)
    previous = args.previous, args.previous_replay
    previous_binding(*previous, batches()[2])
    existing = {('gaussian_d8_m65536', 1024): args.corner_two, ('gaussian_d128_m256', 1024): args.corner_three}
    for (model, retained), path in existing.items():
        calibration_binding(path, args.rscript, model, retained)
    step_four_calibration(*args.step_four, args.rscript)
    campaign = Campaign(args, source)
    for block in blocks:
        previous = campaign.dispatch(block, existing, previous, inputs[str(block['batch'])])
        print(f"Gaussian qualification batch {block['batch']} closed and independently replayed", flush=True)


class Campaign:
    def __init__(self, args, source_commit):
        self.args = args
        self.root = args.output
        self.source_commit = source_commit

    def stage(self, owner, child):
        log = owner.with_suffix('.json')
        command = [sys.executable, '-B', str(WINDOWS_SCRIPTS / 'run_owned_command.py'), '--cwd', str(ROOT),
                   '--host-lock', str(self.args.host_lock), '--output', str(owner), '--',
                   sys.executable, '-B', *map(str, child)]
        if owner.exists() or log.exists():
            receipt = json_read(log)
            if receipt['command'] != command or receipt['source_commit'] != self.source_commit or receipt['exit_code'] != 0:
                raise ValueError(f'Existing stage requires investigation before a new attempt: {owner}')
            closed = job_closed(owner)
            if any(receipt['native'].get(key) != closed[key] for key in ('name', 'finished_sha256')):
                raise ValueError(f'The recorded owner closure differs: {owner}')
            return
        if git_identity() != self.source_commit:
            raise ValueError('Source changed after the campaign intent was written')
        if shutil.disk_usage(self.root).free < 4 * 1024**3:
            raise ValueError('At least 4 GiB free is required before dispatching a new stage')
        started = time.time_ns()
        with owner.with_suffix('.stdout').open('xb') as stdout, owner.with_suffix('.stderr').open('xb') as stderr:
            process = subprocess.run(command, stdout=stdout, stderr=stderr, check=False, cwd=ROOT)
        receipt = dict(command=command, source_commit=self.source_commit, exit_code=process.returncode,
                       started_ns=started, finished_ns=time.time_ns())
        # Keep the outer failure receipt even if the owned process failed before Job creation.
        if process.returncode == 0:
            try:
                receipt['native'] = job_closed(owner)
            except (OSError, ValueError, KeyError) as exc:
                receipt['closure_error'] = str(exc)
        save(log, receipt)
        if 'native' not in receipt:
            raise RuntimeError(f'Owned stage did not pass: {owner}')

    def calibrate(self, key):
        model, retained = key
        root = self.root / 'calibrations' / f'{model}-n{retained}'
        owner = root / 'owned'
        owner.mkdir(parents=True, exist_ok=True)
        record = root / 'intent.json'
        intent = dict(model=model, retained=retained, source_commit=self.source_commit, qualification_calls=0,
                      formal_held_out_calls=0, python=sys.executable, rscript=str(self.args.rscript),
                      r_library=os.environ['R_LIBS_USER'])
        if record.exists():
            if json_read(record) != intent:
                raise ValueError('Calibration intent changed')
        else:
            save(record, intent)
        scope = ['--model', model, '--retained', retained]
        self.stage(owner / 'development-calibration', ['scripts/prospective_plan/gaussian_batches.py', 'calibrate',
            root / 'campaign', '--rscript', self.args.rscript, *scope])
        self.stage(owner / 'independent-replay', ['scripts/prospective_plan/audit_real_calibration.py',
            root / 'campaign', root / 'audit.json', '--replay', *scope])
        calibration_binding(root, self.args.rscript, model, retained)
        return root

    def paths(self, number):
        root = self.root / f'batch-{number:02d}'
        return root / 'results', root / 'replay.json'

    def forecast(self, model):
        owner = self.root / 'forecasts'
        owner.mkdir(exist_ok=True)
        report = owner / f'{model}.json'
        child = ['scripts/prospective_plan/qualification_budget_forecast.py', 'project', '--model', model,
                 '--target', 4096, '--output', report]
        for number in SHORT_REPLICATES:
            child.extend(('--batch', *self.paths(number)))
        self.stage(owner / f'{model}-owner', child)
        return report

    def dispatch(self, block, available, previous, checked):
        number = block['batch']
        frame = batches()[number - 1]
        previous_binding(*previous, batches()[number - 2])
        for key in block['new_calibration']:
            available[key] = self.calibrate(key)
        result, replay = self.paths(number)
        root = result.parent
        root.mkdir(exist_ok=True)
        child = ['scripts/prospective_plan/run_gaussian_qualification.py', '--batch', number,
                 '--inputs', self.args.inputs / f'batch-{number:02d}', '--previous', previous[0],
                 '--previous-replay', previous[1], '--rscript', self.args.rscript, '--output', result]
        for model, retained in block['calibration']:
            if (model, retained) == ('gaussian_d8_m256', 1024):
                child.extend(('--step-four-calibration', *self.args.step_four))
            else:
                child.extend(('--calibration', f'{model}:{retained}={available[model, retained]}'))
            if block['requires_short_forecasts']:
                child.extend(('--intermediate-forecast', f'{model}={self.forecast(model)}'))
        preflight = root / 'contract'
        self.stage(preflight, [*child, '--check', '--owned-command', preflight])
        contract = json_read(preflight / 'stdout.log')
        if (contract['passed'] is not True or contract['sampling_calls'] != 0
                or contract['intent']['formal_held_out'] is not False
                or contract['intent']['inputs_frozen_sha256'] != checked['frozen_sha256']
                or contract['intent']['prespecified_batch'] != frame):
            raise ValueError('Read-only release or supplied case differs from the prespecified batch')
        run_owner = root / 'qualification'
        self.stage(run_owner, [*child, '--owned-command', run_owner])
        self.stage(root / 'independent-replay', ['scripts/prospective_plan/replay_early_gaussian.py', result, replay])
        previous_binding(result, replay, frame)
        return result, replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('inputs', 'output', 'previous', 'previous-replay', 'previous-owned', 'corner-two', 'corner-three',
                 'rscript', 'host-lock'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--step-four', type=Path, required=True, nargs=3)
    parser.add_argument('--wait', type=Path, action='append', default=[])
    parser.add_argument('--through', type=int, choices=ALL_BATCHES, default=13)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    if sys.platform != 'win32' or not os.environ.get('R_LIBS_USER'):
        raise ValueError('Use native Windows and the verified R environment')
    blocks = [block for block in block_plan() if block['batch'] <= args.through]
    source = git_identity()
    inputs = {str(block['batch']): verify(args.inputs / f"batch-{block['batch']:02d}", block['batch']) for block in blocks}
    intent = dict(source_commit=source, source=str(ROOT), arguments={key: str(value) for key, value in vars(args).items()
                   if key != 'resume'}, inputs=inputs, formal_held_out_calls=0)
    intent_path = args.output / 'intent.json'
    if args.output.exists():
        if not args.resume or json_read(intent_path) != intent:
            raise ValueError('Existing campaign requires an identical explicit resume')
    else:
        if args.resume:
            raise ValueError('No original campaign exists')
        args.output.mkdir()
        save(intent_path, intent)
    sys.path.insert(0, str(ROOT / 'scripts/completion'))
    from formal_runtime import host_lease

    # This lease serializes only this controller's state. Each measured child
    # still acquires the established cross-project scientific host lease.
    with host_lease(args.output / 'controller.lock', 'prospective Gaussian campaign controller'):
        run_campaign(args, source, inputs, blocks)


if __name__ == '__main__':
    main()
