"""Fixed intermediate windows. Reuse inputs and baselines, never sample them here."""

import math

from priority_plan import BUDGET_HOURS, MIN_GIB

VERSION = "prospective-first-use-v2.1/phase2-middle16"
PRIOR_COMMIT = "7d13b7bb0c297284b1ad4da3482b7faf1f584626"
PRIOR_SEAL = "0da0aa275a3f34f69ba8a54703eec5396de2bc94e961a39f0371f9cffc087539"
WINDOWS = {"w8": 8, "w16": 16}
BATCH_ENDS = (8, 12, 16)
TOTAL = 16
PRICE_NAME = "MIDDLE16.json"


def tasks():
    rows = []
    for model in ("g16", "g64"):
        for i in (1, 2):
            devices = ("cpu", "cuda") if i == 1 else ("cuda", "cpu")
            for index, device in enumerate(devices):
                # Each device sees both orders for each target.
                order = ("w8", "w16") if index == 0 else ("w16", "w8")
                for arm in order:
                    rows.append(
                        {
                            "id": f"check-{model}-1024-{i:02d}-{device}-mala-{arm}",
                            "campaign": VERSION,
                            "batch": 1 if model == "g16" else i + 1,
                            "model": model,
                            "device": device,
                            "kernel": "mala",
                            "arm": arm,
                            "replicate": i,
                            "coefficient": 1.4,
                            "step_size": 1.4 / int(model[1:]) ** (1 / 3),
                        }
                    )
    return rows


def validate(task, *, portable=False):
    expected = next((t for t in tasks() if t["id"] == task["id"]), None)
    digest = task.get("input_sha256")
    if (
        expected is None
        or type(task.get("replicate")) is not int
        or type(task.get("batch")) is not int
        or not isinstance(digest, str)
        or len(digest) != 64
        or any(c not in "0123456789abcdef" for c in digest)
    ):
        raise ValueError("Unknown middle-window task or input")
    if portable and math.isclose(expected["step_size"], task["step_size"], rel_tol=1e-15):
        expected["step_size"] = task["step_size"]
    if task != {**expected, "input_sha256": digest}:
        raise ValueError("Changed intermediate window assignment")


def inventory():
    rows = tasks()
    if len(rows) != TOTAL or len({t["id"] for t in rows}) != TOTAL:
        raise ValueError("Expected 16 distinct assignments")
    return {
        "identity": VERSION,
        "tasks": rows,
        "total_new": TOTAL,
        "batches": [8, 4, 4],
        "prior_commit": PRIOR_COMMIT,
        "prior_manifest": PRIOR_SEAL,
        "input_files_reused": 4,
        "reused_for_pairing": 8,
        "new_pairs": 16,
        "prior_pairs": 24,
        "pairs_including_prior": 40,
        "new_transitions": TOTAL * 4 * 1536,
        "completed_before": 149,
        "completed_after": 165,
        "remaining_before": 10430,
        "remaining_after": 10414,
        "remaining_qualifications": 312,
        "planned_formal": 8128,
        "budget_hours": BUDGET_HOURS,
        "minimum_free_gib": MIN_GIB,
        "calibration": 0,
        "formal": 0,
        "nuts": 0,
        "w1": 0,
        "ode": 0,
        "reference": 0,
        "automatic_release": False,
    }
