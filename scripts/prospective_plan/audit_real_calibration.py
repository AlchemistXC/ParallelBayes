"""Read-only Mac/Windows reconstruction of the measured Gaussian calibration."""
import argparse
from pathlib import Path, PurePosixPath

from audit_qualification import file_hash
from first_use_calibration import calibrate
from first_use_policy import WINDOWS
from gaussian_evidence import (GAUSSIAN_CALIBRATION_BUDGETS, GAUSSIAN_CALIBRATION_MODELS,
                               REPRESENTATIVE_GAUSSIAN, audit, json_read)
from logistic_proxy_inputs import (DIMENSION as LOGISTIC_DIMENSION, GROUPS as LOGISTIC_GROUPS,
                                   MODEL as LOGISTIC_PROXY_MODEL, replay as logistic_replay,
                                   verify_input as verify_logistic_input)
from ode_proxy_inputs import MODELS as ODE_PROXY_MODELS, declaration as ode_declaration, verify_input as verify_ode_input
from ode_proxy_replay import replay as ode_replay
from qualification_inventory import COMBINATIONS


def verify_attempt(path, inputs, kernel, replay, *, reviewer=audit):
    row = json_read(path/'terminal.json')
    if row['binding']['input_manifest']!=file_hash(inputs/'manifest.json') or not row['files']:
        raise ValueError(f'Attempt identity differs: {path}')
    for member, expected in row['files'].items():
        relative = PurePosixPath(member)
        if relative.is_absolute() or '..' in relative.parts or '\\' in member:
            raise ValueError(f'Unsafe artifact path: {member}')
        asset = (path / relative).resolve(strict=True)
        if not asset.is_relative_to(path.resolve()) or file_hash(asset)!=expected:
            raise ValueError(f'Changed calibration artifact: {asset}')
    if row['status']=='completed' and replay:
        independent = reviewer(inputs,path/'work',kernel)
        if not independent['passed']:
            raise ValueError(f'Relocated independent audit failed: {path}')
    return row


def verify_development_input(inputs, model, scope, index, retained=1024):
    manifest = json_read(inputs/'manifest.json')
    if (manifest['model'],manifest['scope'],manifest['index'],manifest['retained']) != (
            model,'gaussian_'+scope,index,retained):
        raise ValueError(f'Calibration input cost identity differs: {inputs}')
    for name in ('target.npz','probe.npz','tape.npz'):
        if file_hash(inputs/name) != manifest['files'][name]:
            raise ValueError(f'Calibration input checksum differs: {inputs/name}')
    return manifest['files']['tape.npz']


