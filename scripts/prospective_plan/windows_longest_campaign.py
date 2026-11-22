"""Close the six longest qualification blocks after the two measured forecast revisions."""

import argparse
import os
from pathlib import Path
import sys

from gaussian_evidence import json_read
from ode_proxy_inputs import verify as verify_ode
from ode_worker_native_gate import check_saved_proof
from prepare_gaussian_qualification import verify as verify_gaussian
from project_longest_policy import MODELS, verify as verify_policy
from qualification_batches import batches
from run_gaussian_qualification import previous_binding
from run_longest_qualification import planned
from windows_gaussian_campaign import Campaign, ROOT, git_identity, job_closed, wait_for_controller
from nuts_long import save


LOW, HIGH, ODE = MODELS
NUMBERS = tuple(range(26, 32))
GAUSSIAN_NUMBERS = (26, 27, 29, 30)
HIGH_1024 = (4, 7)
ODE_1024 = (18, 20, 22)
ODE_4096 = (23, 24, 25)


def closed_batches(root, numbers):
    for number in numbers:
        batch = root/f'batch-{number:02d}'
        job_closed(batch/'qualification')
        job_closed(batch/'independent-replay')
        pair = batch/'results', batch/'replay.json'
        previous_binding(*pair,batches()[number - 1])
        yield pair


class LongestCampaign(Campaign):
    def project_forecast(self, folder, model, pairs, label, previous=None):
        file = folder/f'{label}.json'
        child = ['scripts/prospective_plan/qualification_budget_forecast.py', 'project', '--model', model,
                 '--target', '16384', '--output', file]
        if previous is not None:
            child.extend(('--updated-from', previous))
        for event in pairs:
            child.extend(('--batch', *event))
        self.stage(folder/f'{label}-owner',child)
        return file

    def high_anchors(self, folder):
        anchors = list(closed_batches(self.args.gaussian_main,HIGH_1024))
        original = self.project_forecast(folder,HIGH,anchors,'original')
        inputs = folder/'auxiliary-inputs'
        self.stage(folder/'auxiliary-prepare-owner', ['scripts/prospective_plan/prepare_gaussian_budget_anchor.py',
                   'prepare','--model',HIGH,'--original-forecast',original,'--output',inputs])
        cal = self.calibrate((HIGH,4096))
        result = folder/'auxiliary-results'
        child = ['scripts/prospective_plan/run_gaussian_budget_anchor.py','run','--model',HIGH,
                 '--inputs',inputs,'--original-forecast',original,'--calibration-run',cal,
                 '--rscript',self.args.rscript,'--output',result]
        check = folder/'auxiliary-contract-owner'
        self.stage(check,[*child,'--check','--owned-command',check])
        receipt = json_read(check/'stdout.log')
        if (receipt['passed'] is not True or receipt['new_sampling_calls'] != 0
                or receipt['intent']['qualification_grid_calls'] != 0 or receipt['intent']['formal_held_out_calls'] != 0):
            raise ValueError('High-cost forecast anchor did not match its read-only contract')
        owner = folder/'auxiliary-execution-owner'
        self.stage(owner,[*child,'--owned-command',owner])
        replay = folder/'auxiliary-replay.json'
        self.stage(folder/'auxiliary-audit-owner',['scripts/prospective_plan/run_gaussian_budget_anchor.py',
                                                    'replay',result,replay])
        updated = self.project_forecast(folder,HIGH,[*anchors,(result,replay)],'updated',original)
        return original,updated,cal

    def ode_anchors(self, folder):
        short = list(closed_batches(self.args.ode_main,ODE_1024))
        original = self.project_forecast(folder,ODE,short,'original')
        long = list(closed_batches(self.args.ode_main,ODE_4096))
        updated = self.project_forecast(folder,ODE,[*short,*long],'updated',original)
        return original,updated,self.args.ode_main/'calibrations/ode_fast-n4096'

    def make_policy(self, model):
        folder = self.root/'forecasts'/model
        folder.mkdir(parents=True,exist_ok=True)
        if model==LOW:
            original,updated,calibration = self.args.low_original,self.args.low_updated,self.args.low_calibration
        elif model==HIGH:
            original,updated,calibration = self.high_anchors(folder)
        else:
            original,updated,calibration = self.ode_anchors(folder)
        output = folder/'policy'
        self.stage(folder/'policy-owner',['scripts/prospective_plan/project_longest_policy.py','prepare','--model',model,
                   '--original',original,'--updated',updated,'--calibration',calibration,'--rscript',self.args.rscript,
                   '--output',output])
        verify_policy(output,original,updated,model)
        return output,original,updated

    def run_block(self, number, previous, source, sealed, policy, proof):
        frame, _, model = planned(number)
        previous_binding(*previous,batches()[number-2])
        result,replay = self.paths(number)
        folder = result.parent
        folder.mkdir(exist_ok=True)
        projected,original,updated = policy
        child = ['scripts/prospective_plan/run_longest_qualification.py','--batch',number,'--inputs',source,
                 '--output',result,'--previous',previous[0],'--previous-replay',previous[1],'--policy',projected,
                 '--original',original,'--updated',updated,'--rscript',self.args.rscript]
        if model==ODE:
            child.extend(('--ode-native-proof',proof))
        pre = folder/'contract'
        self.stage(pre,[*child,'--check','--owned-command',pre])
        checked = json_read(pre/'stdout.log')
        identity = checked['intent']
        if (checked['passed'] is not True or checked['new_sampling_calls'] != 0
                or identity['formal_held_out'] is not False or identity['prespecified_batch'] != frame
                or identity['input_seal_sha256'] != sealed['frozen_sha256']
                or identity['policy'] != verify_policy(projected,original,updated,model)):
            raise ValueError('Longest entry did not match the frozen input and both forecasts')
        owner = folder/'qualification'
        self.stage(owner,[*child,'--owned-command',owner])
        self.stage(folder/'independent-replay',['scripts/prospective_plan/replay_early_gaussian.py',result,replay])
        previous_binding(result,replay,frame)
        return result,replay

    def compare(self, model, policy):
        _,original,updated = policy
        folder = self.root/'forecasts'/model
        child = ['scripts/prospective_plan/qualification_budget_forecast.py','compare','--model',model,
                 '--original',original,'--updated',updated,'--output',folder/'measured-comparison.json']
        for n in NUMBERS:
            if planned(n)[2]==model:
                child.extend(('--batch', *self.paths(n)))
        self.stage(folder/'measured-comparison-owner',child)


