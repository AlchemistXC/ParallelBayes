"""Acquire split calibration and explicitly gated synthetic Gaussian batches."""
import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
from typing import Callable

from audit_qualification import audit as audit_ledger, file_hash
from first_use_calibration import calibrate
from first_use_policy import DISCARD, WINDOWS
from gaussian_evidence import (GAUSSIAN_CALIBRATION_BUDGETS, GAUSSIAN_CALIBRATION_MODELS,
                               REPRESENTATIVE_GAUSSIAN, audit, json_read)
from gaussian_input_arrays import write as write_gaussian_input
from qualification_inventory import COMBINATIONS, tasks
from step4_gate import verify as verify_step4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts/prospective_torch'))
from nuts_long import save

DESIGN = ROOT/'docs/prospective-first-use-v1/DECISIONS.md'
MODEL = REPRESENTATIVE_GAUSSIAN
RETAINED = 1024
FIRST = [task for task in tasks() if task['stage']=='gaussian_corners'
         and task['model']==MODEL and task['replicate']==1]
WORKER = ROOT/'scripts/prospective_torch/gaussian_first_use.py'
SCOPES = dict(fit=5001, calibration=5002, rehearsal=5003, first_block=5004)


@dataclass(frozen=True)
class CalibrationWorkload:
    model: str
    retained: int
    shape: tuple[int,int]
    prepare_input: Callable
    run_attempt: Callable
    input_domain: str = 'gaussian_development'


def prepare(path, scope, index, model=MODEL, retained=RETAINED):
    dimension, rows = GAUSSIAN_CALIBRATION_MODELS[model]
    if retained not in GAUSSIAN_CALIBRATION_BUDGETS[model]:
        raise ValueError('This Gaussian cost and retained budget are outside the development frame')
    if (model,retained) != (MODEL,RETAINED) and scope not in ('fit','calibration'):
        raise ValueError('Additional costs use independent development inputs')
    if path.exists():
        record = json_read(path/'manifest.json')
        if (record['scope'],record['index'],record['model'],record['retained']) != (
                'gaussian_'+scope,index,model,retained):
            raise ValueError('Different input identity on resume')
        for name, digest in record['files'].items():
            if file_hash(path/name)!=digest:
                raise ValueError('Original input checksum differs')
        return
    address = [20261122, 648071, SCOPES[scope], index]
    if model != MODEL:
        address = [20261122, 648071, SCOPES[scope], dimension, rows, index]
    if retained != RETAINED:
        address = [20261122,648071,SCOPES[scope],dimension,rows,retained,index]
    files = write_gaussian_input(path,dimension,rows,retained,address)
    manifest = dict(scope='gaussian_'+scope,index=index, model=model,
         retained=retained, discard=DISCARD, fixed_steps={'rwm':.01,'mala':.001},
         geometry='identity preconditioner in log-density coordinates',
         decisions_sha256=file_hash(DESIGN),
         files=files)
    if retained != RETAINED:
        manifest['seed_address'] = address
    save(path/'manifest.json',manifest)


def execute(source, output, device, kernel, arm, rscript, *, fitted=None, calibration=None,
            preprobe=False, qualification_task=None, worker=WORKER, reviewer=audit):
    cmd = [sys.executable,'-B',str(worker),str(source),str(output/'work'),'--device',device,
           '--kernel',kernel,'--arm',arm,'--rscript',str(rscript)]
    if fitted:
        cmd.extend(('--fitted',str(fitted)))
    if calibration:
        cmd.extend(('--calibration',str(calibration)))
    if preprobe:
        cmd.append('--preprobe-window')
    if qualification_task:
        cmd.extend(('--qualification-task',qualification_task))
    binding = dict(input_manifest=file_hash(source/'manifest.json'),worker=file_hash(worker),
                   fitted=file_hash(fitted) if fitted else None, calibration=file_hash(calibration) if calibration else None)
    if qualification_task:
        binding['qualification_task'] = qualification_task
    if output.exists():
        status = json_read(output/'terminal.json')
        if status['binding'] != binding:
            raise ValueError('Prior attempt binding differs')
        for name,value in status['files'].items():
            if file_hash(output/name) != value:
                raise ValueError('Prior attempt asset differs')
        return status
    output.mkdir(parents=True)
    save(output/'intent.json',dict(command=cmd,binding=binding,started_ns=time.time_ns()))
    start = time.perf_counter()
    with (output/'stdout.log').open('xb') as out,(output/'stderr.log').open('xb') as err:
        process = subprocess.run(cmd,stdout=out,stderr=err,check=False)
    elapsed = time.perf_counter()-start
    review = None
    reason = f'worker exit {process.returncode}' if process.returncode else ''
    if process.returncode==0 and arm!='probe_only':
        try:
            review = reviewer(source,output/'work',kernel)
            if not review['passed']:
                reason = 'independent replay or solver receipt failed'
        except (OSError,ValueError,KeyError,FloatingPointError) as error:
            reason = f'independent audit error: {error}'
    status = dict(binding=binding, arm=arm, device=device, kernel=kernel,
                  status='failed' if reason else 'completed', reason=reason,
                  exit_code=process.returncode, elapsed_seconds=elapsed, offline_audit=review,
                  files={f.relative_to(output).as_posix():file_hash(f)
                         for f in sorted(output.rglob('*')) if f.is_file()})
    save(output/'terminal.json',status)
    print(f'{output.name}: {status["status"]}, {elapsed:.2f}s',flush=True)
    return status


