"""Finite native continuation after the b938609 logistic/RWM grid pause."""

import argparse
import json
import math
import shutil
import sys
import uuid
from pathlib import Path

import grid_origin
import grid_plan as gp
import grid_return
import grid_snapshot
import phase1 as old

BRANCH = "codex/first-use-v21-windows"


def prefix(root):
    """Never infer permission to recreate missing earlier work from a later receipt."""
    ordered = [t["id"] for t in gp.inventory()["tasks"]]
    runs = root / "runs"
    if not runs.exists():
        if any((root / name).exists() for name in ("selection.json", "summary.json", "SHA256.json")):
            raise ValueError("Missing continuation run tree")
        return
    seen = {d.name for d in runs.iterdir()}
    if seen != set(ordered[: len(seen)]):
        raise ValueError("Unknown continuation task or gap in task history")
    locked = (root / "selection.json").is_file()
    closed = (root / "summary.json").is_file()
    if (locked and len(seen) < 9) or (len(seen) > 9 and not locked) or (closed and len(seen) != 33):
        raise ValueError("Missing tasks or grid decision")
    for i, name in enumerate(ordered[: len(seen)]):
        attempts = sorted((runs / name).iterdir())
        if any(not p.is_dir() or p.name != f"attempt-{j:03d}" for j, p in enumerate(attempts, 1)):
            raise ValueError("Incomplete attempt numbering")
        required = closed or i < len(seen) - 1 or (locked and i < 9)
        if required and (not attempts or not (attempts[-1] / "receipt.json").is_file()):
            raise ValueError("Unsealed attempt before a later decision or receipt")


def check_stop(root, original):
    if (root / "PAUSE").exists() or (original / "PAUSE").exists():
        raise InterruptedError("Pause requested at a task boundary")


def check_sources(expected):
    if (
        old.capture("git", "rev-parse", "HEAD") != expected
        or old.capture("git", "branch", "--show-current") != BRANCH
        or old.capture("git", "status", "--porcelain", "--untracked-files=all")
    ):
        raise ValueError("A clean, unchanged Windows continuation checkout is required")


