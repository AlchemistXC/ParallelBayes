"""One versioned recovery of the reported d029c38 pre-sampling allocator failure."""

import argparse
import json
import math
import os
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

import grid_continue as grid
import grid_origin
import grid_plan as gp
import grid_return as transport
import grid_snapshot as snap
import phase1 as stage
import plan

VERSION = "prospective-first-use-v2.1/cuda-index-01"
PREVIOUS = "d029c384b3d13f29b89542de9c4c4e018ce4fe25"
REPORT = "00c5815de595cef0bff8572054b3d938c98c28e17e1265be51b50b85db535a10"
PROOFS = ("report-zh.md", "partial-files.json", "tuning-and-qualification.csv", "pairs.json")
WORKER = "scripts/first_use_v21/worker.py"
OLD_WORKER = "7e07c3cf61e2d04ae5ea3248e80aaacf9ba58edf021b771bbb7f260462166323"
OLD_GRID = {
    "grid_continue.py": "1244e0a8678fd8a81fe941bfd752c096b95c2fcad420ab21f07a59466db42036",
    "grid_origin.py": "a11998f2b68a0043bb8085e927c16a532e257f4f3667d3fac4be7e50a3dabe86",
    "grid_plan.py": "a88248217990262ee6aa91a444d1e6b6a6cf24c848837a0c301e31cfe4ec8f6e",
    "grid_recheck.py": "2e20533c2c38a0e5898e0593f1ea6dff87a9a98fcd952b7e8f1f041342ceead4",
    "grid_return.py": "9ab52ee03b9eee0295996c0f883dcf2c19c098f73696c0ba92204005575fb960",
    "grid_snapshot.py": "9af7f97a72ca350bd32769c5fc51f86559b864fa596a428ee7232a9dca3bb6fe",
}
FAILED = "q-g64-cuda-rwm-w64"
ERROR = "ValueError: Expected a torch.device with a specified index or an integer, but got:cuda"
SELECTED = {"gaussian": {"rwm": 2.4, "mala": 1.4}, "logistic": {"rwm": 3.6, "mala": 1.4}}


def inventory():
    tasks = plan.checks()[6:]
    if len(tasks) != 18 or tasks[0]["id"] != FAILED or len({x["id"] for x in tasks}) != 18:
        raise ValueError("Unexpected qualification order")
    return {
        "identity": VERSION,
        "previous_commit": PREVIOUS,
        "reused": 105,
        "failed_attempts": 1,
        "retry": FAILED,
        "unstarted": 17,
        "total_new": 18,
        "total": 123,
        "tasks": tasks,
        "selected": SELECTED,
        "calibration": 0,
        "formal": 0,
        "ode": 0,
        "automatic_release": False,
    }


def evidence(source, review):
    if snap.linked(review) or not review.is_dir():
        raise ValueError("Missing stop review")
    proofs = {}
    for name in PROOFS:
        path = review / name
        if snap.linked(path) or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing stop proof {name}")
        proofs[name] = stage.sha(path)
    if proofs["report-zh.md"] != REPORT:
        raise ValueError("Stop report digest mismatch")
    paths = snap.files(source)
    raw = {k: stage.sha(p) for k, p in paths.items()}
    manifest = json.loads((review / "partial-files.json").read_bytes())
    hashes = Counter(re.findall(r"(?<![a-f0-9])[a-f0-9]{64}(?![a-f0-9])", json.dumps(manifest).lower()))
    if (
        len(raw) != 1500
        or sum(p.stat().st_size for p in paths.values()) != EXPECTED_BYTES
        or Counter(raw.values()) - hashes
    ):
        raise ValueError(
            "Expected all 1,500 stopped files matching the partial inventory and byte count"
        )
    return {"prior": raw, "stop": proofs}


EXPECTED_BYTES = 1249072847