def run(args, commit, input_bundles):
    waiting = [wait_for_controller(json_read(p)) for p in args.wait]
    file = args.output/'predecessors.json'
    if not file.exists():
        save(file,waiting)
    previous, = closed_batches(args.ode_main,(25,))
    proof = args.ode_main/'native-worker-proof.json'
    check_saved_proof(proof)
    engine = LongestCampaign(args,commit)
    policies = {model: engine.make_policy(model) for model in MODELS}
    for n in NUMBERS:
        source, binding = input_bundles[n]
        previous = engine.run_block(n,previous,source,binding,policies[planned(n)[2]],proof)
        print(f'Longest qualification batch {n} closed and independently replayed',flush=True)
    for model,policy in policies.items():
        engine.compare(model,policy)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('gaussian-inputs','ode-inputs','output','gaussian-main','ode-main','low-original','low-updated',
                 'low-calibration','rscript','host-lock'):
        parser.add_argument(f'--{name}',type=Path,required=True)
    parser.add_argument('--wait',action='append',type=Path,required=True)
    parser.add_argument('--resume',action='store_true')
    args = parser.parse_args()
    if sys.platform!='win32' or not os.environ.get('R_LIBS_USER'):
        raise ValueError('Only the native Windows Python and verified R environment are supported')
    commit = git_identity()
    ode = verify_ode(args.ode_inputs)
    data = {}
    for n in NUMBERS:
        if n in GAUSSIAN_NUMBERS:
            source = args.gaussian_inputs/f'batch-{n:02d}'
            data[n] = source,verify_gaussian(source,n)
        else:
            data[n] = args.ode_inputs,ode
    intent = dict(source_commit=commit,source=str(ROOT),python=sys.executable,r_library=os.environ['R_LIBS_USER'],
                  arguments={k:str(v) for k,v in vars(args).items() if k!='resume'},batches=list(NUMBERS),
                  input_bindings={str(n):binding for n,(_,binding) in data.items()},planned_tasks=72,
                  formal_held_out_calls=0)
    record = args.output/'intent.json'
    if args.output.exists():
        if not args.resume or json_read(record)!=intent:
            raise ValueError('Existing longest campaign requires an identical explicit resume')
    else:
        if args.resume:
            raise ValueError('No original longest campaign exists')
        args.output.mkdir()
        save(record,intent)
    sys.path.insert(0,str(ROOT/'scripts/completion'))
    from formal_runtime import host_lease

    with host_lease(args.output/'controller.lock','prospective longest qualification controller'):
        run(args,commit,data)


if __name__=='__main__':
    main()
