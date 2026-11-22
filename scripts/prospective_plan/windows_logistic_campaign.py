"""Run the three prespecified Windows logistic proxy batches after batch 13 closes."""

import argparse
import os
from pathlib import Path
import sys

from gaussian_corner_two import calibration_binding
from gaussian_evidence import json_read
from logistic_proxy_inputs import MODEL, RETAINED, frame, verify
from nuts_long import save
from qualification_batches import batches
from run_gaussian_qualification import previous_binding
from windows_gaussian_campaign import Campaign, ROOT, git_identity, job_closed, wait_for_controller


NUMBERS = (14, 15, 16)


def run_block(campaign, number, previous, frozen):
    result, replay = campaign.paths(number)
    folder = result.parent
    folder.mkdir(exist_ok=True)
    plan = batches()
    block = plan[number - 1]
    if block['stage'] != MODEL or number not in NUMBERS or block['count'] != 16:
        raise ValueError('Unexpected logistic execution batch')
    previous_binding(*previous, plan[number - 2])
    args = campaign.args
    child = ['scripts/prospective_plan/run_logistic_qualification.py', '--batch', number, '--inputs', args.inputs,
             '--previous', previous[0], '--previous-replay', previous[1], '--calibration-run', args.calibration,
             '--rscript', args.rscript, '--output', result]
    preflight = folder / 'contract'
    campaign.stage(preflight, [*child, '--check', '--owned-command', preflight])
    contract = json_read(preflight / 'stdout.log')
    intent = contract['intent']
    if (contract['passed'] is not True or contract['new_sampling_calls'] != 0 or intent['formal_held_out'] is not False
            or intent['input_seal_sha256'] != frozen['frozen_sha256'] or intent['prespecified_batch'] != block):
        raise ValueError('Read-only logistic release differs from the sealed original batch')
    owner = folder / 'qualification'
    campaign.stage(owner, [*child, '--owned-command', owner])
    campaign.stage(folder / 'independent-replay', ['scripts/prospective_plan/replay_early_gaussian.py', result, replay])
    previous_binding(result, replay, block)
    return result, replay


def run_campaign(args, commit, frozen):
    owners = [wait_for_controller(json_read(path)) for path in args.wait]
    predecessor_receipt = args.output / 'predecessors.json'
    if not predecessor_receipt.exists():
        save(predecessor_receipt, owners)
    prior = args.gaussian / 'batch-13'
    for name in ('qualification', 'independent-replay'):
        job_closed(prior / name)
    previous = (prior / 'results', prior / 'replay.json')
    previous_binding(*previous, batches()[12])
    calibration_binding(args.calibration, args.rscript, MODEL, RETAINED)
    campaign = Campaign(args, commit)
    for number in NUMBERS:
        previous = run_block(campaign, number, previous, frozen)
        print(f'Logistic proxy batch {number} closed and independently replayed', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('inputs', 'output', 'gaussian', 'calibration', 'rscript', 'host-lock'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    parser.add_argument('--wait', action='append', type=Path, required=True)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    if sys.platform != 'win32' or not os.environ.get('R_LIBS_USER'):
        raise ValueError('Use the native Windows R and Python from calibration')
    commit = git_identity()
    frozen = verify(args.inputs)
    if tuple(frame()) != NUMBERS or frozen['planned_tasks'] != 48:
        raise ValueError('Unexpected logistic input frame')
    intent = dict(source_commit=commit, source=str(ROOT), python=sys.executable, r_library=os.environ['R_LIBS_USER'],
                  arguments={key: str(value) for key, value in vars(args).items() if key != 'resume'},
                  frozen_inputs=frozen, batches=list(NUMBERS), formal_held_out_calls=0)
    record = args.output / 'intent.json'
    if args.output.exists():
        if not args.resume or json_read(record) != intent:
            raise ValueError('Existing logistic campaign requires an identical explicit resume')
    else:
        if args.resume:
            raise ValueError('No original logistic campaign exists')
        args.output.mkdir()
        save(record, intent)
    sys.path.insert(0, str(ROOT / 'scripts/completion'))
    from formal_runtime import host_lease

    # This lock protects only this controller. Every measured child uses the shared scientific host lock.
    with host_lease(args.output / 'controller.lock', 'prospective logistic qualification controller'):
        run_campaign(args, commit, frozen)


if __name__ == '__main__':
    main()