def failure(source, task, binding):
    """This exception is the only failed attempt eligible for a separate repair."""
    attempt = source / "runs" / FAILED / "attempt-001"
    r = stage.read(attempt / "receipt.json")
    result = stage.read(attempt / "work/result.json")
    files = {
        "task.json",
        "launch.json",
        "stdout.log",
        "stderr.log",
        "work/result.json",
        "work/failed.log",
    }
    if (
        task["id"] != FAILED
        or r["binding"] != binding
        or r["task"] != task
        or stage.read(attempt / "task.json") != task
        or r["status"] != "failed"
        or not r["exit_code"]
        or not 0 < r["worker_seconds"] < math.inf
        or set(r["files"]) != files
        or r["files"] != stage.hashes(attempt)
        or result != {"task": task, "rehearsal": False, "status": "failed", "error": ERROR}
    ):
        raise ValueError("Not the documented pre-sampling failure")
    trace = (attempt / "work/failed.log").read_text(encoding="utf-8")
    if "set_per_process_memory_fraction" not in trace or not trace.rstrip().endswith(ERROR):
        raise ValueError("Unrecognized failure traceback")
    return {
        "id": FAILED,
        "attempt": "prior/runs/" + FAILED + "/attempt-001",
        "receipt_sha256": stage.sha(attempt / "receipt.json"),
        "error": ERROR,
        "worker_seconds": r["worker_seconds"],
        "exit_code": r["exit_code"],
        "sampling_started": False,
    }


def identity(fresh, previous, proof):
    env = previous["preflight"]
    if (
        previous["commit"] != PREVIOUS
        or fresh["commit"] in (gp.BASE_COMMIT, PREVIOUS)
        or env["source"][WORKER] != OLD_WORKER
        or fresh["source"][WORKER] != stage.sha(stage.CODE / "worker.py")
    ):
        raise ValueError("Unexpected source version for allocator repair")
    # Exactly one worker source hash may change in the old numerical preflight.
    patched = {**env, "source": {**env["source"], WORKER: fresh["source"][WORKER]}}
    snap.bind_environment(patched, fresh, expected_commit=PREVIOUS)
    return {
        "identity": VERSION,
        "commit": fresh["commit"],
        "preflight": fresh,
        "previous_binding": stage.digest(previous),
        "proof_sha256": stage.digest(proof),
        "plan_sha256": stage.digest(inventory()),
        "controller": {p.name: stage.sha(p) for p in [Path(__file__), *stage.CODE.glob("grid_*.py")]},
    }


def snapshot(root, source, review, fresh):
    snap.disjoint(root, source, review)
    allowed = {
        ".writer",
        "repair.json",
        "plan.json",
        "prior",
        "stop",
        "runs",
        "summary.json",
        "REVIEW.md",
        transport.SEAL,
    }
    if any(p.name not in allowed for p in root.iterdir()):
        raise ValueError("Unexpected files in recovery output")
    snap.files(root)
    if (root / "runs").exists() and not all(
        (root / n).exists() for n in ("repair.json", "plan.json", "prior", "stop")
    ):
        raise ValueError("Missing recovery identity or evidence")
    proof = evidence(source, review)
    key = identity(fresh, stage.read(source / "identity.json"), proof)
    stage.commit(root / "repair.json", key)
    stage.commit(root / "plan.json", inventory())
    snap.copy_tree(root, "prior", source, proof["prior"])
    snap.copy_tree(root, "stop", review, proof["stop"])
    return key


def delivered(root, task, inputs, binding, history):
    from grid_recheck import _delivery

    attempt, r, row = _delivery(root, task, inputs, binding, history)
    files = stage.read(attempt / "receipt.json")["files"]
    if r["stopping_reason"] != "output_standard_met" or any(
        files["work/r-diagnostics/" + n] != r["delivery"]["roundtrip_sha256"]
        for n in ("draws.f64", "draws.f64.roundtrip")
    ):
        raise ValueError("Invalid stopping record or R transport")
    if task["device"] == "cuda" and (
        r.get("cuda_device") != "cuda:0"
        or r.get("cuda_allocator_fraction") != 0.8
        or not 0
        < r["memory"].get("peak_allocated_bytes", 0)
        <= r["memory"].get("peak_reserved_bytes", 0)
    ):
        raise ValueError("Missing CUDA allocator or peak memory evidence")
    return attempt / "work", r, row


