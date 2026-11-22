"""Acquire a source-bound native split calibration for a synthetic ODE proxy."""

import argparse
from functools import partial
from pathlib import Path

from audit_qualification import file_hash
from gaussian_batches import CalibrationWorkload, DESIGN, ROOT, acquire_workload, execute
from gaussian_corner_two import verify_owned_entry
from gaussian_evidence import json_read
from ode_proxy_inputs import MODELS, write
from ode_proxy_replay import replay
from ode_worker_native_gate import check_saved_proof
from qualification_inventory import COMBINATIONS
from nuts_long import save


WORKER = ROOT / 'scripts/prospective_torch/ode_proxy_first_use.py'
run_attempt = partial(execute, worker=WORKER, reviewer=replay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--rscript', required=True, type=Path)
    parser.add_argument('--owned-command', required=True, type=Path)
    parser.add_argument('--native-proof', required=True, type=Path)
    parser.add_argument('--model', choices=MODELS, required=True)
    parser.add_argument('--retained', choices=(1024, 4096), type=int, required=True)
    parser.add_argument('--only-cell', choices=tuple(f'{device}-{kernel}' for device,kernel in COMBINATIONS))
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    verify_owned_entry(args.owned_command)
    proof = check_saved_proof(args.native_proof)
    files = (
        'scripts/prospective_plan/calibrate_ode_proxy.py', 'scripts/prospective_plan/gaussian_batches.py',
        'scripts/prospective_plan/first_use_calibration.py', 'scripts/prospective_plan/ode_proxy_inputs.py',
        'scripts/prospective_plan/ode_proxy_replay.py', WORKER.relative_to(ROOT).as_posix(),
        'scripts/prospective_torch/ode_window_maps.py', 'scripts/prospective_torch/ode_candidate.py',
        'r-package/inst/python/parallelbayes/torch_backend/executors.py',
        'r-package/inst/python/parallelbayes/torch_backend/sampling.py')
    intent = dict(mode='calibrate', model=args.model, retained=args.retained, only_cell=args.only_cell,
                  decisions_sha256=file_hash(DESIGN), formal_held_out=False, native_worker_proof_sha256=proof,
                  sources={name: file_hash(ROOT / name) for name in files})
    if args.output.exists():
        if not args.resume or json_read(args.output / 'intent.json') != intent:
            raise ValueError('Existing ODE calibration needs an identity-matching explicit resume')
    else:
        if args.resume:
            raise ValueError('No original ODE calibration to resume')
        args.output.mkdir()
        save(args.output / 'intent.json', intent)

    def prepare(destination, scope, index):
        write(destination, scope, args.model, args.retained, index)

    workload = CalibrationWorkload(args.model, args.retained, (8, 21), prepare, run_attempt, input_domain=args.model)
    acquire_workload(args.output, args.rscript, workload, args.only_cell)


if __name__ == '__main__':
    main()
