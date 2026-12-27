"""Finite pre-freeze v2.1 work queue. This executable cannot dispatch formal rows."""

import argparse
import importlib.metadata
import json
import math
import shutil
import sys
import time
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path

import grid_continue
import grid_return
import grid_snapshot
import phase1 as s
import travel_checks as checks
import travel_deps
import travel_plan as plan
import travel_report
import travel_stop as stop
import travel_store as store
import travel_utf8 as utf8

JST = timezone(timedelta(hours=9))
UNITS = plan.TOTAL + 26
BOUNDARIES = (*plan.BATCH_ENDS, *(plan.TOTAL + i for i in range(4, 25, 4)), UNITS)
FROZEN = 8128


def queue():
    old = plan.remaining()
    # Block by input, using one process per technical triple. Reverse order on alternating inputs.
    tech = [x for x in old if x["phase"] == "cold"]
    tech.sort(
        key=lambda t: (
            t["model"],
            t["replicate"],
            t["arm"] != "sequential",
            (t["backend"] == "inductor") == (t["replicate"] % 2 == 1),
        )
    )
    rows = plan.tasks() + tech + [x for x in old if x["phase"] == "nuts_check"]
    ids = [k for x in rows for k in labels(x)]
    if (
        len(rows) != UNITS
        or len(ids) != len(set(ids))
        or set(ids) != {x["id"] for x in old if x["category"] != "formal"}
        or len(ids) != 2286
    ):
        raise ValueError(
            "Queue does not cover exactly the outstanding nonformal labels"
        )
    return rows


def labels(t):
    if t["phase"] == "cold":
        return [
            t["id"].replace("cold-", p + "-", 1) for p in ("cold", "warm", "profile")
        ]
    return [t["id"]]


def describe():
    tasks = queue()
    return {
        "identity": plan.VERSION,
        "completed_before": 165,
        "remaining_before": 10414,
        "development": 1902,
        "qualification_mh": 310,
        "qualification_nuts": 2,
        "technical": 72,
        "technical_processes": 24,
        "worker_processes": len(tasks),
        "total_new": 2286,
        "mh_batches": len(plan.BATCH_ENDS),
        "batch_ends_worker_counts": BOUNDARIES,
        "first_three": [
            len([t for t in tasks if t.get("batch") == i]) for i in (1, 2, 3)
        ],
        "probe_only": 216,
        "remaining_after_full_success": FROZEN,
        "formal": 0,
        "real_w1": 0,
        "reference": 0,
        "ode": 0,
        "budget_hours": checks.HOURS,
        "minimum_gib": checks.MIN_GIB,
        "automatic_formal_release": False,
    }


def paused(*trees):
    if any((p / "PAUSE").exists() for p in trees):
        raise InterruptedError("PAUSE marker present. Leave marker untouched.")


def daytime(now):
    return 9 <= now.astimezone(JST).hour < 21


def respect_hours(root, trees, day):
    paused(root.parent, root, *trees)
    if day and not daytime(datetime.now(JST)):
        print(
            "Outside 09:00-21:00 JST. Idle until the next operating window.", flush=True
        )
        while not daytime(datetime.now(JST)):
            time.sleep(30)
            paused(root.parent, root, *trees)


def check_budget(balance, free, unpacked):
    # Count all remaining rows, the yet-to-be-packed copy, staging and 20% headroom.
    need = math.ceil((balance["projected_windows_peak_bytes"] + unpacked) / 0.80)
    if free < max(700 * s.GIB, need):
        raise RuntimeError(
            f"Storage review required: {free} available, {max(700 * s.GIB, need)} needed"
        )
    if balance["margin_h"] < 0:
        raise RuntimeError(
            f"Full forecast exceeds allocation: {balance['required_h']:.4f} h"
        )