def pair(groups, task, result, work):
    key = (task["model"], task["device"], task["kernel"])
    group = groups.setdefault(key, {})
    group[task["arm"]] = (
        (result["task"]["input_sha256"], result["tape_sha256"], result["task"]["step_size"]),
        work / "path.npz",
    )
    if len(group) != 3:
        return 0
    ref, path = group["sequential"]
    for arm in ("w32", "w64"):
        k, p = group[arm]
        if k != ref:
            raise ValueError("Mismatch in qualification input, tape or step")
        stage.check_pair(path, p)
    return 2


def previous(root, key):
    """Regenerate the original decision and all four completed pairs without a dispatcher."""
    src = root / "prior"
    saved = snap.audit_snapshot(src, expected_sources=OLD_GRID)
    binding = stage.digest(saved)
    if binding != key["previous_binding"] or saved["commit"] != PREVIOUS:
        raise ValueError("Prior binding changed")
    grid.prefix(src)
    attempts = list((src / "runs").iterdir())
    if len(attempts) != 16 or any([a.name for a in d.iterdir()] != ["attempt-001"] for d in attempts):
        raise ValueError("Expected 15 successful tasks and the first CUDA failure")
    base = grid_origin.validate(src / "original")
    records = base["records"]
    results = base["results"]
    work = {t["id"]: src / "original/runs" / t["id"] / "attempt-001/work" for t in plan.tuning()}
    extras = {}
    for task in gp.extra():
        name = task["id"]
        work[name], extras[name], row = delivered(src, task, base["inputs"], binding, [])
        records.append(row)
    decision = gp.select(results, extras)
    decision.update(binding=binding, extra_records_sha256=stage.digest(records[90:]))
    if decision != stage.read(src / "selection.json") or decision["selected"] != SELECTED:
        raise ValueError("Recovery must preserve the original eight-point selection")
    results.update(extras)
    checks = gp.checks(decision)
    groups = {}
    pairs = 0
    for task in checks[:6]:
        name = task["id"]
        work[name], results[name], row = delivered(src, task, base["inputs"], binding, [])
        records.append(row)
        pairs += pair(groups, task, results[name], work[name])
    if len(records) != 105 or pairs != 4:
        raise ValueError("Incomplete prior qualifications")
    failed = failure(src, {**checks[6], "input_sha256": base["inputs"]["g64-1.npz"]}, binding)
    return base, decision, checks, failed, work, groups


def prefix(root, tasks):
    folders = root / "runs"
    seen = {p.name for p in folders.iterdir()} if folders.exists() else set()
    if seen != {t["id"] for t in tasks[: len(seen)]}:
        raise ValueError("Missing or unexpected recovery task")
    for i, t in enumerate(tasks[: len(seen)]):
        attempts = sorted((folders / t["id"]).iterdir())
        if any(not d.is_dir() or d.name != f"attempt-{j:03d}" for j, d in enumerate(attempts, 1)):
            raise ValueError("Invalid recovery attempt sequence")
        if (i + 1 < len(seen) or (root / "summary.json").exists()) and (
            not attempts or not (attempts[-1] / "receipt.json").exists()
        ):
            raise ValueError("Missing receipt before later recovery work")
        for attempt in attempts:
            if not (attempt / "receipt.json").exists() and (attempt / "work/result.json").exists():
                raise ValueError("Unsealed worker result requires review")
    if (root / "summary.json").exists() and len(seen) != 18:
        raise ValueError("Missing evidence after closure")


