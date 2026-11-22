"""Dispatch a later prespecified Gaussian corner from its sealed arrays on Windows."""

import argparse
import json
from pathlib import Path
import sys

from audit_qualification import audit, file_hash
from audit_real_calibration import inspect
from gaussian_batches import DESIGN, ROOT, WORKER, dispatch_batch
from gaussian_corner_two import calibration_binding, calibration_files, snapshot_assets, verify_owned_entry
from gaussian_evidence import GAUSSIAN_CALIBRATION_BUDGETS, REPRESENTATIVE_GAUSSIAN, json_read
from gaussian_input_arrays import ASSET_NAMES
from first_use_policy import DISCARD
from prepare_gaussian_qualification import input_label, verify
from qualification_batches import batches
from qualification_inventory import COMBINATIONS, tasks
from step4_gate import verify as verify_step_four


def previous_binding(previous, replay, planned):
    ledger = previous / "qualification_ledger.jsonl"
    accounted = audit(ledger, previous)
    boundary = json_read(previous / "batch.json")
    independent = json_read(replay)
    ids = set(planned["task_ids"])
    if (ids.intersection(accounted["not_started_task_ids"]) or accounted["attempted"] != len(ids)
            or boundary["status"] != "completed" or boundary["count"] != len(ids)
            or boundary["ledger_sha256"] != accounted["ledger_sha256"]):
        raise ValueError("The preceding prespecified qualification batch has not closed")
    paths = independent["paths"]
    required_steps = {row["task_id"]: row["steps"]+DISCARD for row in tasks() if row["task_id"] in ids}
    if (independent["passed"] is not True or independent["new_sampling_calls"] != 0
            or independent["scope"] != boundary["scope"]
            or len(paths) != len(ids) or {row["task_id"] for row in paths} != ids or any(
                row["passed"] is not True or row["acceptance_mismatches"] != 0
                or row["rejection_self_transition_mismatches"] != 0
                or row["checked_warmup_and_retained"] != required_steps[row["task_id"]]
                for row in paths)):
        raise ValueError("The preceding qualification path replay did not pass")
    return dict(batch=planned["batch"], ledger_sha256=accounted["ledger_sha256"],
                independent_replay_sha256=file_hash(replay))


def policy_path(value):
    cell, sep, path = value.partition("=")
    model, _, budget = cell.partition(":")
    if not sep or not path or (budget and not budget.isdecimal()):
        raise argparse.ArgumentTypeError("Expected a Gaussian calibration as MODEL[:RETAINED]=PATH")
    retained = int(budget) if budget else 1024
    if retained not in GAUSSIAN_CALIBRATION_BUDGETS.get(model,()):
        raise argparse.ArgumentTypeError("That Gaussian calibration cost and budget are outside the frame")
    return (model,retained), Path(path)


def forecast_path(value):
    model, sep, path = value.partition("=")
    if not sep or not path or 256 not in GAUSSIAN_CALIBRATION_BUDGETS.get(model,()):
        raise argparse.ArgumentTypeError("Expected an intermediate-cost forecast as MODEL=PATH")
    return model, Path(path)


def bind_short_forecasts(entries, groups):
    needed = {group["model"] for group in groups if group["retained"]==4096}
    files = dict(entries)
    if len(files)!=len(entries) or set(files)!=needed:
        raise ValueError("Each 4096-step intermediate cost needs the frozen 256-step forecast")
    for model,path in files.items():
        report = json_read(path)
        expected = {row["task_id"] for row in tasks() if row["model"]==model and row["steps"]==256
                    and row["arm"] in ("first_use","sequential")}
        observations = report["observations"]
        estimates = report["estimates"]
        workflows = {(device,kernel,arm) for device,kernel in COMBINATIONS for arm in ("sequential","first_use")}
        if (report["target_retained"]!=4096 or report["revision"]!="256_anchor"
                or report["new_sampling_calls"]!=0 or len(observations)!=len(expected)
                or {row["task_id"] for row in observations}!=expected
                or len(estimates)!=len(workflows)
                or {(row["device"],row["kernel"],row["arm"]) for row in estimates}!=workflows
                or any(row["model"]!=model or row["independent_input_counts"]!={"256":3} for row in estimates)):
            raise ValueError("The short forecast must bind all three preceding measured input groups")
    return files


def step_four_calibration(campaign, release, owner, rscript):
    accepted = verify_step_four(release)
    reconstructed = inspect(campaign)
    if accepted != dict(reconstructed,full_path_replay=accepted["full_path_replay"]):
        raise ValueError("Representative calibration differs from the released campaign")
    started = json_read(owner/"started.json")
    finished = json_read(owner/"finished.json")
    command = started["command"]
    if (finished["exit_code"]!=0 or finished["error"] is not None
            or finished["job_final"]["active_processes"]!=0
            or Path(command[0]).resolve()!=Path(sys.executable).resolve()
            or "--rscript" not in command or Path(command[command.index("--rscript")+1]).resolve()!=rscript.resolve()
            or not any(arg.endswith("/gaussian_batches.py") for arg in command) or "calibrate" not in command
            or "--only-cell" in command or "--model" in command or "--retained" in command):
        raise ValueError("Historical native calibration command or environment differs")
    for name in ("stdout.log","stderr.log"):
        if file_hash(owner/name)!=finished["logs"][name]:
            raise ValueError("Historical calibration log checksum differs")
    return dict(source_commit=started["source_commit"],release_sha256=file_hash(release),
                finished_sha256=file_hash(owner/"finished.json"),
                cells={name:row["calibration_sha256"] for name,row in reconstructed["cells"].items()})