def require_result(t, r, row):
    if (
        r["task"] != t
        or r["rehearsal"] is not False
        or not 0 < row["worker_seconds"] < math.inf
        or row["exit_code"] != 0
    ):
        raise ValueError("Invalid assignment or timing")
    if (
        t["phase"] == "cold"
        and t["backend"] == "inductor"
        and r["status"] == "unsupported"
    ):
        return
    if r["status"] != "completed":
        raise ValueError("Unsuccessful worker")
    if t["phase"] in ("cold", "nuts_check"):
        return
    if (
        r["fallback"]
        or not 0
        < r["session_seconds"]
        <= r["end_to_end_seconds"]
        <= row["worker_seconds"]
        or r["started_ns"] != row["started_ns"]
        or r["audit_seconds"] < 0
    ):
        raise ValueError("Timing or fallback contract")
    if t["device"] == "cuda" and (
        r["cuda_device"] != "cuda:0" or r["cuda_allocator_fraction"] != 0.8
    ):
        raise ValueError("CUDA placement or allocation guard")
    if t["probe_tape"] and "decision" not in r:
        raise ValueError("Missing strategy decision")
    if t["arm"] == "probe_only":
        if r["main_read_ns"] is not None or "delivery" in r:
            raise ValueError("Forbidden main-chain use")
    else:
        audit = r["audit"]
        if (
            not audit["passed"]
            or audit["acceptance_mismatches"]
            or audit["rejection_self_transition_mismatches"]
            or not 0 <= audit["max_normalized_error"] <= 1
            or audit["checked_transitions"] != 4 * (t["budget"] + 512)
            or not 0 < r["sample_seconds"] <= r["session_seconds"]
        ):
            raise ValueError("Invalid trajectory or incomplete delivery")


def row_summary(t, attempt, r, row, quotes):
    q = [checks.estimate(quotes[k]) for k in labels(t)]
    base = sum(x["base_seconds"] for x in q)
    size = (
        sum((attempt / k).stat().st_size for k in row["files"])
        + (attempt / "receipt.json").stat().st_size
    )
    expected = sum(x["attempt_bytes"] for x in q)
    if t["phase"] == "cold":
        expected = 3 * s.GIB
    if t["phase"] == "nuts_check":
        expected = s.GIB // 4
    actual = row["worker_seconds"]
    return dict(
        id=t["id"],
        labels=labels(t),
        attempt=attempt.name,
        receipt_sha256=s.sha(attempt / "receipt.json"),
        status=r["status"],
        worker_seconds=actual,
        base_seconds=base,
        stress_seconds=sum(x["stress_seconds"] for x in q),
        time_ratio=actual / base,
        time_review=not 0.8 <= actual / base <= 1.25,
        attempt_bytes=size,
        estimated_bytes=expected,
        storage_review=size > 1.1 * expected,
        interrupted=row["prior"],
        peak_job_commit=row["peak_job_commit"],
        sampled_rss_peak=row["sampled_rss_peak"],
        **{
            k: r[k]
            for k in (
                "sample_seconds",
                "session_seconds",
                "end_to_end_seconds",
                "audit_seconds",
                "rounds",
                "acceptance_rate",
                "esjd",
                "memory",
                "segments",
                "audit",
                "decision",
                "moved_all_chains",
                "primary_nonconstant",
            )
            if k in r
        },
        undefined=r.get("delivery", {}).get("undefined", {}),
    )


def extra(t, root, trees, write):
    if t["phase"] == "cold":
        import travel_tech

        path = plan.technical_inputs(root, *trees[:2], t, write=write)
        return travel_tech.bind(t, path), path, "travel_tech.py"
    import travel_nuts

    base = next(
        x
        for x in plan.tasks()
        if x["phase"] == "check"
        and x["model"] == "logistic_check"
        and x["replicate"] == 1
        and x["budget"] == t["budget"]
        and not x["probe_tape"]
    )
    path = plan.prepare_inputs(root, *trees[:2], base, write=False)["inputs"]
    return travel_nuts.bind(t, path), path, "travel_nuts.py"


def independent(t, inputs, work, rscript):
    if t["phase"] == "cold":
        import travel_tech

        return travel_tech.recheck(t, inputs, work, rscript)
    if t["phase"] == "nuts_check":
        import travel_nuts

        return travel_nuts.recheck(t, inputs, work, rscript)
    import travel_worker
    from recheck import verify_r

    item = travel_worker.recheck(t, inputs, work)
    variables = item.pop("variables")
    if variables is not None:
        d = s.read(work / "result.json")["delivery"]
        item["undefined"], item["fresh_r"] = verify_r(
            work / "r-diagnostics", d, *variables, rscript
        )
    return item