def fit(root, rscript, device, kernel, n_fit, workload):
    model, retained = workload.model,workload.retained
    cell = root/f'{device}-{kernel}'
    destination = cell/'fit.json'
    sec, common, delivery, overhead = [],[],[],[]
    for index in range(1,n_fit+1):
        source = root/'inputs'/f'fit-{index}'
        workload.prepare_input(source,'fit',index)
        arms = {}
        for arm in ('sequential','w32'):
            path = cell/f'fit-{index}-{arm}'
            result = workload.run_attempt(source,path,device,kernel,arm,rscript)
            if result['status'] != 'completed':
                raise RuntimeError('Fitting call failed; evidence retained')
            row = json_read(path/'work/result.json')
            arms[arm] = (result['elapsed_seconds'],row)
        seq, baseline = arms['sequential']
        par, comparison = arms['w32']
        seq_setup = seq-baseline['timing']['sample']-baseline['save_and_diagnostics_seconds']
        par_setup = par-comparison['timing']['sample']-comparison['save_and_diagnostics_seconds']
        sec.append(baseline['timing']['sample']/(DISCARD+retained))
        common.append(max(0.,seq_setup))
        delivery.append(baseline['save_and_diagnostics_seconds'])
        overhead.append(max(0.,par_setup-seq_setup))
    if not destination.exists():
        fitted = dict(retained=retained,device=device,kernel=kernel,n_fit=n_fit,
              input_tape_sha256s=[file_hash(root/'inputs'/f'fit-{index}'/'tape.npz') for index in range(1,n_fit+1)],
              scope=f'measured fixed delivery at {retained} only; intercept and per-draw slope are not jointly estimated',
              cost=dict(shared_seconds=statistics.median(common),sequential_setup_seconds=0.,
                        sequential_step_seconds=statistics.median(sec),delivery_fixed_seconds=statistics.median(delivery),
                        delivery_per_step_seconds=0.,parallel_setup_seconds=statistics.median(overhead)))
        if (model,retained) != (MODEL,RETAINED):
            fitted['model'] = model
        save(destination,fitted)
    return destination


def acquire_cell(root, rscript, device, kernel, workload):
    model, retained = workload.model,workload.retained
    dimension, rows = workload.shape
    fitted = fit(root,rscript,device,kernel,3,workload)
    cell = fitted.parent
    records = []
    for index in range(1,10):
        source = root/'inputs'/f'calibration-{index}'
        workload.prepare_input(source,'calibration',index)
        prefix = f'calibration-{index}'
        pre = cell/f'{prefix}-00-prediction'
        result = workload.run_attempt(source,pre,device,kernel,'probe_only',rscript,fitted=fitted)
        if result['status']!='completed':
            raise RuntimeError('Calibration probe failed before any reading of the baseline')
        pred = json_read(pre/'work/decision-before-tape.json')['predictions']
        if set(pred)!=set(map(str,WINDOWS)):
            raise RuntimeError('Five predictions are not available; retain the pre-baseline record')
        seq = workload.run_attempt(source,cell/f'{prefix}-sequential',device,kernel,'sequential',rscript)
        observed = {}
        for window in WINDOWS:
            attempt = workload.run_attempt(source,cell/f'{prefix}-w{window}',device,kernel,f'w{window}',
                                           rscript,fitted=fitted,preprobe=True)
            observed[window] = (seq['elapsed_seconds']/attempt['elapsed_seconds']
                                if seq['status']==attempt['status']=='completed' else None)
        records.append(dict(input_sha256=file_hash(source/'tape.npz'), dimension=dimension,rows=rows,
                            predicted={int(w):v for w,v in pred.items()},observed=observed))
    if not (cell/'records.json').exists():
        save(cell/'records.json',records)
    receipt = calibrate(records,fit_input_sha256s=json_read(fitted)['input_tape_sha256s'],
                        model_sha256=file_hash(fitted),input_domain=workload.input_domain)
    receipt.update(device=device,kernel=kernel,retained=retained,model=model,real_windows_calls=True,
                   decision_process='probe-only predictions committed before the paired cold execution')
    if not (cell/'calibration.json').exists():
        save(cell/'calibration.json',receipt)


