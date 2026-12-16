"""Fixed 26-call tranche of the full v2.1 qualification ledger. No data access."""

import math

VERSION = "prospective-first-use-v2.1/phase2-priority26"
BUDGET_HOURS = 418.59
MIN_GIB = 1028
ARMS = ("sequential", "w4", "w32", "w64")
WINDOWS = {"sequential": 1, "w4": 4, "w32": 32, "w64": 64}
BATCH_ENDS = (16, 18, 26)


def tasks():
    """Rotate arm order within blocks, alternate device order across inputs."""
    rows = []
    for batch, model, i, rotation in (
        (1, "g16", 1, 0),
        (1, "g16", 2, 2),
        (2, "g64", 1, 0),
        (3, "g64", 2, 1),
    ):
        devices = ("cpu", "cuda") if i == 1 else ("cuda", "cpu")
        for offset, device in enumerate(devices):
            j = (rotation + offset) % 4
            arms = ("w4",) if batch == 2 else ARMS[j:] + ARMS[:j]
            for arm in arms:
                rows.append(
                    {
                        "id": f"check-{model}-1024-{i:02d}-{device}-mala-{arm}",
                        "campaign": VERSION,
                        "batch": batch,
                        "model": model,
                        "replicate": i,
                        "device": device,
                        "kernel": "mala",
                        "arm": arm,
                        "coefficient": 1.4,
                        "step_size": 1.4 / int(model[1:]) ** (1 / 3),
                    }
                )
    return rows


def validate(task, *, portable=False):
    """Only the fixed assignments and a SHA-256 input binding may enter this worker."""
    expected = next((t for t in tasks() if t["id"] == task["id"]), None)
    digest = task.get("input_sha256")
    if (
        expected is None
        or not isinstance(digest, str)
        or len(digest) != 64
        or any(c not in "0123456789abcdef" for c in digest)
        or type(task.get("replicate")) is not int
        or type(task.get("batch")) is not int
    ):
        raise ValueError("Unknown priority task or input")
    if portable and math.isclose(expected["step_size"], task["step_size"], rel_tol=1e-15):
        expected["step_size"] = task["step_size"]
    if task != {**expected, "input_sha256": digest}:
        raise ValueError("Changed priority task")


def inventory():
    rows = tasks()
    if len(rows) != 26 or len({r["id"] for r in rows}) != 26:
        raise ValueError("Expected exactly 26 priority qualifications")
    return {
        "identity": VERSION,
        "tasks": rows,
        "total_new": 26,
        "batches": [16, 2, 8],
        "reused_for_pairing": 6,
        "new_pairs": 20,
        "new_transitions": 26 * 4 * 1536,
        "remaining_before": 10456,
        "remaining_after": 10430,
        "remaining_qualifications": 328,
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
