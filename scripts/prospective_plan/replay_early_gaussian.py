"""Independently check a closed Gaussian rehearsal or qualification block."""
import argparse
import json
import math
from pathlib import Path

import numpy as np

from audit_qualification import audit as audit_ledger, file_hash
from first_use_calibration import bounds
from first_use_policy import WINDOWS, decide
from gaussian_batches import FIRST, verify_rehearsal
from gaussian_evidence import audit, json_read
from prepare_gaussian_corner_two import input_plan
from prepare_gaussian_qualification import input_label, verify as verify_gaussian_inputs
from qualification_batches import batches
from qualification_inventory import COMBINATIONS, tasks


def verify_first_use(policies, row, source, attempt):
    decision = json_read(attempt/'decision-before-tape.json')
    policy = policies/f"{row['device']}-{row['kernel']}"
    calibration = policy/'calibration.json'
    if (decision['fit_sha256']!=file_hash(policy/'fit.json')
            or decision['calibration_sha256']!=file_hash(calibration)
            or decision['input_manifest_sha256']!=file_hash(source/'manifest.json')):
        raise ValueError('First-use decision used a different input or calibration')
    saved = decision['inputs']
    candidates = {int(w):v for w,v in saved['candidates'].items()}
    predictions = {int(w):v for w,v in decision['predictions'].items()}
    calibrated = ({w:0. for w in candidates} if set(predictions)!=set(WINDOWS) else
                  bounds(predictions,json_read(calibration),
                         input_sha256=json_read(source/'manifest.json')['files']['tape.npz']))
    for w, values in candidates.items():
        if not math.isclose(values['simultaneous_lower'],calibrated[w],rel_tol=1e-12,abs_tol=1e-14):
            raise ValueError('Saved lower bound differs from the measured calibration')
    result = decide(**dict(saved,candidates=candidates))
    choice = result['choice']
    if (choice!=decision['selection']['choice'] or result['reason']!=decision['selection']['reason']
            or decision['selected_window']!=(choice if type(choice) is int else None)):
        raise ValueError('First-use choice does not reproduce from the archived evidence')


def replay(root):
    batch = json_read(root/'batch.json')
    scope = batch['scope']
    ledger = root/'qualification_ledger.jsonl'
    if batch['status']!='completed' or file_hash(ledger)!=batch['ledger_sha256']:
        raise ValueError('Early-batch ledger changed')
    if scope=='rehearsal':
        verify_rehearsal(root)
        frame = {f'rehearsal-{r}-{d}-{k}-{arm}':dict(device=d,kernel=k,arm=arm,replicate=r)
                 for r in (1,2) for d,k in COMBINATIONS for arm in ('first_use','sequential','w32')}
    elif scope=='first_block':
        counts = audit_ledger(ledger,root)
        if counts['total_attempts']!=32 or counts['stages']['gaussian_corners']['first_completed']!=32:
            raise ValueError('First-block frame does not have 32 completed tasks')
        frame = {r['task_id']:r for r in FIRST}
    elif scope=='corner_two':
        plan,_ = input_plan()
        counts = audit_ledger(ledger,root)
        if (batch['count']!=plan['count'] or counts['total_attempts']!=plan['count']
                or counts['stages']['gaussian_corners']['first_completed']!=plan['count']):
            raise ValueError('Second corner frame does not have 64 completed tasks')
        selected = set(plan['task_ids'])
        frame = {row['task_id']:row for row in tasks() if row['task_id'] in selected}
    elif scope=='gaussian_qualification':
        intent = json_read(root/'intent.json')
        number = intent['prespecified_batch']['batch']
        frozen = verify_gaussian_inputs(root/'inputs',number)
        if intent['prespecified_batch']!=batches()[number-1]:
            raise ValueError('Prespecified Gaussian tasks differ')
        if frozen['frozen_sha256']!=intent['inputs_frozen_sha256'] or batch['count']!=frozen['planned_tasks']:
            raise ValueError('The Gaussian execution does not bind its verified input seal')
        frame = {row['task_id']:row for row in tasks() if row['task_id'] in intent['prespecified_batch']['task_ids']}
        counts = audit_ledger(ledger,root)
        stage = intent['prespecified_batch']['stage']
        if counts['total_attempts']!=len(frame) or counts['stages'][stage]['first_completed']!=len(frame):
            raise ValueError('Gaussian block is missing prespecified completed tasks')
    else:
        raise ValueError('A closed early Gaussian batch is required')
    records = [json.loads(line) for line in ledger.read_text(encoding='utf-8').splitlines()]
    if len(records)!=len(frame) or {a['task_id'] for a in records}!=set(frame):
        raise ValueError('Early-batch task IDs differ')
    by_pair = {}
    independent = []
    for record in records:
        key = record['task_id']
        row = frame[key]
        if scope=='gaussian_qualification':
            label = input_label(dict(row,retained=row['steps']))
            policies = root/'calibration'/row['model']
            if f"{row['model']}:{row['steps']}" in intent['calibration']:
                policies /= str(row['steps'])
        else:
            prefix = 'replicate' if scope=='corner_two' else scope
            label = f"{prefix}-{row['replicate']}"
            policies = root/'calibration'
        source = root/'inputs'/label
        destination = root/f'attempt-{key}'
        verdict = audit(source,destination/'work',row['kernel'])
        if not verdict['passed']:
            raise ValueError(f'Independent replay failed on {key}')
        if scope in ('corner_two','gaussian_qualification') and row['arm']=='first_use':
            verify_first_use(policies,row,source,destination/'work')
            verdict['policy_reconstructed'] = True
        independent.append(dict(task_id=key,**verdict))
        elapsed = json_read(destination/'intent.json')['started_ns']
        arm = row['arm']
        with np.load(destination/'work/path.npz',allow_pickle=False) as witness:
            accept,path = witness['accept'],witness['path']
        by_pair.setdefault((row.get('model'),row.get('steps'),row['replicate'],row['device'],row['kernel']),{})[arm] = (
            elapsed,accept,path,record)
    contrasts = []
    for (model,retained,replicate,device,kernel),arms in by_pair.items():
        base,base_accept,baseline,rec = arms['sequential']
        selection_time,_,_,_ = arms['first_use']
        if selection_time>=base:
            raise ValueError('Baseline was submitted before the first-use run')
        for arm,(_,accept,path,record) in arms.items():
            if not np.array_equal(accept,base_accept):
                raise ValueError('Paired acceptances differ')
            diff = float(np.max(np.abs(path-baseline)/(1e-8+1e-8*np.abs(baseline))))
            row = dict(replicate=replicate,device=device,kernel=kernel,arm=arm,
                       path_max_normalized_difference=diff,
                       elapsed_seconds=record['elapsed_seconds'],paired_baseline_seconds=rec['elapsed_seconds'])
            if scope=='gaussian_qualification':
                row.update(model=model,retained=retained)
            contrasts.append(row)
    return dict(passed=True,scope=batch['scope'],paths=independent,contrasts=contrasts,new_sampling_calls=0)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('evidence',type=Path)
    p.add_argument('output',type=Path)
    args = p.parse_args()
    report = replay(args.evidence)
    with args.output.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(report,stream,indent=2,allow_nan=False)
        stream.write('\n')


if __name__=='__main__':
    main()
