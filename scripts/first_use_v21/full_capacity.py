"""Offline full-grid capacity model and two-host receipt comparison. No dispatch."""

import argparse
import json
import math
import shutil
from collections import Counter
from pathlib import Path

import inventory
import phase1
import stage1_receive as pin

KIB = 1024
MIB = 1024**2
GIB = 1024**3
RECHECK_SHA = "6b7ce5a72bb9d14dad624f4d8115e8d802c68751f6c39ca0b37be81bd38ee74b"
LEGACY = phase1.ROOT / "docs/prospective-first-use-v1/timings-20261213/RECEPTION-INDEX.json"


def compare(windows, mac):
    """Cross-platform numeric roundoff is allowed, identity and discrete outcomes must agree."""
    for r in (windows, mac):
        if (
            r["commit"] != pin.COMMIT
            or r["manifest_sha256"] != pin.PIN["SHA256.json"]
            or not r["passed"]
            or r["verified"] != 123
            or r["paired_checks"] != 16
            or r["new_sampler_calls"]
            or len(r["tasks"]) != 123
            or len(r["failed_attempts"]) != 1
        ):
            raise ValueError("Unexpected replay identity or counts")
    if windows["failed_attempts"] != mac["failed_attempts"]:
        raise ValueError("Failure evidence differs")

    def by_id(r):
        return {i["task_id"]: i for i in r["tasks"]}

    a, b = by_id(windows), by_id(mac)
    if a.keys() != b.keys() or len(a) != 123:
        raise ValueError("Task mismatch or duplicate")
    for name, row in a.items():
        other = b[name]
        if not row["passed"] or not row["fresh_r"] or not other["fresh_r"] or row["rehearsal"]:
            raise ValueError("Missing independent R verification")
        for k in (
            "task_id",
            "input_sha256",
            "tape_sha256",
            "path_sha256",
            "undefined",
            "passed",
            "rehearsal",
        ):
            if row[k] != other[k]:
                raise ValueError(f"{name}: mismatch in {k}")
        for k in (
            "acceptance_mismatches",
            "checked_transitions",
            "passed",
            "rejected",
            "rejection_self_transition_mismatches",
        ):
            if row["audit"][k] != other["audit"][k]:
                raise ValueError(f"{name}: mismatch in {k}")
        for x in (row, other):
            audit = x["audit"]
            if (
                not audit["passed"]
                or audit["checked_transitions"] != 6144
                or audit["acceptance_mismatches"]
                or audit["rejection_self_transition_mismatches"]
                or not 0 <= audit["max_normalized_error"] <= 1
            ):
                raise ValueError("Invalid numerical audit")
    return {
        "matched": len(a),
        "pairs": 16,
        "transitions": sum(x["audit"]["checked_transitions"] for x in a.values()),
        "rejections": sum(x["audit"]["rejected"] for x in a.values()),
        "undefined_indicator_tail": sum(
            "z_above_one" in x["undefined"]["ess_tail"] for x in a.values()
        ),
        "max_error_by_host": {
            k: max(t["audit"]["max_normalized_error"] for t in data.values())
            for k, data in (("windows", a), ("mac", b))
        },
    }


def payload(d, n, extra):
    return 4 * (n + 512) * (8 * d + 1), 2 * 4 * n * (d + extra) * 8


def observed(root):
    """Validate dense float64 path and both R files against all successful deliveries."""
    paths = list(root.rglob("work/path.npz"))
    if len(paths) != 123:
        raise ValueError("Expected 123 path files")
    sizes = Counter()
    max_other = 0
    for path in paths:
        attempt = path.parents[1]
        job = phase1.read(attempt / "task.json")
        d = {"g8": 8, "g128": 128, "g64": 64, "logistic": 130, "logistic_check": 130}[job["model"]]
        raw, rfiles = payload(d, 1024, 3 if job["model"].startswith("g") else 2)
        first = path.parent / "r-diagnostics/draws.f64"
        second = first.with_suffix(".f64.roundtrip")
        if (
            path.stat().st_size != raw + 506
            or 2 * first.stat().st_size != rfiles
            or 2 * second.stat().st_size != rfiles
        ):
            raise ValueError("Unexpected path or R byte counts")
        sizes["paths"] += raw + 506
        sizes["r_files"] += rfiles
        max_other = max(
            max_other,
            sum(p.stat().st_size for p in attempt.rglob("*") if p.is_file()) - raw - 506 - rfiles,
        )
    sizes["inputs"] = sum(p.stat().st_size for p in (root / "prior/original/inputs").glob("*.npz"))
    total = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    if total != 1476862418 or len(list((root / "prior/original/inputs").glob("*.npz"))) != 11:
        raise ValueError("Different stage-one tree or input count")
    sizes["metadata"] = total - sum(sizes.values())
    return {"bytes": total, "parts": dict(sizes), "max_other_per_attempt": max_other}


