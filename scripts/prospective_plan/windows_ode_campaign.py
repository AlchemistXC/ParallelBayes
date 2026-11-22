"""Run the nine fixed-budget synthetic ODE qualification batches serially on Windows."""

import argparse
import os
from pathlib import Path
import sys

from gaussian_corner_two import calibration_binding
from gaussian_evidence import json_read
from ode_proxy_inputs import frame, verify
from ode_worker_native_gate import check_saved_proof
from nuts_long import save
from qualification_batches import batches
from run_gaussian_qualification import previous_binding
from windows_gaussian_campaign import Campaign, ROOT, git_identity, job_closed, wait_for_controller


NUMBERS = tuple(range(17, 26))


def calibration_order():
    grouped = frame()
    if sum(len(g['tasks']) for n in NUMBERS for g in grouped[n]) != 232:
        raise ValueError('Unexpected fixed-budget ODE qualification inventory')
    return {n: sorted({(g['model'], g['retained']) for g in grouped[n]}) for n in NUMBERS}


class OdeCampaign(Campaign):
    def calibrate_proxy(self, model, retained, proof):
        root = self.root / 'calibrations' / f'{model}-n{retained}'
        owned = root / 'owned'
        owned.mkdir(parents=True, exist_ok=True)
        path = root / 'intent.json'
        intent = dict(source_commit=self.source_commit, model=model, retained=retained, python=sys.executable,
                      rscript=str(self.args.rscript), r_library=os.environ['R_LIBS_USER'],
                      qualification_calls=0, formal_held_out_calls=0, worker_proof_sha256=check_saved_proof(proof))
        if path.exists():
            if json_read(path) != intent:
                raise ValueError('ODE calibration intent changed')
        else:
            save(path, intent)
        dev = owned / 'development-calibration'
        flags = ['--model', model, '--retained', retained]
        self.stage(dev, ['scripts/prospective_plan/calibrate_ode_proxy.py', root / 'campaign',
                         '--native-proof', proof, '--owned-command', dev, '--rscript', self.args.rscript, *flags])
        self.stage(owned / 'independent-replay', ['scripts/prospective_plan/audit_real_calibration.py',
                    root / 'campaign', root / 'audit.json', '--replay', *flags])
        calibration_binding(root, self.args.rscript, model, retained)
        return root

    def run_block(self, number, previous, measured, frozen, proof):
        plan = batches()
        current = plan[number - 1]
        previous_binding(*previous, plan[number - 2])
        result, replay = self.paths(number)
        folder = result.parent
        folder.mkdir(exist_ok=True)
        child = ['scripts/prospective_plan/run_ode_qualification.py', '--batch', number, '--inputs', self.args.inputs,
                 '--previous', previous[0], '--previous-replay', previous[1], '--rscript', self.args.rscript,
                 '--native-proof', proof, '--output', result]
        for (model, budget), evidence in measured.items():
            child.extend(('--calibration', f'{model}:{budget}={evidence}'))
        pre = folder / 'contract'
        self.stage(pre, [*child, '--check', '--owned-command', pre])
        check = json_read(pre / 'stdout.log')
        intent = check['intent']
        if (check['passed'] is not True or check['new_sampling_calls'] != 0 or intent['formal_held_out'] is not False
                or intent['prespecified_batch'] != current or intent['input_seal_sha256'] != frozen['frozen_sha256']
                or intent['native_worker_proof_sha256'] != check_saved_proof(proof)):
            raise ValueError('ODE preflight differs from its sealed input or native evidence')
        owned = folder / 'qualification'
        self.stage(owned, [*child, '--owned-command', owned])
        self.stage(folder / 'independent-replay', ['scripts/prospective_plan/replay_early_gaussian.py', result, replay])
        previous_binding(result, replay, current)
        return result, replay


def run(args, commit, frozen):
    waiting = [wait_for_controller(json_read(path)) for path in args.wait]
    observed = args.output / 'predecessors.json'
    if not observed.exists():
        save(observed, waiting)
    prior = args.logistic / 'batch-16'
    for name in ('qualification', 'independent-replay'):
        job_closed(prior / name)
    previous = (prior / 'results', prior / 'replay.json')
    previous_binding(*previous, batches()[15])
    campaign = OdeCampaign(args, commit)
    proof = args.output / 'native-worker-proof.json'
    campaign.stage(args.output / 'native-worker-proof-owner', ['scripts/prospective_plan/ode_worker_native_gate.py',
                   args.smoke, proof, '--rscript', args.rscript])
    check_saved_proof(proof)
    available = {}
    for number, requirements in calibration_order().items():
        for model, budget in requirements:
            if (model, budget) not in available:
                available[model, budget] = campaign.calibrate_proxy(model, budget, proof)
        previous = campaign.run_block(number, previous, {key: available[key] for key in requirements}, frozen, proof)
        print(f'Synthetic ODE batch {number} closed and independently replayed', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('inputs', 'output', 'logistic', 'smoke', 'rscript', 'host-lock'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    parser.add_argument('--wait', action='append', type=Path, required=True)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    if sys.platform != 'win32' or not os.environ.get('R_LIBS_USER'):
        raise ValueError('Use native Windows and the verified R/Python environment')
    commit = git_identity()
    frozen = verify(args.inputs)
    intent = dict(source_commit=commit, source=str(ROOT), python=sys.executable, r_library=os.environ['R_LIBS_USER'],
                  arguments={key: str(value) for key, value in vars(args).items() if key != 'resume'},
                  frozen_inputs=frozen, batches=list(NUMBERS), planned_tasks=232, formal_held_out_calls=0)
    record = args.output / 'intent.json'
    if args.output.exists():
        if not args.resume or json_read(record) != intent:
            raise ValueError('Existing ODE campaign requires an identical explicit resume')
    else:
        if args.resume:
            raise ValueError('No original ODE campaign exists')
        args.output.mkdir()
        save(record, intent)
    sys.path.insert(0, str(ROOT / 'scripts/completion'))
    from formal_runtime import host_lease

    with host_lease(args.output / 'controller.lock', 'prospective ODE qualification controller'):
        run(args, commit, frozen)


if __name__ == '__main__':
    main()