def collect(root, key, *, launch=None):
    base, decision, checks, failed, work, groups = previous(root, key)
    records = base["records"]
    results = base["results"]
    binding = stage.digest(key)
    prefix(root, checks[6:])
    history = []
    pairs = 4
    for task in checks[6:]:
        name = task["id"]
        if launch is not None:
            launch(task, base["inputs"], binding)
        work[name], results[name], row = delivered(root, task, base["inputs"], binding, history)
        records.append(row)
        pairs += pair(groups, task, results[name], work[name])
    if pairs != 16 or len(records) != 123:
        raise ValueError("Incomplete recovery")
    costs = {
        (task["model"], task["device"], task["kernel"], task["arm"]): r["worker_seconds"]
        for task, r in zip(checks, records[99:], strict=True)
    }
    forecast = stage.estimate.forecast(costs)
    paid = sum(r["worker_seconds"] for r in records) + failed["worker_seconds"]
    stress = paid / 3600 + forecast["remaining_hours"]["stress"]
    audits = [x["audit"] for x in results.values()]
    audit = {
        k: sum(a[k] for a in audits)
        for k in (
            "checked_transitions",
            "rejected",
            "acceptance_mismatches",
            "rejection_self_transition_mismatches",
        )
    }
    audit["max_normalized_error"] = max(a["max_normalized_error"] for a in audits)
    summary = {
        "identity": VERSION,
        "binding": binding,
        "commit": key["commit"],
        "previous_commit": PREVIOUS,
        "status": "stopped_for_review",
        "automatic_release": False,
        "remaining_calls": 10456,
        "original_tuning": 90,
        "additional_tuning": 9,
        "tuning": 99,
        "early_qualification": 24,
        "formal": 0,
        "calibration": 0,
        "ode": 0,
        "reused": 105,
        "new_completed": 18,
        "completed": 123,
        "paired_checks": pairs,
        "failed_attempts": [failed],
        "recorded_attempts": 124,
        "attempts_including_incomplete": 124 + len(history),
        "selected": decision["selected"],
        "selection_sha256": stage.sha(root / "prior/selection.json"),
        "audit": audit,
        "forecast": forecast,
        "known_worker_seconds": paid,
        "previous_incomplete_attempts": history,
        "unknown_interruption_cost": bool(history),
        "seconds_by_stage": {
            "original": sum(r["worker_seconds"] for r in records[:90]),
            "additional": sum(r["worker_seconds"] for r in records[90:99]),
            "qualification": sum(costs.values()),
            "initialization_failure": failed["worker_seconds"],
        },
        "required_capacity_hours": stress / 0.8,
        "stress_including_completed_hours": stress,
        "proposed_capacity_hours": 158,
        "within_proposal": None if history else stress <= 158 * 0.8,
        "stalled_price_checks": [
            r["id"] for r in records[99:] if not (r["moved_all_chains"] and r["primary_nonconstant"])
        ],
        "records": records,
    }
    return summary, decision, work


def portable(manifest, read):
    """Close both the stopped campaign and the new 18-task return without extracting the ZIP."""

    def load(name):
        return transport._mapping(read(name))

    key = load("repair.json")
    summary = load("summary.json")
    prior = load("prior/identity.json")
    locked = load("prior/selection.json")
    proof = {
        s: {p[len(s) + 1 :]: h for p, h in manifest.items() if p.startswith(s + "/")}
        for s in ("prior", "stop")
    }
    if (
        key["identity"] != VERSION
        or key["previous_binding"] != stage.digest(prior)
        or prior["commit"] != PREVIOUS
        or locked["selected"] != SELECTED
        or locked["review"]
        or key["proof_sha256"] != stage.digest(proof)
        or proof["stop"]["report-zh.md"] != REPORT
        or load("plan.json") != inventory()
        or key["plan_sha256"] != stage.digest(inventory())
        or "REVIEW.md" not in manifest
        or summary["identity"] != VERSION
        or summary["commit"] != key["commit"]
        or summary["binding"] != stage.digest(key)
        or summary["selection_sha256"] != manifest["prior/selection.json"]
        or summary["selected"] != SELECTED
        or summary["status"] != "stopped_for_review"
        or summary["automatic_release"] is not False
        or summary["recorded_attempts"] != 124
        or any(
            summary[k] != v for k, v in {**transport.TOTALS, "new_completed": 18, "reused": 105}.items()
        )
    ):
        raise ValueError("Invalid CUDA recovery return")
    receipts = {p for p in manifest if p.endswith("/receipt.json")}
    initial = load("prior/original/selection.json")["binding"]
    jobs = plan.tuning() + gp.extra() + plan.checks()
    for i, (t, r) in enumerate(zip(jobs, summary["records"], strict=True)):
        base, binding = (
            ("prior/original/", initial)
            if i < 90
            else ("prior/", key["previous_binding"])
            if i < 105
            else ("", summary["binding"])
        )
        prefix = base + "runs/" + t["id"] + "/" + r["attempt"] + "/"
        marker = prefix + "receipt.json"
        receipt = load(marker)
        path = f"prior/original/inputs/{t['model']}-{t['replicate']}.npz"
        if (
            r["id"] != t["id"]
            or marker not in receipts
            or manifest[marker] != r["receipt_sha256"]
            or receipt["binding"] != binding
            or receipt["status"] != "completed"
            or receipt["exit_code"] != 0
            or receipt["task"]["id"] != r["id"]
            or receipt["task"]["input_sha256"] != manifest[path]
            or set(receipt["files"]) != grid_origin.FILES
            or any(manifest.get(prefix + f) != h for f, h in receipt["files"].items())
        ):
            raise ValueError("Unverified recovery receipt: " + marker)
        receipts.remove(marker)
    marker = f"prior/runs/{FAILED}/attempt-001/receipt.json"
    (failure_row,) = summary["failed_attempts"]
    failed = load(marker)
    if (
        receipts != {marker}
        or manifest[marker] != failure_row["receipt_sha256"]
        or failed["status"] != "failed"
        or failed["binding"] != key["previous_binding"]
        or failed["worker_seconds"] != failure_row["worker_seconds"]
        or failure_row["error"] != ERROR
        or failed["task"]
        != load("runs/" + FAILED + "/" + summary["records"][105]["attempt"] + "/task.json")
    ):
        raise ValueError("Missing failure evidence or different retry")
    return summary