def execute(root, original, identity, base, rscript, *, runner=old.launch, guard=None):
    """Use the old single-attempt runner only on the 33 explicitly scheduled labels."""
    prefix(root)
    binding = old.digest(identity)
    inputs = root / "original/inputs"
    records = list(base["records"])
    if len(records) != 90:
        raise ValueError("The paused 90-task campaign has not been verified")
    results = dict(base["results"])
    costs, groups = {}, {}
    checked = 0

    def run(job):
        check_stop(root, original)
        if guard is not None:
            guard()
        name = f"{job['model']}-{job['replicate']}.npz"
        task = dict(job, input_sha256=base["inputs"][name])
        file = inputs / name
        if old.sha(file) != task["input_sha256"]:
            raise ValueError("Saved random input changed before task")
        row, result, cached = old.resume_or_run(root, task, file, rscript, binding, runner)
        folder = root / "runs" / task["id"]
        attempt = max(folder.glob("attempt-*"))
        if (
            row["exit_code"] != 0
            or not 0 < row["worker_seconds"] < math.inf
            or old.read(attempt / "task.json") != task
            or result["stopping_reason"] != "output_standard_met"
            or result["audit"]["oracle"] != "independent_numpy"
            or set(row["files"]) != grid_origin.FILES
            or row["files"]["work/r-diagnostics/draws.f64"] != result["delivery"]["roundtrip_sha256"]
            or row["files"]["work/r-diagnostics/draws.f64.roundtrip"]
            != result["delivery"]["roundtrip_sha256"]
        ):
            raise ValueError("Unexpected worker evidence: " + task["id"])
        records.append(grid_origin.record(attempt, row, result))
        results[task["id"]] = result
        print(
            f"{len(records) - 90:02}/33 {task['id']} " + ("verified" if cached else "completed"),
            flush=True,
        )
        return result, attempt / "work/path.npz"

    additions = {t["id"]: run(t)[0] for t in gp.extra()}
    decision = gp.select(base["results"], additions)
    decision.update(binding=binding, extra_records_sha256=old.digest(records[90:]))
    old.commit(root / "selection.json", decision)
    if decision["review"]:
        raise RuntimeError("STOP after 9 additions: " + " | ".join(decision["review"]))

    # Lock before the first cost observation. No timing is passed to the selector.
    for task in gp.checks(decision):
        result, path = run(task)
        group = task["model"], task["device"], task["kernel"]
        arm = task["arm"]
        costs[(*group, arm)] = records[-1]["worker_seconds"]
        same = (result["task"]["input_sha256"], result["tape_sha256"], result["task"]["step_size"])
        triple = groups.setdefault(group, {})
        triple[arm] = (same, path)
        if len(triple) == 3:
            key, seq = triple["sequential"]
            for w in ("w32", "w64"):
                current, candidate = triple[w]
                if key != current:
                    raise ValueError("Qualification tape, input or step mismatch")
                old.check_pair(seq, candidate)
                checked += 1
    if len(groups) != 8 or checked != 16 or len(records) != 123:
        raise ValueError("Incomplete continuation")
    check_stop(root, original)
    forecast = old.estimate.forecast(costs)
    prior = sorted(
        p.relative_to(root).as_posix()
        for p in (root / "runs").glob("*/attempt-*")
        if not (p / "receipt.json").exists()
    )
    paid = sum(r["worker_seconds"] for r in records)
    stress = paid / 3600 + forecast["remaining_hours"]["stress"]
    audits = [r["audit"] for r in results.values()]
    return {
        "identity": gp.VERSION,
        "binding": binding,
        "status": "stopped_for_review",
        "original_commit": gp.BASE_COMMIT,
        "commit": identity["commit"],
        "original_binding": base["binding"],
        "completed": 123,
        "new_completed": 33,
        "original_tuning": 90,
        "additional_tuning": 9,
        "tuning": 99,
        "early_qualification": 24,
        "paired_checks": checked,
        "automatic_release": False,
        "formal": 0,
        "calibration": 0,
        "ode": 0,
        "remaining_calls": 10456,
        "planned_total": 10579,
        "selection_sha256": old.sha(root / "selection.json"),
        "selected": decision["selected"],
        "previous_incomplete_attempts": prior,
        "known_worker_seconds": paid,
        "unknown_interruption_cost": bool(prior),
        "seconds_by_stage": {
            "original": sum(r["worker_seconds"] for r in records[:90]),
            "additional": sum(r["worker_seconds"] for r in records[90:99]),
            "qualification": sum(r["worker_seconds"] for r in records[99:]),
        },
        "completed_attempt_bytes": sum(r["attempt_bytes"] for r in records),
        "input_bytes": sum(p.stat().st_size for p in inputs.glob("*.npz")),
        "audit": {
            "checked_transitions": sum(a["checked_transitions"] for a in audits),
            "rejected": sum(a["rejected"] for a in audits),
            "acceptance_mismatches": sum(a["acceptance_mismatches"] for a in audits),
            "rejection_self_transition_mismatches": sum(
                a["rejection_self_transition_mismatches"] for a in audits
            ),
            "max_normalized_error": max(a["max_normalized_error"] for a in audits),
        },
        "forecast": forecast,
        "proposed_capacity_hours": 158,
        "within_proposal": None if prior else stress <= 158 * 0.8,
        "stress_including_completed_hours": stress,
        "required_capacity_hours": stress / 0.8,
        "storage_review": "pending staging, transfer and archive peaks",
        "stalled_price_checks": [
            r["id"] for r in records[99:] if not (r["moved_all_chains"] and r["primary_nonconstant"])
        ],
        "records": records,
    }


