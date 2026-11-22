"""Gather actual local step-4 evidence and write a rehearsal release only on pass."""
import argparse
import json
from pathlib import Path

from audit_qualification import file_hash
from gaussian_evidence import json_read
from step4_gate import ODE_WORKLOADS, verify_payload


def file_roles(root):
    return dict(calibration='step4-ode-01/calibration-audit.json',
                ode_static='step4-ode-01/cpu-static/receipt.json',
                ode_compiler_scope='step4-ode-01/compile-ode-substep/receipt.json',
                **{f'compiled_gaussian_{ex}':f'step4-ode-01/compile-gaussian-{ex}/receipt.json'
                   for ex in ('sequential','quasi_deer')},
                **{f'ode_window_{d}_{target}':f'step4-ode-01/window-{d}-{target}/receipt.json'
                   for d in ('cpu','cuda') for target in ODE_WORKLOADS},
                **{f'nuts_logistic_{i}':f'step4-nuts-01/replicate-{i}/receipt.json' for i in (1,2,3)},
                **{f'nuts_ode_{i}':f'step4-ode-01/nuts-ode-{i}/receipt.json' for i in (1,2)},
                nuts_ode_3=('step4-ode-01/nuts-ode-3-attempt-02/receipt.json'
                            if (root/'step4-ode-01/nuts-ode-3-attempt-02/receipt.json').is_file()
                            else 'step4-ode-01/nuts-ode-3/receipt.json'))


def emit(path,record):
    with path.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(record,stream,indent=2,allow_nan=False)
        stream.write('\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('evidence_root',type=Path)
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--release',type=Path,required=True)
    args = p.parse_args()
    if args.evidence_root.resolve()!=args.release.resolve().parent:
        raise ValueError('Release path needs to be adjacent to the evidence root')
    assets,missing,negative = [],[],[]
    for key,relative in file_roles(args.evidence_root).items():
        path = args.evidence_root/relative
        if not path.is_file():
            missing.append(key)
            continue
        raw = json_read(path)
        if raw.get('passed') is False or raw.get('status') in ('failed','quarantined'):
            negative.append(key)
        assets.append(dict(role=key,path=relative,sha256=file_hash(path)))
    intent = dict(scope='prospective_step4_actual',passed=True,artifacts=assets)
    error = None
    try:
        verify_payload(intent,args.evidence_root)
    except (OSError,KeyError,ValueError) as exc:
        error = str(exc)
    emit(args.report,dict(scope='step-4 closure for synthetic Gaussian batches only',
         passed=error is None,missing_roles=missing,negative_receipts=negative,error=error,assets=assets,
         formal_held_out_launch_authorized=False))
    if error is not None:
        raise SystemExit(f'Rehearsal remains gated: {error}')
    emit(args.release,intent)


if __name__=='__main__':
    main()
