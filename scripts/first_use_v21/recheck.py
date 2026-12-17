"""Read-only Mac replay of a Windows v2.1 phase-one return, with a new report."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import numpy as np

import plan
import worker


def read(path):
    if path.is_symlink():
        raise ValueError(f"Unexpected link {path.name}")
    return json.loads(path.read_bytes())


def sha(path):
    if path.is_symlink():
        raise ValueError(f"Unexpected link {path.name}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_r(directory, receipt, values, names, rscript):
    """Compare exact archived R transport and recomputed transformed values.

    Exp, sigmoid and matrix arithmetic may round differently on Mac and Windows.
    The two transport files must still agree byte for byte.
    """
    transport = read(directory / "transport.json")
    fit = dict(id="joint", input="draws.f64", shape=list(values.shape), names=names)
    raw = (directory / "draws.f64").read_bytes()
    if (
        transport["fits"] != [fit]
        or len(raw) != 8 * values.size
        or raw != (directory / "draws.f64.roundtrip").read_bytes()
        or hashlib.sha256(raw).hexdigest() != receipt["roundtrip_sha256"]
    ):
        raise ValueError("R transport dimensions, columns or bytes do not match")
    archived = np.frombuffer(raw, dtype="<f8").reshape(values.shape, order="F")
    if not np.allclose(archived, values, atol=1e-12, rtol=1e-10):
        raise ValueError("R retained draws differ from the saved path")
    report = read(directory / "posterior.json")
    rows = report["results"]["joint"]
    fields = ("mean", "sd", "rhat", "ess_bulk", "ess_tail", "mcse_mean")
    if any(
        r[k] is not None and (type(r[k]) not in (float, int) or not math.isfinite(r[k]))
        for r in rows
        for k in fields
    ):
        raise ValueError("Nonnumeric or nonfinite diagnostic")
    undefined = {k: [r["variable"] for r in rows if r[k] is None] for k in fields}
    if (
        len(names) != receipt["variables"]
        or [r["variable"] for r in rows] != names
        or undefined != receipt["undefined"]
        or any(report[k] != receipt[k] for k in ("R", "posterior"))
        or not np.allclose([r["mean"] for r in rows], archived.mean(axis=(0, 1)), atol=1e-12, rtol=1e-10)
        or not np.allclose(
            [r["sd"] for r in rows], archived.std(axis=(0, 1), ddof=1), atol=1e-12, rtol=1e-10
        )
    ):
        raise ValueError("R variable order, moments or undefined diagnostics differ")
    fresh = None
    if rscript:
        with TemporaryDirectory() as temp:
            local = Path(temp) / "diagnostics"
            generated = worker.deliver(archived, names, local, rscript)
            fresh = {k: generated[k] for k in ("R", "posterior")}
            rebuilt = read(local / "posterior.json")["results"]["joint"]
            for old, new in zip(rows, rebuilt, strict=True):
                for k in fields:
                    a, b = old[k], new[k]
                    if a is None and b is None:
                        continue
                    if (
                        a is None
                        or b is None
                        or not math.isfinite(b)
                        or abs(a - b) > 1e-9 + 1e-8 * abs(a)
                    ):
                        raise ValueError(f"Recomputed {old['variable']}/{k} differs: {a} and {b}")
    return undefined, fresh


def one(work, inputs, *, rscript=None):
    """Audit one complete worker output against the actual archived NPZ input."""
    result = read(work / "result.json")
    task = result["task"]
    if (
        result["status"] != "completed"
        or result["fallback"]
        or not result["audit"]["passed"]
        or result["stopping_reason"] != "output_standard_met"
    ):
        raise ValueError("Expected one originally successful task with no fallback")
    if "campaign" in task:
        import middle_plan
        if task["campaign"] == middle_plan.VERSION:
            from middle_plan import validate
        else:
            from priority_plan import validate

        validate(task, portable=True)
    elif task["model"] not in ("g8", "g128", "logistic", "g64", "logistic_check", "wells_proxy"):
        raise ValueError("Unsupported development model")
    if type(task["replicate"]) is not int or not 1 <= task["replicate"] <= 3:
        raise ValueError("Invalid replicate")
    if inputs.is_dir():
        inputs = inputs / f"{task['model']}-{task['replicate']}.npz"
    digest = sha(inputs)
    if digest != task.get("input_sha256") and not (result["rehearsal"] and "input_sha256" not in task):
        raise ValueError("Input SHA-256 differs from the recorded assignment")
    with np.load(inputs, allow_pickle=False) as source:
        arrays = {k: source[k] for k in source.files}
    if worker.tape_hash({key: arrays[key] for key in worker.TAPE}) != result["tape_sha256"]:
        raise ValueError("Actual random tape differs from the solver receipt")
    with np.load(work / "path.npz", allow_pickle=False) as source:
        path, accept = source["path"], source["accept"]
    n = worker.DISCARD + worker.RETAIN
    if (
        path.shape != arrays["noise"].shape
        or path.shape[:2] != (4, n)
        or path.dtype != np.float64
        or accept.shape != (4, n)
        or accept.dtype != np.bool_
    ):
        raise ValueError("Unexpected path dimensions or dtypes")
    check = worker.audit(task, arrays, path, accept)
    if not check["passed"]:
        raise ValueError(f"Independent path replay failed {check}")
    for key in (
        "checked_transitions",
        "rejected",
        "acceptance_mismatches",
        "rejection_self_transition_mismatches",
    ):
        if check[key] != result["audit"][key]:
            raise ValueError("Replay differs from recorded events")
    diag = read(work / "diagnostics.json")
    window = {"sequential": 1, "w4": 4, "w8": 8, "w16": 16, "w32": 32, "w64": 64}[task["arm"]]
    executor = (
        "sequential" if window == 1 else "online_picard" if task["kernel"] == "rwm" else "quasi_deer"
    )
    segments = worker.segment_summary(accept, diag, executor, window)
    if (
        segments != result["segments"]
        or diag["iterations"] != result["rounds"]
        or result["executor"] != executor
        or result["window"] != window
        or diag["tensor_device"].split(":")[0] != task["device"]
        or diag["tensor_dtype"] != "torch.float64"
    ):
        raise ValueError("Segment, executor or device receipt mismatch")
    values, names = worker.variables(task["model"], arrays, path[:, worker.DISCARD :])
    undefined, rebuilt = verify_r(work / "r-diagnostics", result["delivery"], values, names, rscript)
    jumps = np.diff(path[:, worker.DISCARD - 1 :], axis=1)
    if (
        not math.isclose(float(np.mean(jumps**2)), result["esjd"], rel_tol=1e-12)
        or bool(np.any(jumps != 0, axis=(1, 2)).all()) != result["moved_all_chains"]
        or bool((np.ptp(values[..., 0], axis=0) > 0).all()) != result["primary_nonconstant"]
        or float(accept[:, worker.DISCARD :].mean()) != result["acceptance_rate"]
    ):
        raise ValueError("Movement, acceptance or ESJD receipt mismatch")
    return dict(
        passed=True,
        task_id=task["id"],
        rehearsal=result["rehearsal"],
        audit=check,
        input_sha256=digest,
        path_sha256=sha(work / "path.npz"),
        tape_sha256=result["tape_sha256"],
        undefined=undefined,
        fresh_r=rebuilt,
    )


def completed_attempt(folder, history):
    """Use outer receipt as the commit point, retaining interrupted attempt identities."""
    candidates = []
    for attempt in sorted(folder.glob("attempt-*")):
        if not attempt.is_dir() or not re.fullmatch(r"attempt-\d+", attempt.name):
            raise ValueError("Invalid attempt directory")
        marker = attempt / "receipt.json"
        receipt = read(marker) if marker.exists() else {}
        state = receipt.get("status", "incomplete")
        if state == "completed":
            candidates.append((attempt, receipt))
        else:
            history.append(
                dict(task_id=folder.name, attempt=attempt.name, status=state, error=receipt.get("error"))
            )
            if candidates:
                raise ValueError("Additional attempt after successful completion")
    if len(candidates) != 1:
        raise ValueError(f"Expected one completed attempt, found {len(candidates)}")
    return candidates[0]


def confirm_plan(results):
    """Recover the exact development decision and verify all 24 price checks."""
    tune = plan.tuning()
    if set(results) != {t["id"] for t in tune + plan.checks()}:
        raise ValueError("Task identifiers differ from the 114 planned assignments")

    def check(task):
        result = results[task["id"]]
        saved = result["task"]
        for k, v in task.items():
            # Mac and Windows libm implementations can differ in the last bit of d**(1/3).
            if k == "step_size" and math.isclose(saved[k], v, rel_tol=1e-15):
                continue
            if saved[k] != v:
                raise ValueError(f"Assignment {task['id']} differs in {k}")
        # The replay above used the exact saved step. The selector only needs grid membership.
        return dict(result, task=task)

    locked = plan.select({t["id"]: check(t) for t in tune})
    for t in plan.checks(locked):
        check(t)
    return locked["selected"]


def verify_manifest(root):
    """Hash locally discovered files; never resolve paths supplied by an archive."""
    manifest = read(root / "SHA256.json")
    actual = {
        p.relative_to(root).as_posix(): sha(p)
        for p in root.rglob("*")
        if p.is_file() and p.name not in {".writer", "PAUSE", "SHA256.json"}
    }
    if manifest != actual:
        raise ValueError("Campaign files differ from SHA256.json")
    summary = read(root / "summary.json")
    if (
        summary["identity"] != plan.VERSION
        or summary["status"] != "stopped_for_review"
        or summary["completed"] != 114
        or summary["automatic_release"] is not False
        or any(summary[k] for k in ("formal", "calibration", "ode"))
        or summary["selection_sha256"] != actual["selection.json"]
    ):
        raise ValueError("Unexpected campaign scope or stop state")
    return summary


def verify(root, rehearsal=False, *, rscript=None):
    runs = root / "runs"
    if not runs.is_dir() or root.is_symlink() or any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("Expected a self-contained, link-free return with a runs directory")
    passed, errors, history, results = [], [], [], {}
    technical = rehearsal and (root / "synthetic-only.json").is_file()
    if not rehearsal:
        expected_inputs = {f"{t['model']}-{t['replicate']}.npz" for t in plan.tuning() + plan.checks()}
        inputs = read(root / "inputs.json") if (root / "inputs.json").is_file() else {}
        if set(inputs) != expected_inputs:
            errors.append(
                dict(error="The input manifest differs from the planned models and replicates")
            )
    for folder in sorted(x for x in runs.iterdir() if x.is_dir()):
        try:
            if technical:
                # tests/first_use_v21/rehearse.py has no Windows job or completion receipt.
                attempt = folder / "attempt-001"
                if list(folder.glob("attempt-*")) != [attempt]:
                    raise ValueError("Expected one CPU rehearsal attempt")
                result = read(attempt / "work/result.json")
                if (
                    result["task"] != read(attempt / "task.json")
                    or result["task"]["id"] != folder.name
                    or result["rehearsal"] is not True
                    or "input_sha256" not in result["task"]
                ):
                    raise ValueError("Inconsistent technical rehearsal")
                passed.append(one(attempt / "work", root / "inputs", rscript=rscript))
                continue
            attempt, receipt = completed_attempt(folder, history)
            work = attempt / "work"
            result = read(work / "result.json")
            if (
                receipt["task"] != result["task"]
                or result["task"]["id"] != folder.name
                or result["rehearsal"] is not rehearsal
            ):
                raise ValueError("Task identity or execution scope differs")
            if not rehearsal:
                task = result["task"]
                name = f"{task['model']}-{task['replicate']}.npz"
                if (
                    inputs.get(name) != task["input_sha256"]
                    or read(attempt / "task.json") != task
                    or receipt["exit_code"] != 0
                    or task["model"] == "wells_proxy"
                ):
                    raise ValueError("Assignment or bound input inconsistent with phase-one receipt")
            # Construct paths only from actual local files. Receipt names are never executed.
            files = {
                p.relative_to(attempt).as_posix(): sha(p)
                for p in attempt.rglob("*")
                if p.is_file() and p != attempt / "receipt.json"
            }
            if not files or files != receipt["files"]:
                raise ValueError("Worker asset absent from receipt or checksum mismatch")
            passed.append(one(work, root / "inputs", rscript=rscript))
            results[folder.name] = result
        except Exception as error:
            errors.append(dict(task_id=folder.name, error=f"{type(error).__name__}: {error}"))
    if not passed or (not rehearsal and len(passed) != 114):
        errors.append(dict(error=f"Unexpected number of verified tasks: {len(passed)}"))
    if technical and len(passed) != read(root / "summary.json")["completed"]:
        errors.append(dict(error="Verified rehearsal count differs from its summary"))
    locked = None
    if not rehearsal and not errors:
        try:
            locked = confirm_plan(results)
            summary = verify_manifest(root)
            if locked != summary["selected"] or locked != read(root / "selection.json")["selected"]:
                raise ValueError("Selected coefficients disagree with checked tuning outputs")
        except Exception as error:
            errors.append(dict(error=f"{type(error).__name__}: {error}"))
    return dict(
        passed=not errors,
        rehearsal=rehearsal,
        verified=len(passed),
        errors=errors,
        selected=locked,
        earlier_attempts=history,
        tasks=passed,
        new_sampler_calls=0,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rehearsal", action="store_true")
    parser.add_argument("--rscript", type=Path, help="Rebuild and compare every R diagnostic locally")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    report = verify(args.root, args.rehearsal, rscript=args.rscript)
    worker.save(args.output, report)
    print(json.dumps({k: report[k] for k in ("passed", "verified", "errors")}))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