def recover(root, source, review, fresh, rscript, *, runner=stage.launch, guard=None):
    grid.check_stop(root, source)
    snap.disjoint(root, source, review)
    if (root / transport.SEAL).exists():
        result = transport.verify_manifest(root)
        if stage.read(root / "repair.json") != identity(
            fresh, stage.read(source / "identity.json"), evidence(source, review)
        ):
            raise ValueError("Completed return belongs to a different environment")
        return result
    key = snapshot(root, source, review, fresh)
    count = 0

    def launch(task, inputs, binding):
        nonlocal count
        grid.check_stop(root, source)
        if guard is not None:
            guard()
        file = root / "prior/original/inputs" / f"{task['model']}-{task['replicate']}.npz"
        if stage.sha(file) != inputs[file.name]:
            raise ValueError("Changed input")
        job = {**task, "input_sha256": inputs[file.name]}
        if not count:
            if job != stage.read(root / "prior/runs" / FAILED / "attempt-001/task.json"):
                raise ValueError("Retry assignment changed")
            print("Verified 105 prior completions, 4 pairs and one pre-sampling failure.", flush=True)
        _, _, cached = stage.resume_or_run(root, job, file, rscript, binding, runner)
        count += 1
        print(f"{count:02}/18 {task['id']} " + ("verified" if cached else "completed"), flush=True)

    result, decision, _ = collect(root, key, launch=launch)
    grid.check_stop(root, source)
    if guard is not None:
        guard()
    if snapshot(root, source, review, fresh) != key:
        raise ValueError("Recovery evidence changed")
    stage.commit(root / "summary.json", result)
    report = root / "REVIEW.md"
    body = (
        grid.review(result, decision)
        + "\n## CUDA initialization recovery\n\n105 tasks reused and 18 completed under the repair. "
        "The 123 completed tasks and one failed attempt have 124 receipts. "
        f"The initial allocator failure took {result['failed_attempts'][0]['worker_seconds']:.3f} s. "
        "Known total time includes this cost. The 24 unit prices use successful workers only.\n"
    ).encode()
    if not report.exists():
        with report.open("xb") as stream:
            stream.write(body)
    if report.read_bytes() != body:
        raise ValueError("Review changed")
    stage.commit(root / transport.SEAL, transport.assets(root))
    return transport.verify_manifest(root)


