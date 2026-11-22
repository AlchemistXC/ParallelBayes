"""Independently check a closed Gaussian rehearsal or qualification block."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy.special import expit

from audit_qualification import audit as audit_ledger, file_hash
from first_use_calibration import bounds
from first_use_policy import WINDOWS, decide
from gaussian_batches import FIRST, verify_rehearsal
from gaussian_evidence import audit, json_read
from logistic_proxy_inputs import NAMES as LOGISTIC_NAMES, replay as logistic_replay, verify_input as verify_logistic_input
from ode_proxy_inputs import declaration as ode_declaration, verify_input as verify_ode_input
from ode_proxy_replay import replay as ode_replay, verify_delivery as verify_ode_delivery
from prepare_gaussian_corner_two import input_plan
from prepare_gaussian_qualification import input_label, verify as verify_gaussian_inputs
from project_longest_policy import verify as verify_longest_policy
from qualification_batches import batches
from qualification_inventory import COMBINATIONS, tasks


def verify_logistic_delivery(attempt, path):
    receipt = json_read(attempt/'result.json')['delivery']
    folder = attempt/'r-diagnostics'
    values = folder/'draws.f64'
    scale = np.exp(path[...,1])
    average = expit(path[...,:1]+scale[...,None]*path[...,2:]).mean(axis=-1)
    expected = np.concatenate((path,scale[...,None],average[...,None]),axis=-1)
    stored = np.fromfile(values,dtype='<f8').reshape(expected.shape,order='F')
    names = LOGISTIC_NAMES+['tau','mean_group_probability']
    posterior = folder/'posterior.json'
    reported = json_read(posterior)['results']['joint']
    if (file_hash(values)!=file_hash(folder/'draws.f64.roundtrip')
            or file_hash(values)!=receipt['roundtrip_sha256']
            or file_hash(posterior)!=receipt['diagnostics_sha256']
            or [row['variable'] for row in reported]!=names
            or not np.allclose(stored,expected,atol=1e-12,rtol=1e-10)):
        raise ValueError('Logistic R delivery differs from the preserved path or roundtrip')
    return len(names)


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
    elif scope=='logistic_proxy_qualification':
        intent = json_read(root/'intent.json')
        block = intent['prespecified_batch']
        if block!=batches()[block['batch']-1] or block['stage']!='logistic_proxy' or batch['count']!=16:
            raise ValueError('The logistic call frame differs')
        frame = {row['task_id']:row for row in tasks() if row['task_id'] in block['task_ids']}
        counts = audit_ledger(ledger,root)
        if counts['total_attempts']!=16 or counts['stages']['logistic_proxy']['first_completed']!=16:
            raise ValueError('Logistic block is missing prespecified completed tasks')
        replicate = next(iter(frame.values()))['replicate']
        directory = root/'inputs'/f'replicate-{replicate}'
        global_seal = root/'inputs/FROZEN.json'
        manifest_sha = file_hash(directory/'manifest.json')
        if (file_hash(global_seal)!=intent['input_seal_sha256'] or manifest_sha!=intent['input_manifest_sha256']
                or json_read(global_seal)['manifests'][directory.name]!=manifest_sha):
            raise ValueError('Logistic seal differs from the executed input')
        verify_logistic_input(directory,'qualification',replicate)
    elif scope in ('ode_proxy_qualification','longest_qualification'):
        intent = json_read(root/'intent.json')
        block = intent['prespecified_batch']
        stages = ('ode_1024','ode_4096') if scope=='ode_proxy_qualification' else ('longest',)
        if (block!=batches()[block['batch']-1] or block['stage'] not in stages
                or batch['count']!=block['count']):
            raise ValueError('The synthetic ODE or longest batch frame differs')
        frame = {row['task_id']:row for row in tasks() if row['task_id'] in block['task_ids']}
        counts = audit_ledger(ledger,root)
        if counts['total_attempts']!=len(frame) or counts['stages'][block['stage']]['first_completed']!=len(frame):
            raise ValueError('Block is missing prespecified completed tasks')
        longest_gaussian = scope=='longest_qualification' and intent['model']!='ode_fast'
        global_seal = root/'inputs/FROZEN.json'
        if file_hash(global_seal)!=intent['input_seal_sha256']:
            raise ValueError('Input seal differs from the executed input')
        if longest_gaussian:
            verify_gaussian_inputs(root/'inputs',block['batch'])
        else:
            worker = root/'native-worker-proof.json'
            if file_hash(worker)!=intent['native_worker_proof_sha256'] or json_read(worker)['checked_paths']!=16:
                raise ValueError('ODE native worker acceptance evidence changed')
            hashes = json_read(global_seal)['manifests']
            for model, steps, replicate in sorted({(row['model'],row['steps'],row['replicate']) for row in frame.values()}):
                directory = root/'inputs'/f'{model}-{steps}-r{replicate}'
                manifest_sha = file_hash(directory/'manifest.json')
                if manifest_sha!=intent['input_manifests'][directory.name] or manifest_sha!=hashes[directory.name]:
                    raise ValueError('ODE source manifest differs')
                verify_ode_input(directory,ode_declaration('qualification',model,steps,replicate))
        if scope=='longest_qualification':
            if (verify_longest_policy(root/'calibration',root/'forecasts/original.json',root/'forecasts/updated.json',
                                     intent['model'])!=intent['policy']
                    or {row['model'] for row in frame.values()}!={intent['model']}):
                raise ValueError('Longest forecast or policy binding changed')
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
        elif scope=='ode_proxy_qualification':
            label = f"{row['model']}-{row['steps']}-r{row['replicate']}"
            policies = root/'calibration'/row['model']/str(row['steps'])
        elif scope=='longest_qualification':
            label = (f"{row['model']}-{row['steps']}-r{row['replicate']}" if row['model']=='ode_fast'
                     else input_label(dict(row,retained=row['steps'])))
            policies = root/'calibration'
        else:
            prefix = 'replicate' if scope in ('corner_two','logistic_proxy_qualification') else scope
            label = f"{prefix}-{row['replicate']}"
            policies = root/'calibration'
        source = root/'inputs'/label
        destination = root/f'attempt-{key}'
        is_ode = scope=='ode_proxy_qualification' or (scope=='longest_qualification' and row['model']=='ode_fast')
        reviewer = ode_replay if is_ode else logistic_replay if scope=='logistic_proxy_qualification' else audit
        verdict = reviewer(source,destination/'work',row['kernel'])
        if not verdict['passed']:
            raise ValueError(f'Independent replay failed on {key}')
        measured_scopes = ('corner_two','gaussian_qualification','logistic_proxy_qualification',
                           'ode_proxy_qualification','longest_qualification')
        if scope in measured_scopes and row['arm']=='first_use':
            verify_first_use(policies,row,source,destination/'work')
            verdict['policy_reconstructed'] = True
        elapsed = json_read(destination/'intent.json')['started_ns']
        if scope=='longest_qualification' and elapsed<=intent['policy']['sealed_ns']:
            raise ValueError('Longest workflow started before the projected policy was sealed')
        arm = row['arm']
        with np.load(destination/'work/path.npz',allow_pickle=False) as witness:
            accept,path = witness['accept'],witness['path']
        if scope=='logistic_proxy_qualification':
            discard = json_read(source/'manifest.json')['discard']
            verdict['r_delivery_variables'] = verify_logistic_delivery(destination/'work',path[:,discard:].transpose(1,0,2))
        if is_ode:
            manifest = json_read(source/'manifest.json')
            verdict['r_delivery'] = verify_ode_delivery(destination/'work',path[:,manifest['discard']:].transpose(1,0,2))
        independent.append(dict(task_id=key,**verdict))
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
            if scope in ('gaussian_qualification','ode_proxy_qualification','longest_qualification'):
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
