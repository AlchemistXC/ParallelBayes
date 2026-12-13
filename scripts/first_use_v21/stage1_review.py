"""Offline v2.1 capacity review. No data generation, allocation or dispatch."""

import json
import math
from collections import Counter, defaultdict

import inventory
from phase1 import estimate as e

# Roundings supplied in the Windows report. Keep paid subtotals separate.
PAID = 410.63 + 32.59 + 2551.79 + 1.90 + 509.16
HOURS = 158
LIMIT = 0.8 * HOURS
ARMS = ("sequential", "w32", "w64")
PRICES = {
    ("g64", "cpu", "rwm"): (9.58, 31.78, 51.61),
    ("g64", "cpu", "mala"): (27.03, 1120.41, 1311.39),
    ("g64", "cuda", "rwm"): (4.48, 4.51, 5.70),
    ("g64", "cuda", "mala"): (49.64, 146.63, 120.67),
    ("logistic_check", "cpu", "rwm"): (3.42, 7.19, 3.42),
    ("logistic_check", "cpu", "mala"): (6.36, 27.44, 27.67),
    ("logistic_check", "cuda", "rwm"): (4.77, 3.62, 3.62),
    ("logistic_check", "cuda", "mala"): (12.40, 42.67, 34.95),
}
MEASURED = {(*k, a): t for k, v in PRICES.items() for a, t in zip(ARMS, v, strict=True)}
LOG = e.old.LOGISTIC


def source_data():
    data = e.sources()
    fit = {}
    for r in data[3]:
        if (r["group"], r["status"], r["retained"]) != ("development", "completed", "1024"):
            continue
        key = tuple(r[k] for k in ("model", "input", "device", "kernel", "arm"))
        if key in fit:
            raise ValueError("Duplicate timing proxy")
        fit[key] = float(r["worker_seconds"])
    if len(fit) != 1380:
        raise ValueError("Missing timing proxy")
    return data, fit


def prices(measured, data, fit, stress, transfer="plan"):
    """Independently expand each planned call. Use unchanged legacy NUTS/technical totals."""
    s, o, elapsed, c, w = data
    legacy = e.old.estimate(s, o, elapsed, c, stress)
    if set(measured) != set(e.MATCH) or any(not 0 < x < math.inf for x in measured.values()):
        raise ValueError("Need all 24 prices")

    def rate(key):
        name, d, k, a = key
        model = LOG if name == "logistic_check" else (64, 65536)
        return measured[key] / e.price(s, o, model, 1024, d, k, a, False)

    ratios = {key: rate(key) for key in measured}

    def cost(row):
        p, m, n, d, k, a = (row[x] for x in ("phase", "model", "budget", "device", "kernel", "arm"))
        if row["category"] == "technical" or k == "nuts":
            # These three modules are always retained in full.
            group = (
                "编译对照与剖析"
                if k != "nuts"
                else ("NUTS 接口资格" if p == "nuts_check" else "正式 NUTS 两预算")
            )
            count, hrs = legacy[group]
            return group, hrs / count
        prior = 1 if not stress or a == "sequential" else (3 if a in ("w32", "w64") else 1.5)
        if m.startswith("w"):
            group = (
                "W1 代理步长开发"
                if p == "tune_wells"
                else "W1 代理资格"
                if p == "check"
                else "正式 W1 1024"
                if p == "formal"
                else "W1 代理拟合与校准"
            )
            return group, prior * w[
                d, k, a in ("sequential", "probe_only", "first_use", "short_race")
            ] / 3600
        is_g = m in inventory.GAUSSIAN
        model = inventory.GAUSSIAN[m] if is_g else LOG
        basis = a if a in ("sequential", "w64") else "w32"
        ratio = ratios["g64" if is_g else "logistic_check", d, k, basis]
        if transfer == "matched" and a not in ARMS:
            ratio = 1
        if transfer == "off":
            ratio = 1
        factor = max(1.0, ratio / prior)
        if p in ("fit", "calibrate"):
            anchor = f"gaussian_d{model[0]}_m{model[1]}" if is_g else LOG
            stream = ("fit" if p == "fit" else "calibration") + "-" + str(row["replicate"])
            seconds = fit[anchor, stream, d, k, a] * prior + o["G" if is_g else "L"]
            group = "高斯和分层拟合与校准"
        else:
            seconds = e.price(s, o, model, n, d, k, a, stress)
            group = (
                "其他预算拟合"
                if p == "fit_side"
                else "高斯和分层其余 MH 资格"
                if p == "check"
                else ("正式高斯 " if is_g else "正式分层 ") + str(n)
            )
        return group, seconds * factor / 3600

    return cost


def remaining(measured=MEASURED, transfer="plan"):
    data, fit = source_data()
    base, stress = [prices(measured, data, fit, s, transfer) for s in (False, True)]
    rows = []
    for task in inventory.tasks():
        if task["phase"] in ("tune", "early"):
            continue
        name, x = base(task)
        name2, y = stress(task)
        assert name == name2
        rows.append({**task, "module": name, "base": x, "stress": y})
    assert len(rows) == len({r["id"] for r in rows}) == 10456
    return rows


