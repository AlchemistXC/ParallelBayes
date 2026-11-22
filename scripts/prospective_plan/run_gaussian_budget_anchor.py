"""Measure and independently replay the auxiliary Gaussian 4096-step workflows."""

import argparse
import json
from pathlib import Path

import numpy as np

from audit_qualification import file_hash
from audit_real_calibration import verify_attempt
from gaussian_batches import DESIGN, ROOT, WORKER, execute
from gaussian_corner_two import calibration_binding, calibration_files, snapshot_assets, verify_owned_entry
from gaussian_evidence import audit, json_read
from gaussian_input_arrays import ASSET_NAMES
from nuts_long import save
from prepare_gaussian_budget_anchor import MODELS, assignments, verify
from replay_early_gaussian import verify_first_use


def run(args):
    verify_owned_entry(args.owned_command)
    frozen = verify(args.original_forecast,args.model,args.inputs)
    measured = calibration_binding(args.calibration_run,args.rscript,args.model,4096)
    root = args.output
    intent = dict(scope="gaussian_budget_anchor",model=args.model,retained=4096,qualification_grid_calls=0,
                  formal_held_out_calls=0,original_sha256=file_hash(args.original_forecast),
                  seal_sha256=frozen["frozen_sha256"],calibration=measured,design_sha256=file_hash(DESIGN),
                  sources={name:file_hash(ROOT/name) for name in (
                      "scripts/prospective_plan/run_gaussian_budget_anchor.py",
                      "scripts/prospective_plan/gaussian_batches.py",
                      "scripts/prospective_plan/gaussian_evidence.py",WORKER.relative_to(ROOT).as_posix())})
    if args.check:
        return dict(passed=True,new_sampling_calls=0,intent=intent)
    sealed = root/"sealed"
    original = root/"original-forecast.json"
    policies = root/"calibration"
    files = ("intent.json","FROZEN.json",*(f"input/{name}" for name in ("manifest.json",*ASSET_NAMES)))
    wanted = [(args.inputs/name,sealed/name) for name in files]
    wanted += [(args.original_forecast,original)]
    wanted += [(args.calibration_run/"campaign"/name,policies/name) for name in calibration_files()]
    snapshot_assets(root,args.resume,intent,wanted)
    if verify(original,args.model,sealed)["frozen_sha256"]!=intent["seal_sha256"]:
        raise ValueError("Copied auxiliary inputs differ from the original seal")
    attempts = []
    for task in assignments(args.model):
        device,kernel,arm,task_id = (task[name] for name in ("device","kernel","arm","task_id"))
        directory = root/("attempt-"+task_id)
        cell = policies/f"{device}-{kernel}"
        result = execute(sealed/"input",directory,device,kernel,arm,args.rscript,
                         fitted=cell/"fit.json" if arm=="first_use" else None,
                         calibration=cell/"calibration.json" if arm=="first_use" else None,
                         qualification_task=task_id)
        attempts.append(dict(task_id=task_id,status=result["status"],terminal_sha256=file_hash(directory/"terminal.json")))
    result = dict(scope=intent["scope"],model=args.model,retained=4096,qualification_grid_calls=0,
                  formal_held_out_calls=0,attempts=attempts,seal_sha256=intent["seal_sha256"],
                  status="completed" if all(row["status"]=="completed" for row in attempts) else "failed")
    terminal = root/"anchor-closure.json"
    if terminal.exists():
        if json_read(terminal)!=result:
            raise ValueError("Closed auxiliary results changed")
    else:
        save(terminal,result)
    return result


def read_completed(root):
    intent = json_read(root/"intent.json")
    closure = json_read(root/"anchor-closure.json")
    model = intent["model"]
    original = root/"original-forecast.json"
    frozen = verify(original,model,root/"sealed")
    inputs = root/"sealed"/"input"
    tasks = assignments(model)
    if (intent["scope"]!="gaussian_budget_anchor" or closure["scope"]!=intent["scope"]
            or closure["model"]!=model or closure["status"]!="completed" or closure["retained"]!=4096
            or intent["original_sha256"]!=file_hash(original)
            or frozen["frozen_sha256"]!=intent["seal_sha256"] or intent["seal_sha256"]!=closure["seal_sha256"]
            or any(record[key]!=0 for record in (intent,closure)
                   for key in ("qualification_grid_calls","formal_held_out_calls"))
            or len(closure["attempts"])!=len(tasks)):
        raise ValueError("Auxiliary benchmark did not close with a complete scoped frame")
    for assigned,row in zip(tasks,closure["attempts"],strict=True):
        directory = root/("attempt-"+assigned["task_id"])
        status = verify_attempt(directory,inputs,assigned["kernel"],False)
        if (row["task_id"]!=assigned["task_id"] or row["status"]!="completed" or status["status"]!="completed"
                or row["terminal_sha256"]!=file_hash(directory/"terminal.json")
                or (status["device"],status["kernel"],status["arm"]) != (
                    assigned["device"],assigned["kernel"],assigned["arm"])):
            raise ValueError("An auxiliary attempt is missing or misassigned")
    return tasks,inputs


def replay(root):
    tasks, inputs = read_completed(root)
    pairs = {}
    checks = []
    for row in tasks:
        directory = root/("attempt-"+row["task_id"])
        work = directory/"work"
        result = audit(inputs,work,row["kernel"])
        if not result["passed"]:
            raise ValueError("Auxiliary independent path replay failed")
        if row["arm"]=="first_use":
            verify_first_use(root/"calibration",row,inputs,work)
        with np.load(work/"path.npz",allow_pickle=False) as files:
            accept = files["accept"]
        pair = (row["device"],row["kernel"])
        timestamp = json_read(directory/"intent.json")["started_ns"]
        if row["arm"]=="first_use":
            pairs[pair] = timestamp,accept
        elif timestamp<=pairs[pair][0] or not np.array_equal(accept,pairs[pair][1]):
            raise ValueError("Auxiliary pairing order or acceptance events differ")
        checks.append(dict(task_id=row["task_id"],**result))
    return dict(scope="gaussian_budget_anchor",passed=True,paths=checks,
                closure_sha256=file_hash(root/"anchor-closure.json"),qualification_grid_calls=0,new_sampling_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="action",required=True)
    actual = subcommands.add_parser("run")
    actual.add_argument("--model",required=True,choices=MODELS)
    for name in ("inputs","original-forecast","calibration-run","owned-command","rscript","output"):
        actual.add_argument(f"--{name}",required=True,type=Path)
    mode = actual.add_mutually_exclusive_group()
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--resume",action="store_true")
    replay_only = subcommands.add_parser("replay")
    replay_only.add_argument("result",type=Path)
    replay_only.add_argument("output",type=Path)
    args = parser.parse_args()
    if args.action=="replay":
        save(args.output,replay(args.result))
    else:
        result = run(args)
        print(json.dumps(result))
        if result.get("status")=="failed":
            raise SystemExit("Auxiliary measurements contain preserved failed attempts")


if __name__=="__main__":
    main()
