"""Cold eager worker for the synthetic hierarchical logistic qualification proxy."""

import time

from gaussian_first_use import arguments, configure_device, run_workflow, verify_policy
from gaussian_evidence import json_read, source_array
from logistic_adapter import build
from logistic_proxy_inputs import DIMENSION, FILES, MODEL, ROLES, declaration, frame
from nuts_long import diagnostics


def check_manifest(args, manifest):
    role = manifest["scope"].removeprefix("logistic_proxy_")
    if role not in ROLES:
        raise ValueError("The input is outside the synthetic logistic proxy namespace")
    record = {key:value for key,value in manifest.items() if key!="files"}
    if record!=declaration(role,manifest["index"]) or set(manifest["files"])!=FILES:
        raise ValueError("The logistic proxy is not the declared fixed input")
    if role=="qualification":
        chosen = (args.qualification_task,args.device,args.kernel,args.arm)
        available = {(row["task_id"],row["device"],row["kernel"],row["arm"])
                     for row in frame()[manifest["batch"]] if row["model"]==MODEL}
        if chosen not in available or args.preprobe_window:
            raise ValueError("The requested call is outside the sealed logistic qualification batch")
    elif args.qualification_task or args.arm in ("first_use","short_race"):
        raise ValueError("The logistic development scope cannot dispatch a qualification arm")


def logistic_delivery(values, names, directory, rscript):
    return diagnostics(values,directory,rscript)


def main():
    entered = time.perf_counter()
    args = arguments(__doc__)
    manifest = json_read(args.inputs/"manifest.json")
    check_manifest(args,manifest)
    policy = verify_policy(args,manifest,"logistic_proxy_calibration")
    configure_device(args.device)
    args.output.mkdir()
    target = source_array(args.inputs,manifest,"target.npz")
    initial = target["initial"]
    if initial.shape!=(4,DIMENSION):
        raise ValueError("Logistic proxy expected four 130-dimensional initial coordinates")
    model = build(target["trials"],target["successes"],args.device)
    run_workflow(args,manifest,model,initial,entered,policy,logistic_delivery)


if __name__=="__main__":
    main()
