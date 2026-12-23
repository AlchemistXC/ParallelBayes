"""Rebuild qualification evidence and cost locks. No worker or dispatcher imports."""

import math
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

import full_capacity as cap
import grid_snapshot
import inventory
import middle
import phase1 as stage
import policy
import priority
import stage1_review as ledger
import travel_plan as plan

MID_COMMIT = "f8ba82b231613186cbe23e6f95d188be999a95b3"
MID_SEAL = "8f159405e12005f96e4d616a27c4bd10a42ad84fe6b32b22a51ce5ee20633c81"
MID_SUMMARY = "8db378582dfde7fba779bc151ebc9db94558e757b7a6a47df14a9d8e8401686a"
HOURS = 418.59
MIN_GIB = 1028


def sources(first, prior, mid):
    """Recompute each accounting boundary, not just its status line."""
    grid_snapshot.disjoint(first, prior, mid)
    campaign = middle.Middle(prior)
    a, b = campaign.evidence(first)
    if (
        stage.sha(mid / "SHA256.json") != MID_SEAL
        or stage.sha(mid / "summary.json") != MID_SUMMARY
    ):
        raise ValueError("Unexpected middle16 source")
    c = priority.verify_tree(mid, middle.plan)
    if (
        c["commit"] != MID_COMMIT
        or c["incomplete_attempts"]
        or c != priority.collect(mid, first, campaign=campaign)
        or c["remaining"] != 10414
        or c["completed_total"] != 165
    ):
        raise ValueError("Historical evidence or ledger changed")
    return a, b, c


def prices(a, b, c):
    measured = {tuple(r["cell"]): r["measured_seconds"] for r in a["forecast"]["cells"]}
    done = {r["id"] for x in (b, c) for r in x["records"]}
    rows = {r["id"]: r for r in ledger.remaining(measured) if r["id"] not in done}
    if len(done) != 42 or set(rows) != {t["id"] for t in plan.remaining()}:
        raise ValueError("Historical / future task overlap")
    paid = c["cumulative_known_seconds"]
    if (
        abs(
            paid
            - (
                a["known_worker_seconds"]
                + sum(r["worker_seconds"] for x in (b, c) for r in x["records"])
            )
        )
        > 1e-6
    ):
        raise ValueError("Paid ledger does not reconcile")
    if (
        abs(
            ledger.totals(rows.values(), paid)["required_hours"]
            - c["required_hours_unchanged_future_rates"]
        )
        > 1e-7
    ):
        raise ValueError("Expected Windows forecast did not reproduce")
    return rows, paid


def balances(rows, paid, completed):
    # Use per-module maxima on the unexecuted rows, never the retired 158-hour cap.
    costs = paid + sum(x["worker_seconds"] for x in completed.values())
    future = [x for key, x in rows.items() if key not in completed]
    summary = ledger.totals(future, costs)
    return {
        "remaining": len(future),
        "pending": summary["categories"],
        "known_seconds": costs,
        "remaining_base_h": summary["base"],
        "remaining_stress_h": summary["stress"],
        "required_h": summary["required_hours"],
        "margin_h": HOURS - summary["required_hours"],
        "projected_windows_peak_bytes": 2
        * cap.project(future)["no_input_sharing_bytes"]
        + 48 * stage.GIB,
    }


def estimate(row):
    parts = cap.project([row])["parts"]
    return {
        "base_seconds": 3600 * row["base"],
        "stress_seconds": 3600 * row["stress"],
        "attempt_bytes": sum(
            parts.get(k, 0)
            for k in (
                "paths",
                "r_files",
                "metadata",
                "probe_outputs",
                "nuts_allowance",
                "profiling_allowance",
            )
        ),
    }


def key(t):
    return tuple(
        t[k]
        for k in ("phase", "model", "budget", "device", "kernel", "replicate", "arm")
    )


def costs(t, saved):
    cells = {}
    ids = []
    n = t["budget"]
    for model in policy._cells(t["model"]):
        cell = cells[model] = []
        for rep in range(1, 4):
            group = (
                "fit" if n == 1024 else "fit_side",
                model,
                n,
                t["device"],
                t["kernel"],
                rep,
            )
            seq, wide = [saved[group + (a,)] for a in ("sequential", "w32")]
            if seq["task"]["input_sha256"] != wide["task"]["input_sha256"]:
                raise ValueError("Cost fitting input mismatch")
            ids.append(seq["task"]["input_sha256"])
            startup, delivery, step = seq["fit_costs"]
            cell.append(
                (startup, delivery, max(0.0, wide["fit_costs"][0] - startup), step)
            )
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate fitting input")
    return asdict(policy.fit_costs(t["model"], n, cells)), ids