def review(report, decision):
    times = report["seconds_by_stage"]
    header = [
        "# Native Windows v2.1 grid continuation",
        "",
        "Stopped for review. Preserved 90 tuning tasks, completed 9 additions and 24 cost checks.",
        "All 16 paired path checks passed. No calibration, ODE or formal calls. 10,456 calls remain on hold.",
        "",
        f"Original workers took {times['original']:.2f} s, additions {times['additional']:.2f} s and qualification {times['qualification']:.2f} s.",
        f"Selected logistic RWM coefficient {report['selected']['logistic']['rwm']}.",
        "",
        "Each input column gives ESJD and the retained acceptance rate for that four-chain input.",
        "",
        "| Coefficient | Input 1 | Input 2 | Input 3 | Mean ESJD | Mean acceptance | Eligible |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    by_id = {r["id"]: r for r in report["records"]}
    for row in decision["grid"]["logistic"]["rwm"]:
        c = row["coefficient"]
        ids = [
            t["id"]
            for t in old.tuning() + gp.extra()
            if t["model"] == "logistic" and t["kernel"] == "rwm" and t["coefficient"] == c
        ]
        group = [by_id[name] for name in ids]
        detail = " | ".join(f"{r['esjd']:.8f} ({r['acceptance']:.2%})" for r in group)
        accepted = sum(r["acceptance"] for r in group) / len(group)
        header.append(f"| {c} | {detail} | {row['score']:.8f} | {accepted:.2%} | {row['eligible']} |")
    # Reuse only the resource and per-cell table from the original report.
    report_text = old.review_text(report)
    return "\n".join(header) + "\n\n" + report_text[report_text.index("Known worker time") :]


def finish(root, report):
    """Seal once, after checking that earlier files still match their receipts."""
    old.commit(root / "summary.json", report)
    dest = root / "REVIEW.md"
    body = review(report, old.read(root / "selection.json")).encode()
    if dest.exists():
        if dest.read_bytes() != body:
            raise ValueError("Changed review file")
    else:
        temp = root / (uuid.uuid4().hex + ".tmp")
        temp.write_bytes(body)
        temp.replace(dest)
    old.commit(root / "SHA256.json", grid_return.assets(root))
    return grid_return.verify_manifest(root)


def continue_stage(root, original, boundary, fresh, rscript, *, runner=old.launch, guard=None):
    """Entry under the native process lock. The injected runner is for fixture tests only."""
    grid_snapshot.disjoint(root, original, boundary)
    check_stop(root, original)
    existing = grid_snapshot.files(root)
    allowed = {
        ".writer",
        "PAUSE",
        "original",
        "boundary",
        "identity.json",
        "plan.json",
        "runs",
        "selection.json",
        "summary.json",
        "REVIEW.md",
        grid_return.SEAL,
    }
    if any(p.name not in allowed for p in root.iterdir()):
        raise ValueError("Unrecognized files in continuation directory")
    sealed = root / grid_return.SEAL
    if sealed.exists():
        report = grid_return.verify_manifest(root)
        saved = grid_snapshot.audit_snapshot(root)
        if saved["preflight"] != fresh or saved["evidence_sha256"] != old.digest(
            grid_snapshot.checked_hashes(original, boundary)
        ):
            raise ValueError("Completed evidence belongs to a different source or environment")
        return report
    if (root / "runs").exists() and not all(
        (root / name).exists() for name in ("identity.json", "plan.json", "original", "boundary")
    ):
        raise ValueError("Incomplete continuation identity")
    if not (root / "identity.json").exists() and any(name != ".writer" for name in existing):
        raise ValueError("Use a fresh, dedicated continuation directory")
    identity = grid_snapshot.capture(root, original, boundary, fresh)
    base = grid_origin.validate(root / "original")
    print("Validated 90 original tasks and the reported logistic/RWM pause.", flush=True)
    report = execute(root, original, identity, base, rscript, runner=runner, guard=guard)
    if guard is not None:
        guard()
    grid_snapshot.audit_snapshot(root)
    if old.digest(grid_snapshot.checked_hashes(original, boundary)) != identity["evidence_sha256"]:
        raise ValueError("The Windows source changed during execution")
    check_stop(root, original)
    return finish(root, report)


def native(root, original, boundary, rscript):
    if not old.windows_host():
        raise RuntimeError("Use native Windows 11 x64")
    sys.path.insert(0, str(old.ROOT / "scripts/windows"))
    from job_objects import Job

    for p in (root, original, boundary):
        if not p.is_absolute() or str(p).startswith("\\\\") or grid_snapshot.linked(p):
            raise ValueError("Provide dedicated local SSD directories")
    grid_snapshot.disjoint(root, original, boundary)
    grid_snapshot.disjoint(root, old.ROOT)
    if original.parent.name.lower() == "output":
        grid_snapshot.disjoint(root, original.parent.parent)
    check_stop(root, original)
    if root.exists():
        grid_snapshot.files(root)
    with Job("Local\\ParallelBayes-v21-workstation"), old.exclusive(root):
        if shutil.disk_usage(root).free < 8 * old.GIB:
            raise RuntimeError("At least 8 GiB free space required")
        old.estimate.sources()
        env = old.preflight(rscript)

        def guard():
            check_sources(env["commit"])

        guard()
        report = continue_stage(root, original, boundary, env, rscript, guard=guard)
        print(
            json.dumps(
                {
                    "status": report["status"],
                    "completed": report["completed"],
                    "new_completed": report["new_completed"],
                    "selected": report["selected"],
                    "paired_checks": report["paired_checks"],
                    "remaining": report["forecast"]["remaining_hours"],
                    "review_count": report["forecast"]["review_count"],
                    "automatic_release": False,
                    "manifest_sha256": old.sha(root / grid_return.SEAL),
                },
                allow_nan=False,
            )
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--run", action="store_true")
    for arg in ("original", "boundary", "output", "rscript"):
        p.add_argument("--" + arg, type=Path)
    args = p.parse_args()
    if args.plan:
        old.estimate.sources()
        print(json.dumps(gp.inventory(), indent=2, allow_nan=False))
        return
    if not all((args.original, args.boundary, args.output, args.rscript)):
        p.error("Supply --original, --boundary, --output and --rscript")
    try:
        native(args.output, args.original, args.boundary, args.rscript.resolve())
    except InterruptedError as exc:
        print(f"PAUSED: {exc}. No automatic restart.")
        raise SystemExit(3) from None


if __name__ == "__main__":
    main()
