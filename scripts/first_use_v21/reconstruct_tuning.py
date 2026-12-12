"""Mac reference reconstruction of the 90 original v2.1 development tasks.

No worker, new coefficients, qualification inputs, timing or release decision.
This file never populates the Windows results tree or fabricates audit receipts.
"""

import argparse
import csv
import json
import sys
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from statistics import mean, stdev

import numpy as np
import scipy

if __package__:
    from . import models, plan
else:
    import plan

    import models


def measure(path, accepted):
    if (
        path.ndim != 3
        or path.shape[:2] != (4, 1536)
        or accepted.shape != (4, 1536)
        or accepted.dtype != np.bool_
        or not np.isfinite(path).all()
    ):
        raise ValueError("Invalid four-chain development path")
    # First increment is u_513 - u_512. Rejects contribute zero, not missing.
    jumps = np.diff(path[:, 511:], axis=1)
    events = accepted[:, 512:]
    if np.any(jumps[~events] != 0):
        raise ValueError("A retained rejection moved")
    squared = np.square(jumps)
    return {
        "esjd": float(squared.mean()),
        "first_half": float(squared[:, :512].mean()),
        "second_half": float(squared[:, 512:].mean()),
        "acceptance": float(events.mean()),
        "min_accepts": int(events.sum(axis=1).min()),
        "max_rejection_streak": max(
            int(np.diff(np.r_[-1, np.flatnonzero(a), 1024]).max() - 1) for a in events
        ),
        "event_sha256": sha256(accepted.tobytes(order="C")).hexdigest(),
        "all_rejections": int(np.count_nonzero(~accepted)),
        "mobile": bool(np.any(jumps != 0, axis=(1, 2)).all()),
        "nonconstant": bool((np.ptp(path[:, 512:, 0], axis=1) > 0).all()),
    }


def paired(rows):
    by_rep = {(r["replicate"], r["coefficient"]): r for r in rows}
    keys = {(i, c) for i in (1, 2, 3) for c in (1.0, 1.6, 2.4, 3.2, 4.0)}
    if len(rows) != len(keys) or set(by_rep) != keys:
        raise ValueError("Expected the original 3 x 5 grid")
    for i in (1, 2, 3):
        if len({r["input_npz_sha256"] for r in rows if r["replicate"] == i}) != 1:
            raise ValueError("Unpaired coefficient inputs")
    if len({r["input_npz_sha256"] for r in rows}) != 3:
        raise ValueError("Repeated input block")
    if not all(r["mobile"] and r["nonconstant"] and r["esjd"] > 0 for r in rows):
        raise ValueError("Ineligible reference path, inspect before comparison")

    def averages(i=None):
        return {
            str(c): {
                k: mean(r[k] for r in rows if r["coefficient"] == c and r["replicate"] != i)
                for k in ("esjd", "acceptance", "first_half", "second_half")
            }
            for c in (1.0, 1.6, 2.4, 3.2, 4.0)
        }

    effects = []
    for i in (1, 2, 3):
        a, b = by_rep[i, 3.2]["esjd"], by_rep[i, 4.0]["esjd"]
        order = sorted((c for j, c in keys if j == i), key=lambda c: (-by_rep[i, c]["esjd"], c))
        other = averages(i)
        effects.append(
            {
                "replicate": i,
                "ranking": order,
                "difference": b - a,
                "relative": b / a - 1,
                "winner_omitting_input": float(min(other, key=lambda c: (-other[c]["esjd"], float(c)))),
            }
        )
    diff = [e["difference"] for e in effects]
    scores = averages()
    return {
        "averages": scores,
        "effects": effects,
        "mean_difference": mean(diff),
        "difference_se": stdev(diff) / len(diff) ** 0.5,
        "relative": scores["4.0"]["esjd"] / scores["3.2"]["esjd"] - 1,
    }


def reconstruct():
    tasks = plan.tuning()
    if (
        len({t["id"] for t in tasks}) != 90
        or len(tasks) != 90
        or any(
            t["arm"] != "sequential"
            or t["device"] != "cpu"
            or t["coefficient"] not in plan.CANDIDATES[t["kernel"]]
            or t["step_size"] != plan.step(t["model"], t["kernel"], t["coefficient"])
            for t in tasks
        )
        or {t["model"] for t in tasks} != {"g8", "g128", "logistic"}
        or plan.CANDIDATES != {"rwm": (1.0, 1.6, 2.4, 3.2, 4.0), "mala": (0.35, 0.7, 1.0, 1.4, 2.2)}
    ):
        raise ValueError("Requires the b938609 development grid")
    rows = []
    for model, rep in sorted({(t["model"], t["replicate"]) for t in tasks}):
        arrays = models.make_inputs(model, rep, stream="main")
        with BytesIO() as buf:
            np.savez(buf, **arrays)
            fingerprint = sha256(buf.getbuffer()).hexdigest()
        for task in tasks:
            if (task["model"], task["replicate"]) != (model, rep):
                continue
            path, events = models.replay(model, arrays, task["kernel"], task["step_size"])
            rows.append(
                dict(
                    id=task["id"],
                    model=model,
                    replicate=rep,
                    kernel=task["kernel"],
                    coefficient=task["coefficient"],
                    input_npz_sha256=fingerprint,
                    **measure(path, events),
                )
            )
    focus = sorted(
        [r for r in rows if (r["model"], r["kernel"]) == ("logistic", "rwm")],
        key=lambda r: (r["replicate"], r["coefficient"]),
    )
    return rows, {
        "scope": "NumPy reconstruction from development generators only, no Windows files authenticated",
        "versions": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "scipy": scipy.__version__,
        },
        "windows_execution_count": 0,
        "additional_candidates": 0,
        "qualification_calls": 0,
        "formal_calls": 0,
        "tasks": len(rows),
        "transitions": len(rows) * 6144,
        "rejections": sum(r["all_rejections"] for r in rows),
        "logistic_rwm": paired(focus),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="Fresh local directory outside the run tree")
    out = parser.parse_args().destination
    if "first-use-v21-stage1" in out.resolve().parts:
        raise ValueError("Keep reconstructions outside native evidence")
    out.mkdir(exist_ok=False)
    rows, report = reconstruct()
    with (out / "reconstructed-90.csv").open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    report["csv_sha256"] = sha256((out / "reconstructed-90.csv").read_bytes()).hexdigest()
    (out / "reference-only.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
    print(json.dumps(report, allow_nan=False))


if __name__ == "__main__":
    main()