def discount(t, saved):
    cells = {}
    for model in policy._cells(t["model"]):
        rows = cells[model] = []
        for rep in range(1, 10):
            prefix = ("calibrate", model, 1024, t["device"], t["kernel"], rep)
            pred = saved[prefix + ("probe_only",)]
            seq = saved[prefix + ("sequential",)]
            observed = {}
            for arm in inventory.WINDOWS:
                r = saved[prefix + (arm,)]
                if (
                    not r["task"]["forced_preprobe"]
                    or r["task"]["probe_sha256"] != pred["task"]["probe_sha256"]
                    or r["task"]["input_sha256"] != pred["task"]["input_sha256"]
                    or r["task"]["input_sha256"] != seq["task"]["input_sha256"]
                ):
                    raise ValueError("Mismatched forced calibration")
                observed[arm] = seq["end_to_end_seconds"] / r["end_to_end_seconds"]
            rows.append((seq["task"]["input_sha256"], pred["prediction"], observed))
    fit_ids = costs({**t, "budget": 1024}, saved)[1]
    value = policy.calibrate(t["model"], cells, fit_input_sha256s=fit_ids)
    return "inf" if math.isinf(value) else value


def policy_lock(saved):
    records = {}
    for t in plan.tasks():
        if t["arm"] != "first_use":
            continue
        label = f"{t['model']}/{t['budget']}/{t['device']}/{t['kernel']}"
        if label not in records:
            records[label] = {
                "costs": costs(t, saved)[0],
                "penalty": discount(t, saved),
            }
    return records


def controls(t, saved, wells):
    kw = {}
    if t["coefficient"] is None:
        if not wells or wells["review"]:
            raise ValueError("Wells selection requires scientific review")
        kw["wells"] = wells
    if t["arm"] in ("probe_only", "first_use") or t["forced_preprobe"]:
        kw["costs"] = costs(t, saved)[0]
    if t["arm"] == "first_use":
        kw["penalty"] = discount(t, saved)
    return kw


def reference_key(t):
    return (
        t["phase"],
        t["model"],
        t["budget"],
        t["device"],
        t["kernel"],
        t["replicate"],
    )


class Pairs:
    """Match paths even if a balanced rotation scheduled the sequential arm last."""

    def __init__(self):
        self.groups = defaultdict(dict)
        self.checked = set()
        self.matched = 0

    def historical(self, trees, summaries):
        for j, (tree, summary) in enumerate(zip(trees, summaries, strict=True)):
            for row in summary["records"]:
                if not row["id"].endswith("-sequential") or (
                    j == 0 and not row["id"].startswith("q-")
                ):
                    continue
                rel = Path("runs") / row["id"] / row["attempt"] / "work"
                work = tree / rel
                if j == 0 and not work.exists():
                    work = tree / "prior" / rel
                r = stage.read(work / "result.json")
                stage.require_valid(r["task"], r)
                self.add(dict(r["task"], phase="check", budget=1024), r, work)
        if len(self.groups) != 14:
            raise ValueError("Expected 14 prior sequential reference cells")

    def add(self, t, r, work):
        if t["phase"] == "tune_wells" or t["arm"] == "probe_only":
            return
        group = reference_key(t)
        arms = self.groups[group]
        a = t["arm"]
        if a in arms:
            raise ValueError("Duplicate paired arm")
        arms[a] = t["input_sha256"], r["tape_sha256"], t["step_size"], work / "path.npz"
        if "sequential" in arms:
            seq = arms["sequential"]
            for label, row in arms.items():
                if label == "sequential" or (group, label) in self.checked:
                    continue
                if seq[:2] != row[:2] or not math.isclose(
                    seq[2], row[2], rel_tol=1e-15
                ):
                    raise ValueError("Pair identity mismatch")
                stage.check_pair(seq[3], row[3])
                self.checked.add((group, label))
                self.matched += 1

    def finish(self, tasks):
        for t in tasks:
            if (
                t["phase"] != "tune_wells"
                and t["arm"] not in ("sequential", "probe_only")
                and (reference_key(t), t["arm"]) not in self.checked
            ):
                raise ValueError("No matched sequential baseline: " + t["id"])