def run(args):
    verify_owned_entry(args.owned_command)
    frozen = verify(args.inputs, args.batch)
    frame = json_read(args.inputs / "intent.json")["frame"]
    groups = frame["inputs"]
    requirements = {(group["model"],group["retained"]) for group in groups}
    if (frame["stage"] not in ("gaussian_corners","gaussian_intermediate")
            or any(n not in GAUSSIAN_CALIBRATION_BUDGETS.get(model,()) for model,n in requirements)):
        raise ValueError("This runtime has no measured calibration for the requested model and budget")
    planned = batches()
    previous = previous_binding(args.previous, args.previous_replay, planned[args.batch-2])
    policies = dict(args.calibration)
    previous_key = (REPRESENTATIVE_GAUSSIAN,1024)
    legacy = [previous_key] if args.step_four_calibration else []
    if (len(policies)!=len(args.calibration) or set(policies).intersection(legacy)
            or set(policies).union(legacy)!=requirements):
        raise ValueError("Each planned Gaussian cost and budget needs its own measured calibration")
    measurements = {f"{model}:{n}": calibration_binding(directory,args.rscript,model,n)
                    for (model,n),directory in policies.items()}
    campaigns = {key:directory/"campaign" for key,directory in policies.items()}
    if legacy:
        campaign, release, owner = args.step_four_calibration
        measurements[f"{REPRESENTATIVE_GAUSSIAN}:1024"] = step_four_calibration(campaign,release,owner,args.rscript)
        campaigns[previous_key] = campaign
    original_forecasts = bind_short_forecasts(args.intermediate_forecast,groups)
    block = planned[args.batch-1]
    selected = set(block["task_ids"])
    rows = [row for row in tasks() if row["task_id"] in selected]
    source_files = ("scripts/prospective_plan/run_gaussian_qualification.py",
                    "scripts/prospective_plan/gaussian_batches.py",
                    "scripts/prospective_plan/gaussian_corner_two.py",
                    "scripts/prospective_plan/gaussian_evidence.py",
                    "scripts/prospective_plan/audit_real_calibration.py",
                    WORKER.relative_to(ROOT).as_posix())
    intent = dict(scope="gaussian_qualification", formal_held_out=False,
                  design_sha256=file_hash(DESIGN), inputs_frozen_sha256=frozen["frozen_sha256"],
                  calibration=measurements, preceding_batch=previous, prespecified_batch=block,
                  intermediate_forecasts={model:file_hash(path) for model,path in original_forecasts.items()},
                  sources={name: file_hash(ROOT / name) for name in source_files})
    if args.check:
        return dict(passed=True, sampling_calls=0, intent=intent)

    inputs = args.output / "inputs"
    saved_policies = args.output / "calibration"
    names = ["intent.json","FROZEN.json"]
    names.extend(f"{input_label(group)}/{asset}" for group in groups for asset in ("manifest.json",*ASSET_NAMES))
    wanted = [(args.inputs/name,inputs/name) for name in names]
    wanted.extend((directory/file,saved_policies/model/str(n)/file)
                  for (model,n),directory in campaigns.items() for file in calibration_files())
    wanted.extend((path,args.output/"forecasts"/f"{model}.json") for model,path in original_forecasts.items())
    snapshot_assets(args.output,args.resume,intent,wanted)
    if verify(inputs,args.batch)["frozen_sha256"] != frozen["frozen_sha256"]:
        raise ValueError("The local Gaussian arrays differ from the original seal")
    dispatch_batch(args.output,None,args.rscript,intent["scope"],rows,
                   lambda row: inputs/input_label(dict(row,retained=row["steps"])),
                   policy_for=lambda row: saved_policies/row["model"]/str(row["steps"]))
    return json_read(args.output / "batch.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True, type=int)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--previous", required=True, type=Path)
    parser.add_argument("--previous-replay", required=True, type=Path)
    parser.add_argument("--calibration", type=policy_path, action="append", default=[])
    parser.add_argument("--step-four-calibration", type=Path, nargs=3,
                        metavar=("CAMPAIGN","RELEASE","OWNED_COMMAND"))
    parser.add_argument("--intermediate-forecast", type=forecast_path, action="append", default=[])
    parser.add_argument("--owned-command", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--rscript", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resume", action="store_true")
    mode.add_argument("--check", action="store_true")
    print(json.dumps(run(parser.parse_args())))


if __name__ == "__main__":
    main()