def acquire(root, rscript, cell_filter=None, model=MODEL, retained=RETAINED):
    workload = CalibrationWorkload(model,retained,GAUSSIAN_CALIBRATION_MODELS[model],
                lambda path,scope,index:prepare(path,scope,index,model,retained),execute)
    acquire_workload(root,rscript,workload,cell_filter)


def acquire_workload(root,rscript,workload,cell_filter=None):
    model,retained = workload.model,workload.retained
    failures = {}
    for device, kernel in COMBINATIONS:
        name = f'{device}-{kernel}'
        if cell_filter and cell_filter != name:
            continue
        try:
            acquire_cell(root, rscript, device, kernel, workload)
        except RuntimeError as error:
            if (model,retained) == (MODEL,RETAINED):
                raise
            failures[name] = str(error)
    if failures:
        report = root/'cell-failures.json'
        if report.exists():
            if json_read(report) != failures:
                raise ValueError('Preserve the previous calibration failure report')
        else:
            save(report, failures)
        raise RuntimeError('Some calibration cells did not qualify; see cell-failures.json')
    if cell_filter is None and not (root/'calibration-summary.json').exists():
        files = {f'{device}-{kernel}':file_hash(root/f'{device}-{kernel}'/'calibration.json')
                 for device,kernel in COMBINATIONS}
        summary = dict(scope='development measured, representative cell only',
                       files=files, release_for_heldout=False)
        if model != MODEL:
            summary.update(scope='development measured, specified cost cell only', model=model)
        if retained != RETAINED:
            summary.update(scope='development measured, specified cost and budget only', model=model,retained=retained)
        save(root/'calibration-summary.json',summary)


def registered_attempts(root, calibration_root, rscript, scope):
    if scope=='first_block':
        rows = FIRST
    else:
        rows = [dict(device=device,kernel=kernel,arm=arm,replicate=index,task_id=f'rehearsal-{index}-{device}-{kernel}-{arm}')
                for index in (1,2) for device,kernel in COMBINATIONS for arm in ('first_use','sequential','w32')]
    expected = 32 if scope=='first_block' else 24
    if len(rows)!=expected:
        raise AssertionError('Batch size differs')

    def source_for(row):
        replicate = row['replicate']
        source = root/'inputs'/f'{scope}-{replicate}'
        prepare(source,scope,replicate)
        return source

    dispatch_batch(root,calibration_root,rscript,scope,rows,source_for)


def dispatch_batch(root, calibration_root, rscript, scope, rows, source_for, policy_for=None, attempt_runner=None):
    invoke = attempt_runner or execute
    ledger = root/'qualification_ledger.jsonl'
    if not ledger.exists():
        ledger.touch(exist_ok=False)
    entries = [json.loads(line) for line in ledger.read_text(encoding='utf-8').splitlines()]
    prior = {row['task_id']:row for row in entries}
    def input_key(row):
        return row.get('model'), row.get('steps'), row['replicate']

    # Preserve input-group order and commit the first-use choice before any paired baseline.
    order = {key:i for i,key in enumerate(dict.fromkeys(map(input_key,rows)))}
    planned = sorted(rows,key=lambda x:(order[input_key(x)],COMBINATIONS.index((x['device'],x['kernel'])),
                                        x['arm']!='first_use',x['arm']))
    if len(prior)!=len(entries) or list(prior)!=[row['task_id'] for row in planned[:len(entries)]]:
        raise ValueError('Prior task order or identity differs from the prespecified batch')
    for row in planned:
        device,kernel,arm,task_id = (row[x] for x in ('device','kernel','arm','task_id'))
        source = source_for(row)
        cell = (policy_for(row) if policy_for is not None else calibration_root)/f'{device}-{kernel}'
        output = root/('attempt-'+task_id)
        status = invoke(source,output,device,kernel,arm,rscript,
                         fitted=cell/'fit.json' if arm=='first_use' else None,
                         calibration=cell/'calibration.json' if arm=='first_use' else None,
                         qualification_task=task_id if scope in ('corner_two','gaussian_qualification',
                                                                 'logistic_proxy_qualification',
                                                                 'ode_proxy_qualification',
                                                                 'longest_qualification') else None)
        files = [output/'terminal.json',*(output/x for x in status['files'])]
        files += [source/'manifest.json',*(source/x for x in json_read(source/'manifest.json')['files'])]
        record = dict(task_id=task_id,attempt=1,status=status['status'],reason=status['reason'],
                      elapsed_seconds=status['elapsed_seconds'],
                      artifacts=[dict(path=f.relative_to(root).as_posix(),sha256=file_hash(f)) for f in files])
        if task_id in prior:
            if record != prior[task_id]:
                raise ValueError('Prior ledger row differs')
        else:
            with ledger.open('a',encoding='utf-8',newline='\n') as stream:
                stream.write(json.dumps(record,allow_nan=False)+'\n')
                stream.flush()
                os.fsync(stream.fileno())
        if status['status']!='completed':
            raise RuntimeError('Batch paused at a retained failure')
    if scope!='rehearsal' and not (root/'accounting.json').exists():
        save(root/'accounting.json',audit_ledger(ledger,root))
    if not (root/'batch.json').exists():
        save(root/'batch.json',dict(scope=scope,status='completed',count=len(planned),ledger_sha256=file_hash(ledger)))


