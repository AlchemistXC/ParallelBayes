"""Read actual archived ODE arrays and reconstruct branch/path results without torch."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

from audit_qualification import file_hash
from gaussian_evidence import json_read

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts/prospective_torch'))
from ode_reference import density_and_gradient
from ode_retry_cpu import proposal_result


def replay(folder):
    receipt = json_read(folder/'receipt.json')
    if file_hash(folder/'actual-inputs.npz')!=receipt['input_sha256']:
        raise ValueError('ODE fixed input changed')
    with np.load(folder/'actual-inputs.npz',allow_pickle=False) as data:
        q0,obs,cutoff = data['center'],data['observations'],float(data['cutoff'])
        noise,logu = data['noise'][0],data['log_uniform'][0]
    def oracle(q):
        value,grad = density_and_gradient(q,obs,q0,.30)
        return value,grad,None,[]
    results = []
    for name,accepted in receipt['paths'].items():
        path = folder/name/'path.npz'
        status = json_read(path.parent/'receipt.json')
        if not accepted:
            results.append(dict(name=name,status='original attempt ineligible',reason=status.get('reason')))
            continue
        if file_hash(path)!=status['path_sha256']:
            raise ValueError('Native ODE trajectory changed')
        with np.load(path,allow_pickle=False) as arrays:
            native,events = arrays['path'][0],arrays['accept'][0]
        kernel = name.split('-')[0]
        scale = .01 if kernel=='rwm' else 1e-5
        q = q0
        states,flags = [],[]
        for z,u in zip(noise,logu,strict=True):
            result = proposal_result(q,z,u,scale,kernel,oracle,zero_density=lambda q:q[0]>cutoff)
            if result['status']!='completed':
                raise ValueError('Independent ODE reference did not deliver the saved model')
            q = result['state']
            states.append(q); flags.append(result['accept'])
        delta = float(np.max(np.abs(native-np.stack(states))))
        mismatch = int(np.count_nonzero(events!=flags))
        previous = np.concatenate((q0[None],native[:-1]))
        reject_mismatch = int(np.count_nonzero(np.any(previous[~events]!=native[~events],axis=-1)))
        results.append(dict(name=name,passed=bool(delta<=1e-8 and not mismatch and not reject_mismatch),
                            path_error=delta,mismatches=mismatch,rejected_state_changes=reject_mismatch))
    failed = json_read(folder/'forced-exhaustion/receipt.json')
    quarantined = (failed['status']=='quarantined' and not (folder/'forced-exhaustion/path.npz').exists())
    return dict(device=receipt['device'],model=receipt['target'],paths=results,
                forced_exhaustion_quarantined=quarantined,
                passed=quarantined and all(row.get('passed') for row in results))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('evidence',type=Path)
    p.add_argument('output',type=Path)
    args = p.parse_args()
    folders = [args.evidence/f'window-{device}-{model}' for device in ('cpu','cuda') for model in ('normal','fast')]
    rows, missing = [],[]
    for folder in folders:
        if (folder/'receipt.json').is_file():
            rows.append(replay(folder))
        else:
            missing.append(folder.name)
    report = dict(passed=not missing and all(row['passed'] for row in rows),missing=missing,rows=rows,
                  new_sampler_calls=0)
    with args.output.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(report,stream,indent=2)
        stream.write('\n')
    if not report['passed']:
        raise SystemExit('ODE independent replay did not pass or original attempts are missing')


if __name__=='__main__':
    main()