def project(rows):
    """Plan by input keys, without assuming actual equality until the bytes are compared."""
    amounts = Counter()
    counts = Counter()
    keys = {}
    input_unshared = 0
    for t in rows:
        d, n, m = t["dimension"], t["budget"], t["model"]
        gaussian = m in inventory.GAUSSIAN
        wells = m.startswith("w")
        extra = 3 if gaussian else 9 if wells else 2
        counts[t["category"]] += 1
        if t["kernel"] == "nuts":
            amounts["nuts_allowance"] += 256 * MIB
            continue
        if t["category"] == "technical":
            amounts["profiling_allowance"] += GIB
            continue
        raw, rfiles = payload(d, n, extra)
        if t["arm"] != "probe_only":
            amounts["paths"] += raw + 506
            amounts["r_files"] += rfiles
        # Charge header, per-round diagnostics, launcher, hashes, file allocation.
        amounts["metadata"] += 256 * KIB * max(1, math.ceil((n + 512) / 1536))
        # Separate by model, phase, replicate and budget, even for shared prefixes.
        group = (m, t["initial_group"], n)
        design = t["size"] * (d + 1 if gaussian else 2) * 8
        main = 4 * (d + (n + 512) * (2 * d + 1)) * 8 + design + 4 * KIB
        probe = 4 * 64 * (2 * d + 1) * 8 + 4 * KIB
        if t["arm"] != "probe_only":
            keys[group, "main"] = main
            input_unshared += main
        if t["probe_tape"]:
            keys[group, "probe"] = probe
            input_unshared += probe
            # Three 64-step probes and up to five single rounds of widths 4 through 64.
            amounts["probe_outputs"] += 4 * (3 * 64 + 124) * (8 * d + 1) + 256 * KIB
        if t["arm"] in ("first_use", "short_race"):
            amounts["fallback_allowance"] += raw + rfiles + 256 * KIB
    amounts["inputs"] = sum(keys.values())
    core = sum(amounts[k] for k in ("paths", "r_files", "metadata", "inputs", "probe_outputs"))
    # Extra for failed attempts, logs, ZIP headers and unmodelled retained files.
    stress = math.ceil(1.25 * sum(amounts.values()))
    unshared = math.ceil(1.25 * (sum(amounts.values()) - amounts["inputs"] + input_unshared))
    return {
        "calls": sum(counts.values()),
        "counts": dict(counts),
        "parts": dict(amounts),
        "mh_core_bytes": core,
        "allowance_bytes": stress,
        "no_input_sharing_bytes": unshared,
        "input_copies_without_sharing": input_unshared,
        "proposed_shared_keys": len(keys),
    }


def storage(projected, legacy, chunk=16 * GIB):
    """One long-term ZIP at each end. Count a second expanded copy and transient workspace."""
    old_logs = sum(r["bytes"] for r in legacy["original_windows_only_large_log"].values())
    older = legacy["block_bytes"] + legacy["distinct_original_bytes"] + old_logs
    result = {}
    for key in ("allowance_bytes", "no_input_sharing_bytes"):
        n = projected[key]
        # Current free disk readings already exclude stage one. The legacy allowance
        # includes the indexed ODE files and temporary room for other older transfers.
        archive = n + pin.ZIP_BYTES + older + 32 * GIB
        scratch = 32 * GIB
        windows = 2 * n + scratch + chunk
        mac = 2 * n + scratch + chunk + older + 32 * GIB
        result[key] = {
            "one_archive": archive,
            "windows_peak": windows,
            "mac_colocated_peak": mac,
            "mac_batched_peak": n + 2 * chunk + scratch + older + 32 * GIB,
            "mac_with_extra_archive": mac + archive,
        }
    return result


def minimum_free_gib(peaks):
    return {k: math.ceil(5 * v / (4 * GIB)) for k, v in peaks.items()}


def calculate(folder):
    root = folder / "evidence"
    win = folder.parent / "stage1-cuda1-recheck.json"
    if phase1.sha(win) != RECHECK_SHA or any(phase1.sha(root / n) != h for n, h in pin.PIN.items()):
        raise ValueError("Stage-one evidence differs")
    match = compare(phase1.read(win), phase1.read(folder / "mac-replay.json"))
    usage = observed(root)
    rows = [r for r in inventory.inventory()["tasks"] if r["phase"] not in ("early", "tune")]
    future = project(rows)
    if future["calls"] != 10456 or usage["max_other_per_attempt"] > 256 * KIB:
        raise ValueError("Revisit the task or metadata budget")
    s = phase1.read(root / "summary.json")
    budgets = storage(future, phase1.read(LEGACY))
    required = {k: minimum_free_gib(v) for k, v in budgets.items()}
    disk = shutil.disk_usage(folder).free
    return {
        "observed": usage,
        "cross_host": match,
        "projected": future,
        "storage": budgets,
        "minimum_free_GiB": required,
        "mac_free_bytes_at_check": disk,
        "mac_batched_80pct_pass": 5 * budgets["no_input_sharing_bytes"]["mac_batched_peak"] <= 4 * disk,
        "windows_live_check": "pending",
        "measured_archive_sha256": pin.ZIP_SHA,
        "mac_recheck_sha256": phase1.sha(folder / "mac-replay.json"),
        "windows_recheck_sha256": RECHECK_SHA,
        "time": {
            "remaining": s["forecast"]["remaining_hours"],
            "paid_seconds": s["known_worker_seconds"],
            "total_stress": s["stress_including_completed_hours"],
            "required": s["required_capacity_hours"],
        },
        "automatic_release": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    print(json.dumps(calculate(args.folder), allow_nan=False, indent=2, sort_keys=True))
