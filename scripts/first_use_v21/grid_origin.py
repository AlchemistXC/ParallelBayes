"""Read the paused b938609 stage without writing, launching or regenerating inputs."""

import csv
import hashlib
import math

import grid_plan as gp
import phase1 as stage
import plan

REFERENCE = stage.DOC / "boundary-review" / "reconstructed-90.csv"
REFERENCE_SHA = "0beef3ced31ab94302f7c9dac0dc7565345fa9c5451cbe1f5a6ee87e4d91fffc"
FILES = {
    "task.json",
    "launch.json",
    "stdout.log",
    "stderr.log",
    "work/result.json",
    "work/path.npz",
    "work/diagnostics.json",
    "work/r-diagnostics/draws.f64",
    "work/r-diagnostics/draws.f64.roundtrip",
    "work/r-diagnostics/transport.json",
    "work/r-diagnostics/stdout.log",
    "work/r-diagnostics/stderr.log",
    "work/r-diagnostics/posterior.json",
}


def record(attempt, receipt, result):
    """Reconstruct the record format hashed by phase1.drive at the original pause."""
    return {
        "id": result["task"]["id"],
        "attempt": attempt.name,
        "receipt_sha256": stage.sha(attempt / "receipt.json"),
        "worker_seconds": receipt["worker_seconds"],
        "end_to_end_seconds": result["end_to_end_seconds"],
        "session_seconds": result["session_seconds"],
        "sample_seconds": result["sample_seconds"],
        "audit_seconds": result["audit_seconds"],
        "sampled_rss_peak": receipt["sampled_rss_peak"],
        "peak_job_commit": receipt["peak_job_commit"],
        "memory": result["memory"],
        "segments": result["segments"],
        "rounds": result["rounds"],
        "esjd": result["esjd"],
        "acceptance": result["acceptance_rate"],
        "moved_all_chains": result["moved_all_chains"],
        "primary_nonconstant": result["primary_nonconstant"],
        "undefined": result["delivery"]["undefined"],
        "attempt_bytes": sum(p.stat().st_size for p in attempt.rglob("*") if p.is_file()),
    }


def _reference():
    if stage.sha(REFERENCE) != REFERENCE_SHA:
        raise ValueError("Changed Mac reference for original tasks")
    with REFERENCE.open(encoding="utf8", newline="") as stream:
        rows = {row["id"]: row for row in csv.DictReader(stream)}
    if set(rows) != {t["id"] for t in plan.tuning()}:
        raise ValueError("Reference does not cover original tuning tasks")
    return rows


def _read_tape(path):
    """Hash actual arrays in the original sampler format without importing torch."""
    import numpy as np

    digest = hashlib.sha256()
    with np.load(path, allow_pickle=False) as source:
        for key in ("directions", "log_uniform", "noise"):
            array = np.ascontiguousarray(source[key], dtype="<f8")
            digest.update(key.encode())
            digest.update(str(array.shape).encode())
            digest.update(array.tobytes())
        return digest.hexdigest(), source["initial"]


def _verify_path(attempt, result, reference, initial):
    import numpy as np
    from reconstruct_tuning import measure

    with np.load(attempt / "work/path.npz", allow_pickle=False) as saved:
        path, events = saved["path"], saved["accept"]
    if (
        path.shape != (4, 1536, plan.DIMS[result["task"]["model"]])
        or path.dtype != np.float64
        or initial.shape != path[:, 0].shape
        or initial.dtype != np.float64
        or not np.isfinite(initial).all()
    ):
        raise ValueError("Invalid original trajectory or initial state")
    observed = measure(path, events)
    prev = np.concatenate((initial[:, None], path[:, :-1]), axis=1)
    if (
        not np.array_equal(prev[~events].view(np.uint64), path[~events].view(np.uint64))
        or observed["event_sha256"] != reference["event_sha256"]
        or observed["all_rejections"] != result["audit"]["rejected"]
        or observed["acceptance"] != result["acceptance_rate"]
        or not math.isclose(observed["esjd"], result["esjd"], rel_tol=1e-12)
        or observed["mobile"] != result["moved_all_chains"]
        or observed["nonconstant"] != result["primary_nonconstant"]
    ):
        raise ValueError(f"Original events or jumps differ for {result['task']['id']}")


def _inventory(root, identity):
    saved = stage.read(root / "plan.json")
    if (
        identity["identity"] != plan.VERSION
        or identity["commit"] != gp.BASE_COMMIT
        or identity["plan_sha256"] != stage.digest(saved)
    ):
        raise ValueError("Original source commit, identity or plan digest differs")
    expected = stage.inventory()
    # Validate every assignment, allowing only last-bit platform math in step scaling.
    for task, actual in zip(expected["tasks"], saved["tasks"], strict=True):
        if "step_size" in task and math.isclose(actual["step_size"], task["step_size"], rel_tol=1e-15):
            task["step_size"] = actual["step_size"]
    if saved != expected:
        raise ValueError("Original task inventory differs")
    return saved["tasks"][:90]


