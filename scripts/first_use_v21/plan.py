"""Fixed first-stage inventory, scaled ESJD selection and CPU-only test stream."""

from itertools import product
import math
from statistics import mean

VERSION = "prospective-first-use-v2.1/stage1"
DIMS = {"g8": 8, "g128": 128, "g64": 64, "logistic": 130, "logistic_check": 130}
CANDIDATES = {"rwm": (1.0, 1.6, 2.4, 3.2, 4.0), "mala": (0.35, 0.7, 1.0, 1.4, 2.2)}
CHECKS = ("g64", "logistic_check")
ARMS = ("sequential", "w32", "w64")


def step(model, kernel, coefficient):
    return coefficient / DIMS[model] ** (0.5 if kernel == "rwm" else 1 / 3)


def tuning():
    tasks = []
    for rep, model, kernel in product((1, 2, 3), ("g8", "g128", "logistic"), CANDIDATES):
        for idx in range(5):
            j = (idx + rep - 1) % 5
            coeff = CANDIDATES[kernel][j]
            tasks.append(
                dict(
                    id=f"t-{model}-{kernel}-{rep}-{j + 1}",
                    model=model,
                    kernel=kernel,
                    replicate=rep,
                    device="cpu",
                    arm="sequential",
                    coefficient=coeff,
                    step_size=step(model, kernel, coeff),
                )
            )
    return tasks


def checks(locked=None):
    tasks = []
    for i, (model, dev, k) in enumerate(product(CHECKS, ("cpu", "cuda"), CANDIDATES)):
        for arm in ARMS[i % 3 :] + ARMS[: i % 3]:
            task = dict(
                id=f"q-{model}-{dev}-{k}-{arm}", model=model, kernel=k, replicate=1, device=dev, arm=arm
            )
            if locked is not None:
                if locked["review"] or locked["version"] != VERSION:
                    raise ValueError("No valid locked coefficients")
                family = "gaussian" if model == "g64" else "logistic"
                coeff = locked["selected"][family][k]
                if coeff not in CANDIDATES[k]:
                    raise ValueError("Unknown step coefficient")
                task.update(coefficient=coeff, step_size=step(model, k, coeff))
            tasks.append(task)
    return tasks


def select(results):
    """Never infer suitability from timing. Every planned path is required."""
    expected = tuning()
    if set(results) != {r["id"] for r in expected}:
        raise ValueError("Expected all 90 distinct tuning tasks")
    for task in expected:
        r = results[task["id"]]
        if (
            r.get("status") != "completed"
            or r.get("audit", {}).get("passed") is not True
            or not math.isfinite(r["esjd"])
            or r["esjd"] < 0
            or any(r["task"].get(key) != value for key, value in task.items())
        ):
            raise ValueError(f"Invalid tuning result {task['id']}")
    selected, grid, review = {}, {}, []
    for family, models in (("gaussian", ("g8", "g128")), ("logistic", ("logistic",))):
        selected[family], grid[family] = {}, {}
        for k, coefs in CANDIDATES.items():
            rows = []
            for coef in coefs:
                per_model = {}
                reasons = []
                for m in models:
                    tasks = [
                        t
                        for t in expected
                        if (t["model"], t["kernel"], t["coefficient"]) == (m, k, coef)
                    ]
                    per_model[m] = mean(results[t["id"]]["esjd"] for t in tasks)
                    for t in tasks:
                        r = results[t["id"]]
                        if not r["moved_all_chains"] or not r["primary_nonconstant"]:
                            reasons.append(t["id"])
                rows.append(
                    dict(
                        coefficient=coef,
                        model_esjd=per_model,
                        score=mean(per_model.values()),
                        eligible=not reasons,
                        stalled=reasons,
                    )
                )
            grid[family][k] = rows
            eligible = [r for r in rows if r["eligible"]]
            if not eligible:
                review.append(f"{family}/{k}: no eligible coefficient")
                continue
            winner = max(eligible, key=lambda r: (r["score"], -r["coefficient"]))
            scores = [r["score"] for r in eligible]
            rising = all(y > x for x, y in zip(scores, scores[1:]))
            falling = all(y < x for x, y in zip(scores, scores[1:]))
            if len(eligible) < 2 or (winner is rows[-1] and rising) or (winner is rows[0] and falling):
                review.append(f"{family}/{k}: examine grid boundary")
            selected[family][k] = winner["coefficient"]
    return dict(version=VERSION, selected=selected, grid=grid, review=review)
