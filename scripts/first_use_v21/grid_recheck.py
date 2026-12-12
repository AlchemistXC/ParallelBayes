"""Read-only replay of the closed 90 + 9 + 24 grid return against its actual arrays."""

import argparse
import json
import math
import os
from pathlib import Path

import grid_origin
import grid_plan as gp
import grid_return
import grid_snapshot
import phase1 as stage
import plan
import recheck


def _delivery(root, task, inputs, binding, history):
    """Verify one new attempt, retaining earlier unsealed interruptions."""
    folder = root / "runs" / task["id"]
    attempt, receipt = recheck.completed_attempt(folder, history)
    paths = sorted(folder.iterdir())
    if paths[-1] != attempt or any(
        p.name != f"attempt-{i:03d}" or (p != attempt and (p / "receipt.json").exists())
        for i, p in enumerate(paths, 1)
    ):
        raise ValueError(f"Invalid attempt history for {task['id']}")
    saved = stage.read(attempt / "task.json")
    expected = {**task, "input_sha256": inputs[f"{task['model']}-{task['replicate']}.npz"]}
    # Preserve the exact Windows step for the path replay. Libm can differ by an ulp.
    if math.isclose(saved["step_size"], expected["step_size"], rel_tol=1e-15):
        expected["step_size"] = saved["step_size"]
    if (
        saved != expected
        or receipt["task"] != expected
        or receipt["binding"] != binding
        or receipt["exit_code"] != 0
        or not 0 < receipt["worker_seconds"] < math.inf
        or set(receipt["files"]) != grid_origin.FILES
        or receipt["files"] != stage.hashes(attempt)
    ):
        raise ValueError(f"Receipt, files or input differ for {task['id']}")
    result = stage.read(attempt / "work/result.json")
    stage.require_valid(saved, result)
    if result["audit"]["oracle"] != "independent_numpy":
        raise ValueError("Unexpected path reference")
    return attempt, result, grid_origin.record(attempt, receipt, result)


def _compare_pairs(groups):
    if len(groups) != 8:
        raise ValueError("Expected eight qualification blocks")
    checked = 0
    for arms in groups.values():
        if set(arms) != set(plan.ARMS):
            raise ValueError("Incomplete qualification block")
        reference, path = arms["sequential"]
        for arm in ("w32", "w64"):
            candidate, other = arms[arm]
            if reference != candidate:
                raise ValueError("Qualification input, tape or step differs")
            stage.check_pair(path, other)
            checked += 1
    return checked


def verify(root, *, rscript=None):
    summary = grid_return.verify_manifest(root)
    identity = grid_snapshot.audit_snapshot(root)
    binding = stage.digest(identity)
    original = root / "original"
    old = grid_origin.validate(original)
    inputs = original / "inputs"
    expected_ids = {t["id"] for t in gp.inventory()["tasks"]}
    if {p.name for p in (root / "runs").iterdir()} != expected_ids:
        raise ValueError("Expected exactly nine additions and 24 cost checks")
    records, history, work = list(old["records"]), [], {}
    for task in plan.tuning():
        work[task["id"]] = original / "runs" / task["id"] / "attempt-001/work"

    def collect(task):
        attempt, result, record = _delivery(root, task, old["inputs"], binding, history)
        work[task["id"]] = attempt / "work"
        records.append(record)
        return result

    extra = {t["id"]: collect(t) for t in gp.extra()}
    locked = gp.select(old["results"], extra)
    locked.update(binding=binding, extra_records_sha256=stage.digest(records[90:]))
    if stage.read(root / "selection.json") != locked:
        raise ValueError("Supplemental selection differs from the 99 tuning results")

    groups, costs = {}, {}
    for t in gp.checks(locked):
        result = collect(t)
        group = t["model"], t["device"], t["kernel"]
        key = (result["task"]["input_sha256"], result["tape_sha256"], result["task"]["step_size"])
        groups.setdefault(group, {})[t["arm"]] = key, work[t["id"]] / "path.npz"
        costs[(*group, t["arm"])] = records[-1]["worker_seconds"]
    pairs = _compare_pairs(groups)
    prior = [f"runs/{r['task_id']}/{r['attempt']}" for r in history]
    forecast = stage.estimate.forecast(costs)
    if (
        summary["commit"] != identity["commit"]
        or summary["original_binding"] != old["binding"]
        or summary["original_commit"] != gp.BASE_COMMIT
        or summary["binding"] != binding
        or summary["selected"] != locked["selected"]
        or summary["records"] != records
        or summary["paired_checks"] != pairs
        or sorted(summary["previous_incomplete_attempts"]) != sorted(prior)
        or not math.isclose(
            summary["known_worker_seconds"], sum(r["worker_seconds"] for r in records), rel_tol=1e-12
        )
        or summary["forecast"]["review_count"] != forecast["review_count"]
        or any(
            not math.isclose(summary["forecast"]["remaining_hours"][k], v, rel_tol=1e-12)
            for k, v in forecast["remaining_hours"].items()
        )
    ):
        raise ValueError("Recomputed summary differs from the native return")

    tasks = []
    for name, directory in work.items():
        item = recheck.one(directory, inputs, rscript=rscript)
        if (
            item["task_id"] != name
            or not item["passed"]
            or item["audit"]["checked_transitions"] != 6144
        ):
            raise ValueError(f"Invalid numerical replay for {name}")
        tasks.append(item)
    if len(tasks) != 123 or pairs != 16:
        raise ValueError("Incomplete replay")
    return {
        "passed": True,
        "identity": gp.VERSION,
        "commit": identity["commit"],
        "verified": len(tasks),
        "paired_checks": pairs,
        "selected": locked["selected"],
        "earlier_attempts": history,
        "tasks": tasks,
        "new_sampler_calls": 0,
        "rebuilt_r": rscript is not None,
        "manifest_sha256": stage.sha(root / "SHA256.json"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--rscript", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if os.path.lexists(args.output) or args.output.resolve().is_relative_to(args.root.resolve()):
        parser.error("Use a fresh report path outside the return tree")
    if not args.rscript.is_file() or args.rscript.resolve().is_relative_to(args.root.resolve()):
        parser.error("Supply a trusted local Rscript outside the return tree")
    try:
        report = verify(args.root, rscript=args.rscript.resolve())
    except Exception as exc:  # noqa: BLE001 - retain the failure and exit nonzero
        report = {"passed": False, "error": f"{type(exc).__name__}: {exc}", "new_sampler_calls": 0}
    with args.output.open("x", encoding="utf8") as out:
        json.dump(report, out, allow_nan=False)
    print(json.dumps({k: v for k, v in report.items() if k != "tasks"}))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
