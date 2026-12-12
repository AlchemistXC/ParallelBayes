"""Single, predeclared continuation of the v2.1 logistic RWM tuning grid."""

import math
from statistics import mean

if __package__:
    from . import plan
else:
    import plan

VERSION = "prospective-first-use-v2.1/logistic-rwm-grid-01"
BASE_COMMIT = "b93860977f7ada72cb7ab0460e83c50fa971505f"
ADDED = (3.6, 4.4, 4.8)
ORIGINAL_WINNERS = {
    "gaussian": {"rwm": 2.4, "mala": 1.4},
    "logistic": {"rwm": 4.0, "mala": 1.4},
}
ORIGINAL_REVIEW = ["logistic/rwm: examine grid boundary"]


def extra():
    """Rotate candidate order across the three original input blocks."""
    tasks = []
    for rep in (1, 2, 3):
        for j in range(3):
            idx = (rep - 1 + j) % 3
            c = ADDED[idx]
            tasks.append(
                {
                    "id": f"x-logistic-rwm-{rep}-{idx + 1}",
                    "model": "logistic",
                    "replicate": rep,
                    "kernel": "rwm",
                    "device": "cpu",
                    "arm": "sequential",
                    "coefficient": c,
                    "step_size": plan.step("logistic", "rwm", c),
                }
            )
    return tasks


def inventory():
    """Only the 33 new tasks are dispatchable. Qualification settings are locked later."""
    tasks = extra() + plan.checks()
    labels = [t["id"] for t in plan.tuning() + tasks]
    if len(tasks) != 33 or len(labels) != 123 or len(set(labels)) != 123:
        raise ValueError("Expected 90 original tasks, 9 additions and 24 cost checks")
    return {
        "identity": VERSION,
        "original_tuning": 90,
        "additional_tuning": 9,
        "early_qualification": 24,
        "total_new": 33,
        "total": 123,
        "tasks": tasks,
        "automatic_release": False,
        "calibration": 0,
        "formal": 0,
        "ode": 0,
    }


def _validate(expected, results, pairs):
    """Check assignments and input pairing. File/trajectory checks belong to the caller."""
    if set(results) != {t["id"] for t in expected}:
        raise ValueError(f"Expected exactly {len(expected)} tuning tasks")
    normalized = {}
    for task in expected:
        name = task["id"]
        r = results[name]
        saved = r["task"]
        if (
            r.get("status") != "completed"
            or r.get("rehearsal") is not False
            or r.get("fallback") is not False
            or r.get("audit", {}).get("passed") is not True
            or type(r.get("esjd")) not in (float, int)
            or not math.isfinite(r["esjd"])
            or r["esjd"] < 0
            or type(r.get("moved_all_chains")) is not bool
            or type(r.get("primary_nonconstant")) is not bool
            or type(saved.get("step_size")) not in (float, int)
            or not math.isclose(saved["step_size"], task["step_size"], rel_tol=1e-15)
            or any(saved.get(k) != v for k, v in task.items() if k != "step_size")
        ):
            raise ValueError(f"Invalid tuning result {name}")
        if task["model"] == "logistic" and task["kernel"] == "rwm":
            rep = task["replicate"]
            hashes = (saved.get("input_sha256"), r.get("tape_sha256"))
            if (
                any(not isinstance(h, str) or not h for h in hashes)
                or pairs.setdefault(rep, hashes) != hashes
            ):
                raise ValueError(f"Unpaired logistic RWM input {rep}")
        # Libm rounding may differ across hosts. Keep the original result untouched.
        normalized[name] = {**r, "task": task}
    return normalized


def _winner(rows):
    valid = [r for r in rows if r["eligible"]]
    if not valid:
        return None, ["logistic/rwm: no eligible coefficient"]
    winner = max(valid, key=lambda r: (r["score"], -r["coefficient"]))
    if winner is valid[0] or winner is valid[-1]:
        return winner["coefficient"], ["logistic/rwm: winner lacks eligible candidates on both sides"]
    return winner["coefficient"], []


def select(original, additions):
    """Reproduce the old pause, then compare the full eight-point paired grid."""
    pairs = {}
    locked = plan.select(_validate(plan.tuning(), original, pairs))
    if locked["review"] != ORIGINAL_REVIEW or locked["selected"] != ORIGINAL_WINNERS:
        raise ValueError("Unexpected original decision or review reason")
    new = _validate(extra(), additions, pairs)
    if len({a for a, _ in pairs.values()}) != 3 or len({b for _, b in pairs.values()}) != 3:
        raise ValueError("Expected three distinct logistic RWM inputs and tapes")

    rows = locked["grid"]["logistic"]["rwm"]
    for c in ADDED:
        group = [r for r in new.values() if r["task"]["coefficient"] == c]
        score = mean(r["esjd"] for r in group)
        stalled = [
            r["task"]["id"] for r in group if not r["moved_all_chains"] or not r["primary_nonconstant"]
        ]
        rows.append(
            {
                "coefficient": c,
                "model_esjd": {"logistic": score},
                "score": score,
                "eligible": not stalled,
                "stalled": stalled,
            }
        )
    rows.sort(key=lambda r: r["coefficient"])
    winner, review = _winner(rows)
    locked["version"] = VERSION
    locked["selected"]["logistic"]["rwm"] = winner
    locked["review"] = review
    return locked


def checks(locked):
    """Issue the original 24 checks only for a bracketed, internally consistent decision."""
    if locked.get("version") != VERSION or locked.get("review") != []:
        raise ValueError("The supplemental grid has not passed review")
    rows = locked["grid"]["logistic"]["rwm"]
    if [r["coefficient"] for r in rows] != sorted(plan.CANDIDATES["rwm"] + ADDED):
        raise ValueError("Invalid eight-point logistic RWM grid")
    for r in rows:
        if (
            not math.isfinite(r["score"])
            or r["score"] < 0
            or r["model_esjd"] != {"logistic": r["score"]}
            or r["eligible"] is not (not r["stalled"])
        ):
            raise ValueError("Invalid logistic RWM score or eligibility")
    winner, review = _winner(rows)
    expected = {
        "gaussian": ORIGINAL_WINNERS["gaussian"],
        "logistic": {"rwm": winner, "mala": ORIGINAL_WINNERS["logistic"]["mala"]},
    }
    if review or locked.get("selected") != expected:
        raise ValueError("Inconsistent or unbracketed selection")
    tasks = plan.checks()
    for task in tasks:
        family = "gaussian" if task["model"] == "g64" else "logistic"
        c = expected[family][task["kernel"]]
        task.update(coefficient=c, step_size=plan.step(task["model"], task["kernel"], c))
    return tasks