def replay(root, rscript):
    from recheck import one

    closed = transport.verify_manifest(root)
    key = stage.read(root / "repair.json")
    if key != identity(
        key["preflight"],
        stage.read(root / "prior/identity.json"),
        evidence(root / "prior", root / "stop"),
    ):
        raise ValueError("Different repair or source files")
    expected, _, work = collect(root, key)

    # Repricing can differ by a final bit across math libraries.
    def agree(a, b):
        if isinstance(a, dict) and isinstance(b, dict):
            return a.keys() == b.keys() and all(agree(a[k], b[k]) for k in a)
        if isinstance(a, list) and isinstance(b, list):
            return len(a) == len(b) and all(agree(x, y) for x, y in zip(a, b))
        if isinstance(a, float) and isinstance(b, float):
            return math.isclose(a, b, rel_tol=1e-12)
        return a == b

    if not agree(expected, closed):
        raise ValueError("Reconstructed recovery summary differs")
    items = []
    for name, folder in work.items():
        item = one(folder, root / "prior/original/inputs", rscript=rscript)
        if (
            not item["passed"]
            or item["task_id"] != name
            or item["audit"]["checked_transitions"] != 6144
        ):
            raise ValueError("Replay mismatch: " + name)
        items.append(item)
    return {
        "passed": True,
        "verified": len(items),
        "paired_checks": 16,
        "failed_attempts": closed["failed_attempts"],
        "new_sampler_calls": 0,
        "commit": key["commit"],
        "manifest_sha256": stage.sha(root / transport.SEAL),
        "tasks": items,
    }


def probe():
    """Exercise the actual worker's allocator code in a disposable process."""
    import torch
    import worker

    d = worker.configure_cuda()
    torch.cuda.reset_peak_memory_stats(d)
    v = torch.tensor([2.0, 3.0], device=d, dtype=torch.float64)
    torch.cuda.synchronize(d)
    if v.device != d or float(v @ v) != 13.0 or torch.cuda.max_memory_allocated(d) <= 0:
        raise RuntimeError("CUDA allocator smoke test failed")
    print(
        json.dumps(
            {
                "device": str(d),
                "fraction": torch.cuda.get_per_process_memory_fraction(d),
                "allocator_probe": True,
                "sampler_calls": 0,
            }
        )
    )


def native(root, source, review, rscript):
    if not stage.windows_host():
        raise RuntimeError("Use native Windows 11 x64")
    for p in (root, source, review):
        if not p.is_absolute() or str(p).startswith("\\\\") or snap.linked(p):
            raise ValueError("Use absolute local SSD paths")
    snap.disjoint(root, source, review, stage.ROOT)
    grid.check_stop(root, source)
    if root.exists():
        snap.files(root)
    sys.path.insert(0, str(stage.ROOT / "scripts/windows"))
    from job_objects import Job

    with Job("Local\\ParallelBayes-v21-workstation"), stage.exclusive(root):
        if shutil.disk_usage(root).free < 8 * stage.GIB:
            raise RuntimeError("Provide 8 GiB free space")
        stage.estimate.sources()
        fresh = stage.preflight(rscript)

        def guard():
            grid.check_sources(fresh["commit"])

        guard()
        print(stage.capture(sys.executable, "-B", str(Path(__file__).resolve()), "--probe"), flush=True)
        result = recover(root, source, review, fresh, rscript, guard=guard)
        print(
            json.dumps(
                {
                    k: result[k]
                    for k in (
                        "status",
                        "completed",
                        "new_completed",
                        "paired_checks",
                        "required_capacity_hours",
                        "automatic_release",
                    )
                }
            )
        )
        print("Manifest SHA256", stage.sha(root / transport.SEAL))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    for name in ("plan", "run", "probe", "recheck"):
        mode.add_argument("--" + name, action="store_true")
    for name in ("output", "original", "boundary", "rscript", "report"):
        p.add_argument("--" + name, type=Path)
    args = p.parse_args()
    if args.plan:
        stage.estimate.sources()
        print(json.dumps(inventory(), indent=2))
    elif args.probe:
        if not stage.windows_host():
            p.error("Use native Windows")
        probe()
    elif args.recheck:
        if not all((args.output, args.rscript, args.report)) or os.path.lexists(args.report):
            p.error("Provide --output, --rscript and a fresh --report")
        snap.disjoint(args.output, args.report, args.rscript)
        if not args.rscript.is_file():
            p.error("Provide a trusted local Rscript")
        report = replay(args.output, args.rscript)
        stage.commit(args.report, report)
        print(json.dumps({k: v for k, v in report.items() if k != "tasks"}))
    else:
        if not all((args.output, args.rscript, args.original, args.boundary)):
            p.error("Provide --output, --rscript, --original and --boundary")
        try:
            native(args.output, args.original, args.boundary, args.rscript.resolve())
        except InterruptedError as exc:
            print(f"PAUSED: {exc}")
            raise SystemExit(3) from None


if __name__ == "__main__":
    main()