def inspect(root, replay=False, *, model=REPRESENTATIVE_GAUSSIAN, retained=1024):
    logistic = model == LOGISTIC_PROXY_MODEL
    ode = model in ODE_PROXY_MODELS
    if logistic:
        dimension, rows = LOGISTIC_DIMENSION, LOGISTIC_GROUPS
        reviewer, allowed = logistic_replay, (1024,)
    elif ode:
        dimension, rows = 8, 21
        reviewer, allowed = ode_replay, (1024, 4096)
    else:
        dimension, rows = GAUSSIAN_CALIBRATION_MODELS[model]
        reviewer, allowed = audit, GAUSSIAN_CALIBRATION_BUDGETS[model]
    input_domain = model if logistic or ode else 'gaussian_development'

    def input_tape(inputs, scope, index):
        if logistic:
            return verify_logistic_input(inputs,scope,index)['tape.npz']
        if ode:
            return verify_ode_input(inputs, ode_declaration(scope, model, retained, index))['tape.npz']
        return verify_development_input(inputs,model,scope,index,retained)

    intent = json_read(root/'intent.json')
    if (intent.get('model',REPRESENTATIVE_GAUSSIAN),intent.get('retained',1024)) != (model,retained):
        raise ValueError('Calibration campaign has a different model or budget')
    if retained not in allowed:
        raise ValueError('The specified calibration cost and budget are outside the frame')
    cases = {}
    for device,kernel in COMBINATIONS:
        name = f'{device}-{kernel}'
        cell = root/name
        fit = cell/'fit.json'
        fitting = json_read(fit)
        if (fitting.get('model',REPRESENTATIVE_GAUSSIAN),fitting['device'],fitting['kernel'],
                fitting['retained']) != (model,device,kernel,retained):
            raise ValueError('Fitted costs have a different workflow identity')
        risks = []
        delivered, failed, probe_only = 0,0,0
        fit_inputs = []
        for index in range(1,4):
            inputs = root/'inputs'/f'fit-{index}'
            fit_inputs.append(input_tape(inputs,'fit',index))
            for arm in ('sequential','w32'):
                status = verify_attempt(cell/f'fit-{index}-{arm}',inputs,kernel,replay,reviewer=reviewer)
                if status['status']!='completed':
                    raise ValueError('Fitting delivery did not pass')
                delivered += 1
        if fit_inputs!=fitting['input_tape_sha256s'] or fitting['n_fit']!=3:
            raise ValueError('Fitting tape frame differs')
        for index in range(1,10):
            inputs = root/'inputs'/f'calibration-{index}'
            tape_hash = input_tape(inputs,'calibration',index)
            prefix = f'calibration-{index}'
            pre = cell/f'{prefix}-00-prediction'
            prediction_job = verify_attempt(pre,inputs,kernel,False)
            if prediction_job['status']!='completed' or (pre/'work/path.npz').exists():
                raise ValueError('The prediction phase must only contain probes')
            probe_only += 1
            parsed = json_read(pre/'work/decision-before-tape.json')
            predictions = {int(w):v for w,v in parsed['predictions'].items()}
            if parsed['fit_sha256']!=file_hash(fit) or set(predictions)!=set(WINDOWS):
                raise ValueError('Prediction fit or window frame differs')
            seq_path = cell/f'{prefix}-sequential'
            pre_record = json_read(pre/'intent.json')
            seq_record = json_read(seq_path/'intent.json')
            if seq_record['started_ns']<=pre_record['started_ns']:
                raise ValueError('Baseline began before the prediction job was submitted')
            seq = verify_attempt(seq_path,inputs,kernel,replay,reviewer=reviewer)
            delivered += int(seq['status']=='completed'); failed += int(seq['status']=='failed')
            observed = {}
            for window in WINDOWS:
                worker = verify_attempt(cell/f'{prefix}-w{window}',inputs,kernel,replay,reviewer=reviewer)
                delivered += int(worker['status']=='completed'); failed += int(worker['status']=='failed')
                observed[window] = (seq['elapsed_seconds']/worker['elapsed_seconds']
                                    if seq['status']==worker['status']=='completed' else None)
            risks.append(dict(input_sha256=tape_hash, dimension=dimension, rows=rows,
                              predicted=predictions,observed=observed))
        stored = json_read(cell/'calibration.json')
        if (stored['model'],stored['device'],stored['kernel'],stored['retained']) != (
                model,device,kernel,retained) or stored['real_windows_calls'] is not True:
            raise ValueError('Calibration receipt was recorded for a different workflow')
        result = calibrate(risks,fit_input_sha256s=fit_inputs,model_sha256=file_hash(fit),input_domain=input_domain)
        if any(stored[k]!=v for k,v in result.items()):
            raise ValueError('Measured calibration cannot be reconstructed')
        cases[name] = dict(fitting=3,calibration=9,delivered=delivered,failed=failed,probe_only=probe_only,
                           calibration_sha256=file_hash(cell/'calibration.json'),
                           threshold=stored['threshold'],rank=stored['rank_1_based'],
                           exact_calibration_reconstruction=True)
    report = dict(cells=cases,passed=True,scope='representative Gaussian cell only',new_sampling_calls=0,
                  full_path_replay=replay)
    if model != REPRESENTATIVE_GAUSSIAN:
        report.update(scope='the specified Gaussian cost cell only',model=model,dimension=dimension,rows=rows)
    if retained != 1024:
        report.update(scope='the specified Gaussian cost and budget only', model=model, dimension=dimension,
                      rows=rows, retained=retained)
    if logistic:
        report.update(scope='the synthetic logistic proxy only',retained=retained,input_domain=input_domain)
    if ode:
        report.update(scope='the specified synthetic ODE workload and budget only', retained=retained,
                      input_domain=input_domain)
    return report


def main():
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--replay',action='store_true')
    parser.add_argument('--model',choices=(*GAUSSIAN_CALIBRATION_MODELS,LOGISTIC_PROXY_MODEL,*ODE_PROXY_MODELS),
                        default=REPRESENTATIVE_GAUSSIAN)
    parser.add_argument('--retained',type=int,choices=(256,1024,4096),default=1024)
    args = parser.parse_args()
    report = inspect(args.evidence,args.replay,model=args.model,retained=args.retained)
    with args.output.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(report,stream,indent=2,allow_nan=False)
        stream.write('\n')


if __name__=='__main__':
    main()
