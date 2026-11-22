"""Acquire real split calibration for the synthetic logistic proxy only."""

import argparse
from functools import partial
from pathlib import Path

from audit_qualification import file_hash
from gaussian_batches import CalibrationWorkload, DESIGN, ROOT, acquire_workload, execute
from gaussian_corner_two import verify_owned_entry
from gaussian_evidence import json_read
from logistic_proxy_inputs import DIMENSION, GROUPS, MODEL, RETAINED, replay, write
from nuts_long import save
from qualification_inventory import COMBINATIONS


WORKER = ROOT/"scripts/prospective_torch/logistic_first_use.py"
run_attempt = partial(execute,worker=WORKER,reviewer=replay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--rscript",required=True,type=Path)
    parser.add_argument("--owned-command",required=True,type=Path)
    parser.add_argument("--only-cell",choices=tuple(f"{device}-{kernel}" for device,kernel in COMBINATIONS))
    parser.add_argument("--resume",action="store_true")
    args = parser.parse_args()
    verify_owned_entry(args.owned_command)
    intent = dict(mode="calibrate",model=MODEL,retained=RETAINED,only_cell=args.only_cell,
                  decisions_sha256=file_hash(DESIGN),formal_held_out=False,
                  sources={name:file_hash(ROOT/name) for name in (
                      "scripts/prospective_plan/calibrate_logistic_proxy.py",
                      "scripts/prospective_plan/gaussian_batches.py",
                      "scripts/prospective_plan/first_use_calibration.py",WORKER.relative_to(ROOT).as_posix())})
    if args.output.exists():
        if not args.resume or json_read(args.output/"intent.json")!=intent:
            raise ValueError("Existing logistic calibration needs an identity-matching explicit resume")
    else:
        if args.resume:
            raise ValueError("No original logistic calibration to resume")
        args.output.mkdir()
        save(args.output/"intent.json",intent)
    workload = CalibrationWorkload(MODEL,RETAINED,(DIMENSION,GROUPS),write,run_attempt,input_domain=MODEL)
    acquire_workload(args.output,args.rscript,workload,args.only_cell)


if __name__=="__main__":
    main()