def _attempt(attempt, task, binding, reference, tape):
    receipt = stage.read(attempt / "receipt.json")
    files = receipt["files"]
    if (
        receipt["task"] != task
        or receipt["binding"] != binding
        or receipt["status"] != "completed"
        or receipt["exit_code"] != 0
        or not (0 < receipt["worker_seconds"] < math.inf)
        or stage.read(attempt / "task.json") != task
        or set(files) != FILES
        or stage.hashes(attempt) != files
    ):
        raise ValueError(f"Original receipt or files differ for {task['id']}")
    result = stage.read(attempt / "work/result.json")
    stage.require_valid(task, result)
    if (
        result["executor"] != "sequential"
        or result["window"] != 1
        or result["rounds"] != 1536
        or result["stopping_reason"] != "output_standard_met"
        or result["audit"]["oracle"] != "independent_numpy"
        or result["audit"]["rejected"] != int(reference["all_rejections"])
        or result["tape_sha256"] != tape[0]
        or result["acceptance_rate"] != float(reference["acceptance"])
        or not math.isclose(result["esjd"], float(reference["esjd"]), rel_tol=1e-10, abs_tol=1e-12)
        or result["moved_all_chains"] is not True
        or result["primary_nonconstant"] is not True
        or files["work/r-diagnostics/draws.f64"] != files["work/r-diagnostics/draws.f64.roundtrip"]
        or result["delivery"]["roundtrip_sha256"] != files["work/r-diagnostics/draws.f64"]
    ):
        raise ValueError(f"Original audit, tape, R bytes or Mac reference differs for {task['id']}")
    _verify_path(attempt, result, reference, tape[1])
    return result, record(attempt, receipt, result)


def validate(root):
    """Verify the complete, no-retry 90/0 boundary before allowing reuse."""
    if root.is_symlink() or any(
        p.is_symlink() or getattr(p, "is_junction", lambda: False)() for p in root.rglob("*")
    ):
        raise ValueError("Original evidence must be self-contained")
    required = {"identity.json", "inputs.json", "plan.json", "selection.json", "inputs", "runs"}
    if {p.name for p in root.iterdir()} - {".writer"} != required:
        raise ValueError("Expected the paused stage-one root only")
    identity = stage.read(root / "identity.json")
    tuning = _inventory(root, identity)
    inputs = stage.read(root / "inputs.json")
    names = {f"{t['model']}-{t['replicate']}.npz" for t in tuning + plan.checks()}
    folder = root / "inputs"
    if (
        set(inputs) != names
        or {p.name for p in folder.iterdir()} != names
        or any(stage.sha(folder / n) != inputs[n] for n in names)
    ):
        raise ValueError("Original inputs or manifest differ")
    binding = stage.digest({"environment": identity, "files": inputs})
    if {p.name for p in (root / "runs").iterdir()} != {t["id"] for t in tuning}:
        raise ValueError("Expected only the 90 tuning tasks")

    reference = _reference()
    records, results, tapes = [], {}, {}
    for t in tuning:
        name = f"{t['model']}-{t['replicate']}.npz"
        if name not in tapes:
            tapes[name] = _read_tape(folder / name)
        task = {**t, "input_sha256": inputs[name]}
        job = root / "runs" / t["id"]
        attempt = job / "attempt-001"
        if list(job.iterdir()) != [attempt]:
            raise ValueError(f"Expected a single original attempt for {t['id']}")
        result, row = _attempt(attempt, task, binding, reference[t["id"]], tapes[name])
        records.append(row)
        results[t["id"]] = result
    if (
        sum(r["audit"]["checked_transitions"] for r in results.values()) != 552960
        or sum(r["audit"]["rejected"] for r in results.values()) != 292111
    ):
        raise ValueError("Unexpected original audit totals")
    locked = plan.select({t["id"]: {**results[t["id"]], "task": t} for t in plan.tuning()})
    locked.update(binding=binding, tuning_records_sha256=stage.digest(records))
    if (
        locked["review"] != gp.ORIGINAL_REVIEW
        or locked["selected"] != gp.ORIGINAL_WINNERS
        or stage.read(root / "selection.json") != locked
    ):
        raise ValueError("Original boundary selection or record digest differs")
    return {
        "identity": identity,
        "inputs": inputs,
        "results": results,
        "records": records,
        "selection": locked,
        "binding": binding,
    }