def verify_rehearsal(root):
    receipt = json_read(root/'batch.json')
    ledger = root/'qualification_ledger.jsonl'
    if (receipt.get('scope') != 'rehearsal' or receipt.get('count') != 24 or
            receipt.get('status') != 'completed' or receipt['ledger_sha256'] != file_hash(ledger)):
        raise ValueError('Technical rehearsal has not passed')
    expected = {f'rehearsal-{i}-{device}-{kernel}-{arm}' for i in (1,2)
                for device,kernel in COMBINATIONS for arm in ('first_use','sequential','w32')}
    rows = [json.loads(line) for line in ledger.read_text(encoding='utf-8').splitlines()]
    if len(rows) != 24 or {row['task_id'] for row in rows} != expected:
        raise ValueError('Rehearsal attempt frame differs')
    for row in rows:
        if row['attempt'] != 1 or row['status'] != 'completed' or not row['artifacts']:
            raise ValueError('Rehearsal has a missing or failed attempt')
        for artifact in row['artifacts']:
            path = (root/artifact['path']).resolve()
            if not path.is_relative_to(root.resolve()) or file_hash(path) != artifact['sha256']:
                raise ValueError('Rehearsal evidence changed')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=('calibrate','rehearsal','first_block'))
    p.add_argument('output',type=Path)
    p.add_argument('--rscript',type=Path,required=True)
    p.add_argument('--only-cell',choices=tuple(f'{d}-{k}' for d,k in COMBINATIONS))
    p.add_argument('--model',choices=tuple(GAUSSIAN_CALIBRATION_MODELS),default=MODEL)
    p.add_argument('--retained',type=int,choices=(256,1024,4096),default=RETAINED)
    p.add_argument('--calibration-root',type=Path)
    p.add_argument('--release-evidence',type=Path)
    p.add_argument('--rehearsal',type=Path)
    args = p.parse_args()
    if os.name!='nt':
        raise RuntimeError('Timing/dispatch requires the native Windows owned-command wrapper')
    record = dict(mode=args.mode,decisions_sha256=file_hash(DESIGN),driver_sha256=file_hash(Path(__file__)),
                  worker_sha256=file_hash(WORKER),only_cell=args.only_cell)
    if args.retained not in GAUSSIAN_CALIBRATION_BUDGETS[args.model]:
        raise ValueError('The requested Gaussian cost and budget are outside the development frame')
    if (args.model,args.retained) != (MODEL,RETAINED):
        if args.mode != 'calibrate':
            raise ValueError('The additional model is only enabled for development calibration here')
        record['model'] = args.model
        if args.retained != RETAINED:
            record['retained'] = args.retained
    if args.mode!='calibrate':
        if args.only_cell or not args.calibration_root or not args.release_evidence:
            raise ValueError('Batch release needs audited step-4 evidence and real calibration')
        audited = verify_step4(args.release_evidence)
        if args.mode=='first_block':
            if not args.rehearsal:
                raise ValueError('The first block requires the 24-call rehearsal')
            verify_rehearsal(args.rehearsal)
        summary = args.calibration_root/'calibration-summary.json'
        files = json_read(summary)['files']
        if files!={cell:value['calibration_sha256'] for cell,value in audited['cells'].items()}:
            raise ValueError('Calibration directory is not the audited campaign')
        for cell,digest in files.items():
            if file_hash(args.calibration_root/cell/'calibration.json')!=digest:
                raise ValueError('Calibration receipt changed')
        record.update(gates_sha256=file_hash(args.release_evidence),calibration_summary_sha256=file_hash(summary))
    if args.output.exists():
        if json_read(args.output/'intent.json') != record:
            raise ValueError('Batch identity or source changed, preserving the original')
    else:
        args.output.mkdir()
        save(args.output/'intent.json',record)
    if args.mode=='calibrate':
        acquire(args.output,args.rscript,args.only_cell,args.model,args.retained)
    else:
        registered_attempts(args.output,args.calibration_root,args.rscript,args.mode)


if __name__=='__main__':
    main()