def bound_task(folder, t, write):
    # When replaying across OS math libraries, retain the exact archived arithmetic.
    if not write:
        archived = s.read(max((folder / t["id"]).iterdir()) / "task.json")
        for field in ("step_size", "penalty"):
            a, b = archived.get(field), t.get(field)
            if (
                type(a) == float
                and type(b) == float
                and math.isclose(a, b, rel_tol=1e-14)
            ):
                t[field] = a
        if t != archived:
            raise ValueError("Changed task after reconstruction")
    return t


def check_dependency():
    import travel_nuts

    travel_nuts.preflight()


def run_queue(
    root, trees, rscript, historical, identity, *, run, day=False, recovery=None
):
    tasks = queue()
    prices, paid = checks.prices(*historical)
    rows, completed, saved, tech_ref = {}, {}, {}, {}
    pairs = checks.Pairs()
    pairs.historical(trees, historical)
    replay = []
    wells = None
    sealed = (root / "SHA256.json").exists()
    write = run and not sealed
    if not write and grid_return.assets(root) != s.read(root / "SHA256.json"):
        raise ValueError("Changed result tree")
    binding = original = s.digest(identity)
    watch = (*trees, *utf8.originals(root)) if recovery else trees
    balances = checks.balances(prices, paid, {})
    previous = 0
    unpacked = 0
    needed = set()

    def guard():
        respect_hours(root, watch, day)
        grid_continue.check_sources((recovery or identity)["commit"])
        check_budget(balances, shutil.disk_usage(root).free, unpacked)

    if run:
        from job_objects import observe_named_job
    for n, x in enumerate(tasks, 1):
        if run or s.windows_host():
            paused(root.parent, root, *watch)
        issue = write and (not recovery or n >= stop.N)
        if x["phase"] in ("cold", "nuts_check"):
            if run and x["phase"] == "nuts_check":
                check_dependency()
            t, inp, script = extra(x, root, trees, issue)
            files = {"inputs": inp}
        else:
            files = plan.prepare_inputs(root, *trees[:2], x, write=issue)
            t = plan.bind(x, files, **checks.controls(x, saved, wells))
            inp = files["inputs"]
            script = "travel_worker.py"
        needed.update(p for p in files.values() if p is not None)
        t = bound_task(root / "runs", t, issue)
        runner = store.launch if issue else None
        failure = None
        if recovery:
            binding, failure, runner = utf8.dispatch(n, t, recovery, original, issue)
            if failure:
                # Keep all 85 original batch ledgers unchanged. Charge the failed
                # job once, separately from the successful cold/warm/profile timer.
                paid += failure["worker_seconds"]
                unpacked = recovery["prior_bytes"]
            if n >= stop.N:
                balances = checks.balances(prices, paid, completed)
        attempt, row, cached = store.one(
            root,
            t,
            inp,
            rscript,
            binding,
            script,
            runner=runner,
            failure=failure,
            observe=observe_named_job if run else None,
            guard=guard,
        )
        if recovery and n >= stop.N:
            utf8.check_launch(attempt, t, failure)
        work = attempt / "work"
        r = s.read(work / "result.json")
        require_result(t, r, row)
        if x["phase"] == "cold":
            if set(t["phase_ids"].values()) != set(labels(x)):
                raise ValueError("Unexpected technical labels")
            if r["status"] == "completed":
                ref = tech_ref.setdefault(
                    (t["model"], t["replicate"]),
                    (t["input_sha256"], work / "cold/path.npz"),
                )
                if ref[0] != t["input_sha256"]:
                    raise ValueError("Technical pairing mismatch")
                for phase in t["phase_ids"]:
                    s.check_pair(ref[1], work / phase / "path.npz")
        elif x["phase"] != "nuts_check":
            pairs.add(t, r, work)
            if x["phase"] in ("fit", "fit_side", "calibrate"):
                saved[checks.key(t)] = r
            elif x["phase"] == "tune_wells":
                saved[t["id"]] = r
        record = rows[t["id"]] = row_summary(t, attempt, r, row, prices)
        # Attribute a technical triple once in the aggregate time ledger.
        for j, name in enumerate(labels(x)):
            completed[name] = {"worker_seconds": 0 if j else row["worker_seconds"]}
        unpacked += record["attempt_bytes"]
        if not run:
            replay.append(
                {"id": t["id"], "verification": independent(t, inp, work, rscript)}
            )
        print(
            f"{n}/{len(tasks)} {x['id']} " + ("verified" if cached else r["status"]),
            flush=True,
        )
        if n in BOUNDARIES:
            chunk = tasks[previous:n]
            if n <= plan.TOTAL:
                pairs.finish(chunk)
            if n == plan.BATCH_ENDS[4]:
                wells = plan.select_wells(saved)
                store.read_or_commit(root / "wells-selection.json", wells, issue)
            if n == plan.BATCH_ENDS[77]:
                check_lock(root, checks.policy_lock(saved), issue)
            balances = checks.balances(prices, paid, completed)
            batch = {
                "binding": binding,
                "through": n,
                "planned_labels_accounted": len(completed),
                "pairs": pairs.matched,
                "records": [rows[k["id"]] for k in chunk],
                "budget": balances,
            }
            store.read_or_commit(root / f"batch-{n:04d}.json", batch, issue)
            print(
                f"Batch verified through {n}, forecast {balances['required_h']:.3f} h",
                flush=True,
            )
            if wells and wells["review"]:
                raise RuntimeError("Grid requires review: " + repr(wells["review"]))
            previous = n
    if {p for p in (root / "inputs").rglob("*") if p.is_file()} != needed:
        raise ValueError("Unexpected inputs")
    if len(needed) != 198 or pairs.matched != 1512:
        raise ValueError("Missing inputs or incomplete pair coverage")
    if set(completed) != {k for k, t in prices.items() if t["category"] != "formal"}:
        raise ValueError("Unreconciled denominators")
    unsupported = [r["id"] for r in rows.values() if r["status"] == "unsupported"]
    summary = {
        "identity": plan.VERSION,
        "binding": binding,
        "commit": identity["commit"],
        "status": "stopped_for_review",
        "budget": balances,
        "formal_launched": 0,
        "automatic_release": False,
        "planned": 2286,
        "completed": 2286 - 3 * len(unsupported),
        "unsupported": unsupported,
        "technical_unstarted": 2 * len(unsupported),
        "mh_pairs": pairs.matched,
        "time_review": sum(r["time_review"] for r in rows.values()),
        "storage_review": sum(r["storage_review"] for r in rows.values()),
        "interrupted": sum(len(r["interrupted"]) for r in rows.values()),
        "records": list(rows.values()),
    }
    if recovery:
        summary.update(
            identity=utf8.VERSION,
            commit=recovery["commit"],
            original_commit=identity["commit"],
            original_binding=original,
            previous_failure=recovery["failure"],
            authorized_retries=1,
        )
    store.read_or_commit(root / "summary.json", summary, write)
    return summary, replay


