"""Run the prespecified second corner from sealed qualification inputs on Windows."""

import argparse
import json
import os
from pathlib import Path
import shutil
import sys

from audit_qualification import file_hash
from audit_real_calibration import inspect
from gaussian_batches import DESIGN, WORKER, dispatch_batch
from gaussian_evidence import json_read
from prepare_gaussian_corner_two import FILES, MODEL, input_plan, verify
from qualification_inventory import COMBINATIONS, tasks
from nuts_long import save


ROOT = Path(__file__).resolve().parents[2]


def verify_owned_entry(owner):
    if os.name != "nt":
        raise RuntimeError("Qualification dispatch requires native Windows")
    sys.path.insert(0, str(ROOT / "scripts/windows"))
    from job_objects import observe_named_job

    job = observe_named_job(json_read(owner / "job-intent.json")["name"])
    if (owner / "finished.json").exists() or job["state"] != "present" or not any(
            row["pid"] == os.getpid() and row["member_of_owned_job"] for row in job["members"]):
        raise ValueError("This process is outside the specified live Windows Job")


def calibration_binding(run, rscript, model=MODEL, retained=1024):
    launch = json_read(run / "intent.json")
    if ((launch["model"],launch.get("retained",1024)) != (model,retained)
            or launch["qualification_calls"] or launch["formal_held_out_calls"]):
        raise ValueError("Calibration campaign has the wrong cost or scope")
    if (Path(sys.executable).resolve() != Path(launch["python"]).resolve()
            or rscript.resolve() != Path(launch["rscript"]).resolve()
            or Path(os.environ["R_LIBS_USER"]).resolve() != Path(launch["r_library"]).resolve()):
        raise ValueError("The Python or R installation differs from measured calibration")
    outcome = {}
    for phase in ("development-calibration", "independent-replay"):
        entry = run / "owned" / phase
        started = json_read(entry / "started.json")
        finished = json_read(entry / "finished.json")
        if (started["source_commit"] != launch["source_commit"] or finished["exit_code"] != 0
                or finished["error"] is not None or finished["job_final"]["active_processes"] != 0):
            raise ValueError(f"Measured calibration did not close: {phase}")
        development = {"logistic_proxy": "calibrate_logistic_proxy.py", "ode_normal": "calibrate_ode_proxy.py",
                       "ode_fast": "calibrate_ode_proxy.py"}.get(model, "gaussian_batches.py")
        entry_point = (development if phase == "development-calibration"
                       else "audit_real_calibration.py")
        if not any(arg.endswith("/" + entry_point) for arg in started["command"]):
            raise ValueError(f"Measured calibration has a different executed command: {phase}")
        command = started["command"]
        if retained != 1024 and ("--retained" not in command or command[command.index("--retained")+1]!=str(retained)):
            raise ValueError(f"The executed calibration has another budget: {phase}")
        if phase == "independent-replay" and "--replay" not in started["command"]:
            raise ValueError("Calibration is missing the independent full-path replay")
        outcome[phase] = file_hash(entry / "finished.json")
    archived = run / "audit.json"
    reconstructed = inspect(run / "campaign", model=model, retained=retained)
    if json_read(archived) != dict(reconstructed, full_path_replay=True):
        raise ValueError("Measured calibration or its independent replay differs")
    return dict(source_commit=launch["source_commit"], completions=outcome, audit_sha256=file_hash(archived),
                cells={name: row["calibration_sha256"] for name, row in reconstructed["cells"].items()})


def input_files():
    return ("intent.json", "FROZEN.json", *(
        f"replicate-{i}/{name}" for i in (1, 2) for name in ("manifest.json", *FILES)))


def calibration_files():
    return tuple(f"{device}-{kernel}/{name}" for device, kernel in COMBINATIONS
                 for name in ("fit.json", "calibration.json"))


def snapshot_assets(root, resume, intent, wanted):
    if root.exists():
        if not resume or json_read(root / "intent.json") != intent:
            raise ValueError("Existing result requires an explicit, identity-matching resume")
    else:
        if resume:
            raise ValueError("There is no original result to resume")
        root.mkdir()
        for source, target in wanted:
            target.parent.mkdir(exist_ok=True, parents=True)
            with target.open("xb") as sink, source.open("rb") as stream:
                shutil.copyfileobj(stream, sink)
        save(root / "intent.json", intent)
    for source, target in wanted:
        if file_hash(source) != file_hash(target):
            raise ValueError(f"Local frozen asset differs: {target}")


def snapshot_sources(args, calibration, intent):
    inputs = args.output / "inputs"
    policies = args.output / "calibration"
    wanted = [(args.inputs / name, inputs / name) for name in input_files()]
    wanted += [(calibration / name, policies / name) for name in calibration_files()]
    snapshot_assets(args.output, args.resume, intent, wanted)
    if verify(args.first_block, args.prior_replay, inputs)["frozen_sha256"] != intent["inputs_frozen_sha256"]:
        raise ValueError("The copied scientific inputs are different")
    return inputs, policies


def run(args):
    verify_owned_entry(args.owned_command)
    frozen = verify(args.first_block, args.prior_replay, args.inputs)
    binding = calibration_binding(args.calibration_run, args.rscript)
    calibration = args.calibration_run / "campaign"
    block, _ = input_plan()
    selected = set(block["task_ids"])
    rows = [row for row in tasks() if row["task_id"] in selected]
    intent = dict(scope="corner_two", model=MODEL, formal_held_out=False,
                  design_sha256=file_hash(DESIGN), inputs_frozen_sha256=frozen["frozen_sha256"],
                  calibration=binding, prespecified_batch=block,
                  sources={name: file_hash(ROOT / name) for name in (
                      "scripts/prospective_plan/gaussian_corner_two.py",
                      "scripts/prospective_plan/gaussian_batches.py",
                      "scripts/prospective_plan/gaussian_evidence.py",
                      "scripts/prospective_plan/audit_real_calibration.py",
                      WORKER.relative_to(ROOT).as_posix())})
    if args.check:
        return dict(passed=True, sampling_calls=0, intent=intent)
    inputs, policies = snapshot_sources(args, calibration, intent)
    dispatch_batch(args.output, policies, args.rscript, intent["scope"], rows,
                   lambda row: inputs / f"replicate-{row['replicate']}")
    return json_read(args.output / "batch.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--first-block", required=True, type=Path)
    parser.add_argument("--prior-replay", required=True, type=Path)
    parser.add_argument("--calibration-run", required=True, type=Path)
    parser.add_argument("--owned-command", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--rscript", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resume", action="store_true")
    mode.add_argument("--check", action="store_true", help="Verify inputs, calibration and Windows Job without dispatch")
    args = parser.parse_args()
    print(json.dumps(run(args)))


if __name__ == "__main__":
    main()
