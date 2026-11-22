"""Read the actual clock and logical byte components of qualified workflow calls."""

from pathlib import PurePosixPath

from audit_qualification import audit, file_hash
from first_use_policy import DISCARD, number
from gaussian_evidence import json_read
from prepare_gaussian_qualification import input_label
from qualification_batches import batches
from qualification_inventory import tasks
from run_gaussian_budget_anchor import read_completed


def input_path(root, scope, row):
    if scope == "gaussian_budget_anchor":
        return root / "sealed" / "input"
    if scope in ("ode_proxy_qualification", "longest_qualification") and row['model'].startswith('ode_'):
        label = f"{row['model']}-{row['steps']}-r{row['replicate']}"
    elif scope in ("gaussian_qualification", "longest_qualification"):
        label = input_label(dict(row, retained=row["steps"]))
    else:
        label = f"replicate-{row['replicate']}" if scope == "corner_two" else f"first_block-{row['replicate']}"
    return root / "inputs" / label


def verified_frame(root, replay):
    closure = json_read(root / "batch.json")
    ledger = root / "qualification_ledger.jsonl"
    accounting = audit(ledger, root)
    independent = json_read(replay)
    attempted = {row["task_id"] for row in tasks()} - set(accounting["not_started_task_ids"])
    details = independent["paths"]
    sealed_scopes = ("gaussian_qualification", "ode_proxy_qualification", "longest_qualification")
    if (closure["scope"] not in ("first_block", "corner_two", *sealed_scopes)
            or closure["status"] != "completed"
            or closure["ledger_sha256"] != accounting["ledger_sha256"]
            or closure["count"] != len(attempted)
            or accounting["total_attempts"] != len(attempted)
            or independent["scope"] != closure["scope"] or independent["passed"] is not True
            or independent["new_sampling_calls"] != 0 or len(details) != len(attempted)
            or {item["task_id"] for item in details} != attempted
            or any(item["passed"] is not True or item["acceptance_mismatches"] != 0
                   or item["rejection_self_transition_mismatches"] != 0 for item in details)):
        raise ValueError("Budget observations require complete frame and independent path evidence")
    if closure["scope"] in sealed_scopes:
        planned = json_read(root/"intent.json")["prespecified_batch"]
    else:
        planned = batches()[0 if closure["scope"]=="first_block" else 1]
    if planned != batches()[planned["batch"]-1] or attempted != set(planned["task_ids"]):
        raise ValueError("Budget observations differ from the prespecified batch")
    return closure["scope"], attempted


def load_observation(root, scope, row):
    folder = root / ("attempt-" + row["task_id"])
    data = input_path(root, scope, row)
    manifest = json_read(data / "manifest.json")
    terminal_path = folder / "terminal.json"
    terminal = json_read(terminal_path)
    receipt = json_read(folder / "work/result.json")
    decision = json_read(folder / "work/decision-before-tape.json")
    if (terminal["status"] != "completed" or receipt["status"] != "completed"
            or (terminal["device"],terminal["kernel"],terminal["arm"]) != (row["device"],row["kernel"],row["arm"])
            or manifest["retained"] != row["steps"] or manifest["discard"] != DISCARD
            or receipt["input_manifest_sha256"] != file_hash(data / "manifest.json")
            or decision["arm"] != row["arm"]
            or receipt["decision_sha256"] != file_hash(folder / "work/decision-before-tape.json")):
        raise ValueError("Budget observation identity or terminal state differs")
    wall = number(terminal["elapsed_seconds"], "actual outer call", positive=True)
    timing = receipt["timing"]
    kernel = number(timing["sample"], "primary sampling") + number(timing["fallback"], "fallback sampling")
    setup = number(receipt["input_setup_seconds"], "in-process target preparation")
    diagnostics = number(receipt["save_and_diagnostics_seconds"], "diagnostic delivery")
    probe = number(decision["inputs"]["probe_seconds"], "incremental probe") if row["arm"] == "first_use" else 0.
    residual = wall - (kernel + setup + diagnostics + probe)
    if residual < -1e-9:
        raise ValueError("Nested measurements exceed outer wall clock")

    names = set(terminal["files"]) | {"terminal.json"}
    if any(PurePosixPath(name).is_absolute() or ".." in PurePosixPath(name).parts or "\\" in name
           or not (folder/name).resolve(strict=True).is_relative_to(folder.resolve()) for name in names):
        raise ValueError("Budget asset path escapes its attempt")
    sizes = {name: (folder / name).stat().st_size for name in names}
    retained = sizes["work/r-diagnostics/draws.f64"] + sizes["work/r-diagnostics/draws.f64.roundtrip"]
    trace = sizes["work/path.npz"] + sizes.get("work/primary-failed.npz", 0)
    solver_record = sizes["work/result.json"] + sizes.get('work/ode-solve-waves.jsonl', 0)
    candidate_files = set(manifest["files"]) | {"manifest.json"}
    if candidate_files != {"manifest.json","target.npz","probe.npz","tape.npz"}:
        raise ValueError("Unexpected shared input files")
    shared = {name: (data / name).stat().st_size for name in candidate_files}
    return dict(
        task_id=row["task_id"], model=row["model"], device=row["device"], kernel=row["kernel"],
        arm=row["arm"], retained=row["steps"], tape_sha256=manifest["files"]["tape.npz"],
        input_manifest_sha256=file_hash(data/"manifest.json"), terminal_sha256=file_hash(terminal_path),
        wall_seconds=wall, setup_seconds=setup, probe_seconds=probe, sampling_seconds=kernel,
        diagnostic_delivery_seconds=diagnostics, other_seconds=max(0., residual),
        executed_rounds=receipt["primary"]["iterations"]+(
            receipt["diagnostics"]["iterations"] if receipt["fallback"] else 0),
        selected_window=receipt["effective_window"], fallback=receipt["fallback"],
        logical_attempt_bytes=sum(sizes.values()), path_bytes=trace, retained_diagnostic_bytes=retained,
        solver_record_bytes=solver_record, other_bytes=sum(sizes.values())-trace-retained-solver_record,
        shared_tape_bytes=shared["tape.npz"], shared_other_bytes=sum(shared.values())-shared["tape.npz"])


def load(root, replay):
    closure = root/"anchor-closure.json"
    if closure.exists():
        rows, _ = read_completed(root)
        proof = json_read(replay)
        checks = proof["paths"]
        if (proof["scope"]!="gaussian_budget_anchor" or proof["passed"] is not True
                or proof["closure_sha256"]!=file_hash(closure) or proof["qualification_grid_calls"]!=0
                or proof["new_sampling_calls"]!=0 or len(checks)!=len(rows)
                or {row["task_id"] for row in checks}!={row["task_id"] for row in rows}
                or any(not row["passed"] or row["acceptance_mismatches"]!=0
                       or row["rejection_self_transition_mismatches"]!=0
                       or row["checked_warmup_and_retained"]!=4096+DISCARD for row in checks)):
            raise ValueError("Auxiliary budget evidence is missing its independent path replay")
        return [load_observation(root,proof["scope"],dict(row,steps=row["retained"])) for row in rows]
    scope, tape = verified_frame(root, replay)
    return [load_observation(root, scope, row) for row in tasks()
            if row["task_id"] in tape and row["arm"] in ("sequential", "first_use")]