def totals(rows, paid_seconds=PAID):
    groups = defaultdict(lambda: [0.0, 0.0])
    counts = Counter()
    for r in rows:
        counts[r["category"]] += 1
        g = groups[r["module"]]
        g[0] += r["base"]
        g[1] += r["stress"]
    # Match v2.1: take the larger of the two totals *per module*.
    base = sum(b for b, _ in groups.values())
    stress = sum(max(b, s) for b, s in groups.values())
    paid = paid_seconds / 3600
    return {
        "calls": sum(counts.values()),
        "categories": dict(counts),
        "base": base,
        "stress": stress,
        "required_hours": (stress + paid) / 0.8,
        "slack_hours": LIMIT - paid - stress,
        "modules": {k: [b, max(b, s)] for k, (b, s) in groups.items()},
    }


def sequential_mala(row):
    if row["category"] == "technical" or row["kernel"] != "mala":
        return True
    return row["arm"] == "sequential" and row["phase"] not in ("fit", "calibrate", "fit_side")


def gaussian_subset(row, windows=("w4", "w32", "w64")):
    """Two cost extremes by two devices for the fixed-window MALA comparison."""
    if row["model"] not in inventory.GAUSSIAN or sequential_mala(row):
        return True
    return (
        row["phase"] in ("formal", "check")
        and row["budget"] == 1024
        and row["size"] in (256, 65536)
        and row["arm"] in windows
    )


def gate26(row):
    return (
        gaussian_subset(row)
        and row["phase"] == "check"
        and row["model"] in ("g16", "g64")
        and row["kernel"] == "mala"
        and row["budget"] == 1024
    )


def candidates(rows):
    return {
        "full": rows,
        "cpu_gaussian_mala_sequential": [
            r
            for r in rows
            if r["device"] != "cpu" or r["model"] not in inventory.GAUSSIAN or sequential_mala(r)
        ],
        "five_fixed_endpoints": [r for r in rows if gaussian_subset(r, inventory.WINDOWS)],
        "three_fixed_endpoints": [r for r in rows if gaussian_subset(r)],
        "gaussian_mala_sequential": [
            r for r in rows if r["model"] not in inventory.GAUSSIAN or sequential_mala(r)
        ],
    }


def review(measured=None, paid=PAID):
    rounded = measured is None
    if measured is None:
        measured = MEASURED
    rows = remaining(measured)
    original = e.forecast(measured)
    reports = {k: totals(v, paid) for k, v in candidates(rows).items()}
    for idx, k in enumerate(("base", "stress")):
        for name, pair in reports["full"]["modules"].items():
            if not math.isclose(pair[idx], original["by_module_hours"][k][name], rel_tol=1e-11):
                raise ValueError("Disagreement with v2.1 ledger for " + name)
    short = candidates(rows)["three_fixed_endpoints"]
    checks = [r for r in short if gate26(r)]
    if len(checks) != 26:
        raise ValueError("Invalid proposed check block")
    if len(short) != 7824 or reports["three_fixed_endpoints"]["categories"] != {
        "development": 1254,
        "qualification": 290,
        "technical": 72,
        "formal": 6208,
    }:
        raise ValueError("Unexpected proposed denominators")
    path_bytes = sum(
        (r["budget"] + 512) * 4 * (r["dimension"] * 8 + 1)
        for r in short
        if r["kernel"] in {"rwm", "mala"} and r["category"] != "technical" and r["arm"] != "probe_only"
    )
    return {
        "rounded_report_only": rounded,
        "automatic_release": False,
        "paid_seconds": paid,
        "n_slow": sum(x["ratio"] > 1.25 for x in original["cells"]),
        "n_fast": sum(x["ratio"] < 0.8 for x in original["cells"]),
        "scenarios": reports,
        "proposed_check_block": totals(checks, paid),
        "proposed_check_ids": [r["id"] for r in checks],
        "proposed_path_and_event_bytes": path_bytes,
        "proposed_extra_25pct_capacity_hours": (
            paid / 3600 + reports["three_fixed_endpoints"]["stress"] * 1.25
        )
        / 0.8,
        "unchanged_formal_rwm": sum(r["category"] == "formal" and r["kernel"] == "rwm" for r in short),
        "excluded_calls_by_phase": dict(Counter(r["phase"] for r in rows if not gaussian_subset(r))),
        "per_call_stress_max": sum(max(r["base"], r["stress"]) for r in short),
        "rounding_bounds": [
            e.forecast({k: v + x for k, v in MEASURED.items()})["remaining_hours"]
            for x in (-0.005, 0.005)
        ]
        if rounded
        else None,
        "phase_counts": dict(Counter(r["phase"] for r in short)),
        "formal_by_budget": dict(Counter(r["budget"] for r in short if r["category"] == "formal")),
        "full_assumptions": original["remaining_hours"],
        "full_direct_only": totals(remaining(measured, transfer="matched"), paid),
        "full_no_transfer": totals(remaining(measured, transfer="off"), paid),
    }


if __name__ == "__main__":
    print(json.dumps(review(), indent=2, ensure_ascii=False, allow_nan=False))