def check_lock(root, value, write):
    path = root / "policy-lock.json"
    if not write:
        saved = s.read(path)
        for k, rec in value.items():
            a, b = rec["penalty"], saved[k]["penalty"]
            if (
                isinstance(a, float)
                and isinstance(b, float)
                and math.isclose(a, b, rel_tol=1e-14, abs_tol=1e-15)
            ):
                rec["penalty"] = b
    store.read_or_commit(path, value, write)


def dependencies():
    out = {}
    for pkg in ("pyro-ppl", "triton", "triton-windows"):
        try:
            out[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            out[pkg] = None
    return out


def control_files(root, trees, fresh, day, historical, pyro):
    old = s.read(trees[-1] / "identity.json")["preflight"]
    grid_snapshot.bind_environment(old, fresh, expected_commit=checks.MID_COMMIT)
    code = {f.name: s.sha(f) for f in sorted(s.CODE.glob("*.py"))}
    identity = {
        "version": plan.VERSION,
        "commit": fresh["commit"],
        "preflight": fresh,
        "daytime": day,
        "code": code,
        "extensions": dependencies(),
        "pyro": pyro,
        "sources": [s.sha(p / "SHA256.json") for p in trees],
        "catalog": s.digest(queue()),
    }
    prices, paid = checks.prices(*historical)
    for name, obj in (
        ("identity", identity),
        ("schedule", queue()),
        (
            "forecast",
            {
                "paid_seconds": paid,
                "full": checks.balances(prices, paid, {}),
                "quotes": {
                    k: checks.estimate(v)
                    for k, v in prices.items()
                    if v["category"] != "formal"
                },
            },
        ),
    ):
        store.read_or_commit(root / (name + ".json"), obj, not (root / "runs").exists())
    return identity


def report_text(summary):
    b = summary["budget"]
    return {
        "planned": summary["planned"],
        "completed": summary["completed"],
        "unsupported": len(summary["unsupported"]),
        "not_started": summary["technical_unstarted"],
        "time_review": summary["time_review"],
        "storage_review": summary["storage_review"],
        "paid_h": b["known_seconds"] / 3600,
        "required_h": b["required_h"],
        "budget_h": checks.HOURS,
        "paired": summary["mh_pairs"],
        **(
            {"previous_failure": summary["previous_failure"], "authorized_retries": 1}
            if "previous_failure" in summary
            else {}
        ),
        "formal": 0,
        "automatic_release": False,
    }


def native(root, trees, rscript, *, resume, day, recover=False):
    if (
        not s.windows_host()
        or root != (utf8.OUTPUT if recover else Path(r"D:\PB21\phase2-travel"))
        or (recover and day)
        or any(x.drive.upper() != "D:" or not x.is_absolute() for x in trees)
    ):
        raise RuntimeError("Expected native Windows workstation and D: paths")
    paused(root.parent, root, *trees)
    grid_snapshot.disjoint(root, s.ROOT, *trees)
    exists = root.exists()
    if exists != resume or (
        not exists and root.with_name(root.name + "-private").exists()
    ):
        raise ValueError(
            "Start in a new output directory or explicitly resume the same identity"
        )
    free = shutil.disk_usage(root.parent).free
    if free < (700 if resume else checks.MIN_GIB) * s.GIB:
        raise RuntimeError("Insufficient D: working space")
    sys.path.insert(0, str(s.ROOT / "scripts/windows"))
    from job_objects import Job, observe_named_job

    watch = (*trees, *utf8.originals(root)) if recover else trees
    with Job("Local\\ParallelBayes-v21-workstation"), ExitStack() as locks:
        paused(root.parent, root, *watch)
        fresh = s.preflight(rscript)
        grid_continue.check_sources(fresh["commit"])
        historical = checks.sources(*trees)
        recovery = None
        if recover:
            identity, recovery = utf8.prepare(
                root, trees, fresh, historical, resume, observe_named_job
            )
        locks.enter_context(s.exclusive(root))
        store.prefix(root, [t["id"] for t in queue()], BOUNDARIES)
        if not (root / "storage.json").exists():
            if free < checks.MIN_GIB * s.GIB or (root / "runs").exists():
                raise ValueError("Missing initial free-space proof")
            s.commit(root / "storage.json", {"initial_free_bytes": free})
        if s.read(root / "storage.json")["initial_free_bytes"] < checks.MIN_GIB * s.GIB:
            raise ValueError("Storage not qualified")
        if not recovery:
            pyro = travel_deps.prepare(
                root.parent, allow_download=not (root / "identity.json").exists()
            )
            identity = control_files(root, trees, fresh, day, historical, pyro)
        print(
            s.capture(sys.executable, "-B", str(s.CODE / "cuda_resume.py"), "--probe"),
            flush=True,
        )
        summary, _ = run_queue(
            root,
            trees,
            rscript,
            historical,
            identity,
            run=True,
            day=day,
            recovery=recovery,
        )
        grid_continue.check_sources(fresh["commit"])
        paused(root.parent, root, *watch)
        checks.sources(*trees)
        if recovery and utf8.validate(root, identity, locked=True) != recovery:
            raise ValueError("Prior evidence changed before seal")
        travel_report.render(root, summary, True)
        s.commit(root / "REVIEW.json", report_text(summary))
        s.commit(root / "SHA256.json", grid_return.assets(root))

        def pack_guard():
            paused(root.parent, root, *watch)
            # The remaining forecast also includes formal storage and temporary space.
            if shutil.disk_usage(root).free < (
                summary["budget"]["projected_windows_peak_bytes"] / 0.8
            ):
                raise RuntimeError("Space too low to publish next ZIP part")

        index = store.pack(root, guard=pack_guard)
        print(json.dumps(report_text(summary)))
        print("STOP before freeze. Private archive", json.dumps(index), flush=True)


def replay(root, trees, rscript, report, *, recover=False):
    grid_snapshot.disjoint(root, *trees, report, root.with_name(root.name + "-private"))
    historical = checks.sources(*trees)
    store.prefix(root, [x["id"] for x in queue()], BOUNDARIES)
    identity = s.read(root / "identity.json")
    if (
        identity["version"] != plan.VERSION
        or identity["catalog"] != s.digest(s.read(root / "schedule.json"))
        or identity["sources"] != [s.sha(x / "SHA256.json") for x in trees]
        or identity["commit"] != identity["preflight"]["commit"]
        or s.read(root / "storage.json")["initial_free_bytes"] < checks.MIN_GIB * s.GIB
    ):
        raise ValueError("Invalid replay inputs")
    for saved, expected in zip(s.read(root / "schedule.json"), queue(), strict=True):
        if isinstance(saved.get("step_size"), float) and math.isclose(
            saved["step_size"], expected["step_size"], rel_tol=1e-15
        ):
            expected["step_size"] = saved["step_size"]
        if saved != expected:
            raise ValueError("Changed scheduling or assignment")
    if recover != (root / "recovery.json").exists():
        raise ValueError("Choose replay mode matching the archived identity")
    recovery = utf8.validate(root, identity) if recover else None
    summary, records = run_queue(
        root, trees, rscript, historical, identity, run=False, recovery=recovery
    )
    travel_report.render(root, summary, False)
    if s.read(root / "REVIEW.json") != report_text(summary):
        raise ValueError("Different summary")
    index = store.pack(root, write=False)
    result = {
        "identity": summary["identity"],
        "commit": summary["commit"],
        "verified_processes": len(records),
        "index": index,
        "summary": report_text(summary),
        "tasks": records,
        "new_sampler_calls": 0,
        "automatic_release": False,
    }
    s.commit(report, result)
    print(json.dumps(result["summary"]), flush=True)
    print("Read-only replay OK. No new sampler calls. STOP.", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group(required=True)
    for m in ("plan", "recheck", "run", "status"):
        modes.add_argument("--" + m, action="store_true")
    for field in ("source", "previous", "middle", "output", "report", "rscript"):
        p.add_argument("--" + field, type=Path)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--daytime", action="store_true")
    p.add_argument("--utf8-recovery", action="store_true")
    args = p.parse_args()
    if args.plan:
        print(
            json.dumps(
                utf8.describe(queue()) if args.utf8_recovery else describe(), indent=2
            )
        )
        return
    if args.status:
        print(
            json.dumps(
                travel_report.status(
                    args.output
                    or (
                        utf8.OUTPUT
                        if args.utf8_recovery
                        else Path(r"D:\PB21\phase2-travel")
                    )
                ),
                indent=2,
            )
        )
        return
    trees = args.source, args.previous, args.middle
    if not all((*trees, args.output, args.rscript)) or not args.rscript.is_file():
        p.error("Need the three original trees, output path and Rscript")
    if args.recheck:
        if not args.report or args.resume or args.daytime:
            p.error("Read-only replay requires an external report path")
        replay(
            args.output,
            trees,
            args.rscript.resolve(),
            args.report,
            recover=args.utf8_recovery,
        )
    else:
        native(
            args.output,
            trees,
            args.rscript.resolve(),
            resume=args.resume,
            day=args.daytime,
            recover=args.utf8_recovery,
        )


if __name__ == "__main__":
    try:
        main()
    except InterruptedError as exc:
        print(f"PAUSED: {exc}", flush=True)
        raise SystemExit(3) from None
    except OSError as exc:
        # Only Windows sharing or lock contention. The supervisor caps retries.
        # Any committed failure or incomplete material still fails resume validation.
        if getattr(exc, "winerror", None) in (32, 33):
            print(f"Transient sharing error: {exc}", file=sys.stderr)
            raise SystemExit(75) from None
        raise
