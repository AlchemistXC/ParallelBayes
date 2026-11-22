"""Dispatch one bounded synthetic ODE proxy batch under its native Windows Job."""

import argparse
import json
from pathlib import Path

from audit_qualification import file_hash
from calibrate_ode_proxy import WORKER, run_attempt
from gaussian_batches import DESIGN, ROOT, dispatch_batch
from gaussian_corner_two import calibration_binding, calibration_files, snapshot_assets, verify_owned_entry
from gaussian_evidence import json_read
from ode_proxy_inputs import FILES, MODELS, declaration, frame, verify, verify_input
from ode_worker_native_gate import check_saved_proof
from qualification_batches import batches
from run_gaussian_qualification import previous_binding


def input_name(model, retained, replicate):
    return f'{model}-{retained}-r{replicate}'


def policy_path(value):
    key, sep, path = value.partition('=')
    model, _, budget = key.partition(':')
    if not sep or not path or model not in MODELS or budget not in ('1024', '4096'):
        raise argparse.ArgumentTypeError('Use a native ODE calibration as MODEL:RETAINED=PATH')
    return (model, int(budget)), Path(path)


def dispatch_plan(number, calib):
    available = frame()
    if number not in available or not 17 <= number <= 25:
        raise ValueError('This entry is restricted to the ODE 1024/4096-step proxy batches')
    groups = available[number]
    required = {(group['model'], group['retained']) for group in groups}
    policies = dict(calib)
    if len(calib) != len(policies) or set(policies) != required:
        raise ValueError('Every ODE cost and budget needs its own measured calibration')
    return groups, policies


def run(args):
    verify_owned_entry(args.owned_command)
    groups, policies = dispatch_plan(args.batch, args.calibration)
    frozen = verify(args.inputs)
    native_worker = check_saved_proof(args.native_proof)
    plan = batches()
    preceding = previous_binding(args.previous, args.previous_replay, plan[args.batch - 2])
    measured = {f'{model}:{retained}': calibration_binding(path, args.rscript, model, retained)
                for (model, retained), path in policies.items()}
    if any(json_read(path/'campaign/intent.json')['native_worker_proof_sha256']!=native_worker
           for path in policies.values()):
        raise ValueError('The ODE calibration used a different native worker acceptance proof')
    manifests = {}
    for group in groups:
        label = input_name(group['model'], group['retained'], group['replicate'])
        manifests[label] = file_hash(args.inputs / label / 'manifest.json')
    intent = dict(scope='ode_proxy_qualification', formal_held_out=False, input_seal_sha256=frozen['frozen_sha256'],
                  input_manifests=manifests, preceding_batch=preceding, calibration=measured,
                  native_worker_proof_sha256=native_worker,
                  prespecified_batch=plan[args.batch - 1], design_sha256=file_hash(DESIGN),
                  sources={name: file_hash(ROOT / name) for name in (
                      'scripts/prospective_plan/run_ode_qualification.py', 'scripts/prospective_plan/gaussian_batches.py',
                      'scripts/prospective_plan/ode_proxy_replay.py', WORKER.relative_to(ROOT).as_posix(),
                      'scripts/prospective_torch/ode_window_maps.py', 'scripts/prospective_torch/ode_candidate.py',
                      'r-package/inst/python/parallelbayes/torch_backend/executors.py',
                      'r-package/inst/python/parallelbayes/torch_backend/sampling.py')})
    if args.check:
        return dict(passed=True, new_sampling_calls=0, intent=intent)
    inputs = args.output / 'inputs'
    calibration = args.output / 'calibration'
    wanted = [(args.inputs / 'FROZEN.json', inputs / 'FROZEN.json'), (args.native_proof, args.output/'native-worker-proof.json')]
    wanted.extend((args.inputs / folder / name, inputs / folder / name) for folder in manifests
                  for name in ('manifest.json', *sorted(FILES)))
    wanted.extend((path / 'campaign' / name, calibration / model / str(retained) / name)
                  for (model, retained), path in policies.items() for name in calibration_files())
    snapshot_assets(args.output, args.resume, intent, wanted)
    if file_hash(inputs / 'FROZEN.json') != frozen['frozen_sha256']:
        raise ValueError('The saved ODE input seal changed')
    for group in groups:
        address = (group['model'], group['retained'], group['replicate'])
        directory = inputs / input_name(*address)
        if file_hash(directory / 'manifest.json') != manifests[directory.name]:
            raise ValueError('The saved ODE input manifest changed')
        verify_input(directory, declaration('qualification', *address))
    rows = [task for group in groups for task in group['tasks']]
    dispatch_batch(args.output, None, args.rscript, intent['scope'], rows,
                   lambda row: inputs / input_name(row['model'], row['steps'], row['replicate']),
                   policy_for=lambda row: calibration / row['model'] / str(row['steps']), attempt_runner=run_attempt)
    return json_read(args.output / 'batch.json')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=int, required=True)
    for name in ('inputs', 'previous', 'previous-replay', 'owned-command', 'native-proof', 'rscript', 'output'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--calibration', type=policy_path, action='append', required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--resume', action='store_true')
    print(json.dumps(run(parser.parse_args())))


if __name__ == '__main__':
    main()
