"""Read-only Mac/Windows reconstruction of the measured Gaussian calibration."""
import argparse
from pathlib import Path, PurePosixPath

from audit_qualification import file_hash
from first_use_calibration import calibrate
from first_use_policy import WINDOWS
from gaussian_evidence import audit, json_read
from qualification_inventory import COMBINATIONS


def verify_attempt(path, inputs, kernel, replay):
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
        independent = audit(inputs,path/'work',kernel)
        if not independent['passed']:
            raise ValueError(f'Relocated independent audit failed: {path}')
    return row


def inspect(root, replay=False):
    cases = {}
    for device,kernel in COMBINATIONS:
        name = f'{device}-{kernel}'
        cell = root/name
        fit = cell/'fit.json'
        fitting = json_read(fit)
        risks = []
        delivered, failed, probe_only = 0,0,0
        fit_inputs = []
        for index in range(1,4):
            inputs = root/'inputs'/f'fit-{index}'
            fit_inputs.append(file_hash(inputs/'tape.npz'))
            for arm in ('sequential','w32'):
                status = verify_attempt(cell/f'fit-{index}-{arm}',inputs,kernel,replay)
                if status['status']!='completed':
                    raise ValueError('Fitting delivery did not pass')
                delivered += 1
        if fit_inputs!=fitting['input_tape_sha256s'] or fitting['n_fit']!=3:
            raise ValueError('Fitting tape frame differs')
        for index in range(1,10):
            inputs = root/'inputs'/f'calibration-{index}'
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
            seq = verify_attempt(seq_path,inputs,kernel,replay)
            delivered += int(seq['status']=='completed'); failed += int(seq['status']=='failed')
            observed = {}
            for window in WINDOWS:
                worker = verify_attempt(cell/f'{prefix}-w{window}',inputs,kernel,replay)
                delivered += int(worker['status']=='completed'); failed += int(worker['status']=='failed')
                observed[window] = (seq['elapsed_seconds']/worker['elapsed_seconds']
                                    if seq['status']==worker['status']=='completed' else None)
            risks.append(dict(input_sha256=file_hash(inputs/'tape.npz'), dimension=8, rows=256,
                              predicted=predictions,observed=observed))
        stored = json_read(cell/'calibration.json')
        result = calibrate(risks,fit_input_sha256s=fit_inputs,model_sha256=file_hash(fit))
        if any(stored[k]!=v for k,v in result.items()):
            raise ValueError('Measured calibration cannot be reconstructed')
        cases[name] = dict(fitting=3,calibration=9,delivered=delivered,failed=failed,probe_only=probe_only,
                           calibration_sha256=file_hash(cell/'calibration.json'),
                           threshold=stored['threshold'],rank=stored['rank_1_based'],
                           exact_calibration_reconstruction=True)
    return dict(cells=cases,passed=True,scope='representative Gaussian cell only',new_sampling_calls=0,
                full_path_replay=replay)


def main():
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--replay',action='store_true')
    args = parser.parse_args()
    report = inspect(args.evidence,args.replay)
    with args.output.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(report,stream,indent=2,allow_nan=False)
        stream.write('\n')


if __name__=='__main__':
    main()
