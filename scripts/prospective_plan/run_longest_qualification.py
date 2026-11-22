"""Dispatch one of the prespecified longest synthetic qualification batches."""

import argparse
from functools import partial
import json
from pathlib import Path

from audit_qualification import file_hash
from gaussian_batches import ROOT, DESIGN, dispatch_batch, execute
from gaussian_corner_two import snapshot_assets, verify_owned_entry
from gaussian_evidence import audit, json_read
from gaussian_input_arrays import ASSET_NAMES
from ode_proxy_inputs import declaration, verify as verify_ode, verify_input
from ode_proxy_replay import replay as ode_replay
from ode_worker_native_gate import check_saved_proof
from prepare_gaussian_qualification import verify as verify_gaussian
from project_longest_policy import RETAINED, verify as verify_policy
from qualification_batches import batches
from qualification_inventory import tasks
from run_gaussian_qualification import previous_binding


WORKER = ROOT / 'scripts/prospective_torch/longest_first_use.py'


def planned(number):
    if not 26 <= number <= 31:
        raise ValueError('Only the six frozen longest qualification batches are allowed')
    batch = batches()[number - 1]
    rows = [row for row in tasks() if row['task_id'] in batch['task_ids']]
    models = {row['model'] for row in rows}
    if (batch['stage'] != 'longest' or len(models) != 1 or len(rows) != batch['count']
            or any(row['steps'] != RETAINED for row in rows)):
        raise ValueError('Longest qualification frame changed')
    return batch, rows, next(iter(models))


def input_label(row):
    model, steps, replicate = (row[key] for key in ('model','steps','replicate'))
    return f'{model}-{steps}-r{replicate}' if model=='ode_fast' else f'{model}-n{steps}-r{replicate}'


def run(args):
    verify_owned_entry(args.owned_command)
    batch, rows, model = planned(args.batch)
    ode = model == 'ode_fast'
    reviewer = ode_replay if ode else audit
    if ode != bool(args.ode_native_proof):
        raise ValueError('Only the ODE longest task requires the native ODE worker proof')
    gate = check_saved_proof(args.ode_native_proof) if ode else None
    sealed = verify_ode(args.inputs) if ode else verify_gaussian(args.inputs,args.batch)
    preceding = previous_binding(args.previous,args.previous_replay,batches()[args.batch-2])
    policy = verify_policy(args.policy,args.original,args.updated,model)
    snapshot = args.output
    inputs, calibration = snapshot/'inputs', snapshot/'calibration'
    labels = sorted({input_label(row) for row in rows})
    hashes = {label: file_hash(args.inputs/label/'manifest.json') for label in labels}
    intent = dict(scope='longest_qualification', prespecified_batch=batch, model=model, formal_held_out=False,
                  input_seal_sha256=sealed['frozen_sha256'], input_manifests=hashes, policy=policy,
                  native_worker_proof_sha256=gate, preceding_batch=preceding, design_sha256=file_hash(DESIGN),
                  sources={name:file_hash(ROOT/name) for name in (
                      'scripts/prospective_plan/run_longest_qualification.py',
                      'scripts/prospective_plan/project_longest_policy.py', WORKER.relative_to(ROOT).as_posix())})
    if args.check:
        return dict(passed=True,new_sampling_calls=0,intent=intent)
    forecast = snapshot/'forecasts'
    wanted = [(args.inputs/'FROZEN.json',inputs/'FROZEN.json'), (args.policy/'FROZEN.json',calibration/'FROZEN.json'),
              (args.original,forecast/'original.json'),(args.updated,forecast/'updated.json')]
    if ode:
        wanted.append((args.ode_native_proof,snapshot/'native-worker-proof.json'))
    else:
        wanted.append((args.inputs/'intent.json', inputs/'intent.json'))
    wanted.extend((args.inputs/label/name,inputs/label/name) for label in labels for name in ('manifest.json',*ASSET_NAMES))
    seal = json_read(args.policy/'FROZEN.json')
    wanted.extend((args.policy/cell/name,calibration/cell/name) for cell,names in seal['cells'].items() for name in names)
    snapshot_assets(snapshot,args.resume,intent,wanted)
    if verify_policy(calibration,forecast/'original.json',forecast/'updated.json',model) != policy:
        raise ValueError('Copied longest policy seal differs')
    if ode:
        for row in {row['replicate']:row for row in rows}.values():
            verify_input(inputs/input_label(row),declaration('qualification',model,RETAINED,row['replicate']))
    elif verify_gaussian(inputs,args.batch)['frozen_sha256'] != sealed['frozen_sha256']:
        raise ValueError('Copied longest Gaussian seal differs')
    dispatch_batch(snapshot,calibration,args.rscript,intent['scope'],rows,lambda row:inputs/input_label(row),
                   attempt_runner=partial(execute,worker=WORKER,reviewer=reviewer))
    return json_read(snapshot/'batch.json')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch',type=int,required=True)
    for name in ('inputs','output','previous','previous-replay','policy','original','updated','rscript','owned-command'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--ode-native-proof', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--resume',action='store_true')
    print(json.dumps(run(parser.parse_args())))


if __name__ == '__main__':
    main()
