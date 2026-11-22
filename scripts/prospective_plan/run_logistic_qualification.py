"""Dispatch one sealed synthetic logistic qualification batch under a Windows Job."""

import argparse
import json
from pathlib import Path

from audit_qualification import file_hash
from calibrate_logistic_proxy import WORKER, run_attempt
from gaussian_batches import DESIGN, ROOT, dispatch_batch
from gaussian_corner_two import calibration_binding, calibration_files, snapshot_assets, verify_owned_entry
from gaussian_evidence import json_read
from logistic_proxy_inputs import FILES, MODEL, RETAINED, frame, verify, verify_input
from qualification_batches import batches
from run_gaussian_qualification import previous_binding


def run(args):
    verify_owned_entry(args.owned_command)
    if args.batch not in frame():
        raise ValueError("This entry only runs the three prespecified logistic proxy batches")
    rows = frame()[args.batch]
    replicate = rows[0]["replicate"]
    name = f"replicate-{replicate}"
    frozen = verify(args.inputs)
    preceding = previous_binding(args.previous,args.previous_replay,batches()[args.batch-2])
    policies = calibration_binding(args.calibration_run,args.rscript,MODEL,RETAINED)
    input_manifest = args.inputs/name/"manifest.json"
    intent = dict(scope="logistic_proxy_qualification",model=MODEL,retained=RETAINED,formal_held_out=False,
                  input_seal_sha256=frozen["frozen_sha256"],input_manifest_sha256=file_hash(input_manifest),
                  preceding_batch=preceding,calibration=policies,prespecified_batch=batches()[args.batch-1],
                  design_sha256=file_hash(DESIGN),
                  sources={file:file_hash(ROOT/file) for file in (
                      "scripts/prospective_plan/run_logistic_qualification.py",
                      "scripts/prospective_plan/gaussian_batches.py",WORKER.relative_to(ROOT).as_posix())})
    if args.check:
        return dict(passed=True,new_sampling_calls=0,intent=intent)
    target = args.output/"inputs"/name
    calibration = args.output/"calibration"
    wanted = [(args.inputs/name/file,target/file) for file in ("manifest.json",*sorted(FILES))]
    wanted += [(args.inputs/"FROZEN.json",args.output/"inputs/FROZEN.json")]
    wanted += [(args.calibration_run/"campaign"/file,calibration/file) for file in calibration_files()]
    snapshot_assets(args.output,args.resume,intent,wanted)
    verify_input(target,"qualification",replicate)
    if file_hash(target/"manifest.json")!=intent["input_manifest_sha256"]:
        raise ValueError("The copied logistic input differs")
    dispatch_batch(args.output,calibration,args.rscript,intent["scope"],rows,lambda row:target,
                   attempt_runner=run_attempt)
    return json_read(args.output/"batch.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch",required=True,type=int)
    for name in ("inputs","previous","previous-replay","calibration-run","owned-command","rscript","output"):
        parser.add_argument(f"--{name}",required=True,type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resume",action="store_true")
    mode.add_argument("--check",action="store_true")
    print(json.dumps(run(parser.parse_args())))


if __name__=="__main__":
    main()
