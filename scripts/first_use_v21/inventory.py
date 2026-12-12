"""Enumerate the v2.1 Windows calls. No input generation, data access or dispatch.

The order after the first 114 records is canonical for accounting only. Pairing
labels describe intended sharing, never certification of actual array equality.
"""

import argparse
from collections import Counter
import hashlib
from itertools import product
import json
from pathlib import Path

if __package__:
    from . import plan
else:
    import plan

IDENTITY = "prospective-first-use-v2.1"
DEVICES = ("cpu", "cuda")
KERNELS = ("rwm", "mala")
WINDOWS = ("w4", "w8", "w16", "w32", "w64")
MAIN = ("sequential", *WINDOWS, "first_use", "short_race")
SIDE = ("sequential", "w32", "first_use")
COSTS = (256, 2048, 16384, 65536)
CORNERS = ("g8", "g8_high", "g128", "g128_high")
GAUSSIAN = {
    "g8": (8, 256),
    "g8_high": (8, 65536),
    "g128": (128, 256),
    "g128_high": (128, 65536),
    "g16": (16, 256),
    "g64": (64, 65536),
    **{f"g32_m{m}": (32, m) for m in COSTS},
}
PHASES = {
    "development": ("tune", "fit", "calibrate", "fit_side", "tune_wells"),
    "qualification": ("early", "check", "nuts_check"),
    "technical": ("cold", "warm", "profile"),
    "formal": ("formal",),
}


def describe(phase, task):
    """Attach planned identities. The task itself retains the stage-one schema."""
    model, i, arm = task["model"], task["replicate"], task["arm"]
    n = task.get("retained", 1024)
    category = next(k for k, phases in PHASES.items() if phase in phases)
    dimension, size = GAUSSIAN.get(model, (2, 3020) if model.startswith("w") else (130, 128))
    # All four controlled costs share the same G32 initial state and MH tape.
    # Qualifications 1 and 2 keep distinct tapes, including the deferred arms
    # that use exactly the same inputs as the first 24 checks.
    family = "g32" if model.startswith("g32_m") else model
    namespace = phase if category == "development" else category
    group = f"{namespace}/{family}/{i:02d}"
    force = phase == "calibrate" and arm in WINDOWS
    probe = force or arm in ("probe_only", "first_use", "short_race")
    nuts = task["kernel"] == "nuts"
    return dict(
        **task,
        phase=phase,
        category=category,
        dimension=dimension,
        size=size,
        budget=n,
        initial_group=group,
        mh_tape=None if nuts or arm == "probe_only" else group + "/mh",
        mh_prefix=0 if nuts or arm == "probe_only" else n + 512,
        probe_tape=group + "/probe64" if probe else None,
        forced_preprobe=force,
        nuts_stream=f"{group}/nuts/{n}" if nuts else None,
    )


def block(phase, models, budgets, reps, arms, *, nuts=False, tech=False):
    for model, n, i in product(models, budgets, reps):
        devices = ("cuda",) if tech else ("cpu",) if nuts else DEVICES
        kernels = ("mala",) if tech else ("nuts",) if nuts else KERNELS
        for device, kernel, arm in product(devices, kernels, arms):
            # Count the early cells exactly once while completing their input blocks.
            if phase == "check" and n == 1024 and i == 1 and model in plan.CHECKS and arm in plan.ARMS:
                continue
            for backend in ("eager", "inductor") if tech else ("eager",):
                key = f"{phase}-{model}-{n}-{i:02d}-{device}-{kernel}-{arm}"
                task = dict(
                    id=key, model=model, kernel=kernel, device=device, arm=arm, retained=n, replicate=i
                )
                if tech:
                    task.update(id=key + "-" + backend, backend=backend)
                yield describe(phase, task)


def tasks():
    for row in plan.tuning():
        yield describe("tune", row)
    for row in plan.checks():
        yield describe("early", row)

    for i, kernel in product(range(1, 4), KERNELS):
        for j, coeff in enumerate(plan.CANDIDATES[kernel], 1):
            yield describe(
                "tune_wells",
                dict(
                    id=f"t-wells_proxy-{kernel}-{i}-{j}",
                    model="wells_proxy",
                    replicate=i,
                    kernel=kernel,
                    device="cpu",
                    arm="sequential",
                    coefficient=coeff,
                    step_size=coeff / 2 ** (0.5 if kernel == "rwm" else 1 / 3),
                ),
            )

    dev = (*CORNERS, "logistic", "wells_proxy")
    fit = ("sequential", "w32")
    yield from block("fit", dev, [1024], range(1, 4), fit)
    yield from block("calibrate", dev, [1024], range(1, 10), ("probe_only", "sequential", *WINDOWS))
    yield from block("fit_side", CORNERS, [256, 4096], range(1, 4), fit)
    yield from block("fit_side", ["logistic"], [4096], range(1, 4), fit)
    yield from block("check", ["g16", "g64", "logistic_check", "wells_check"], [1024], [1, 2], MAIN)
    yield from block("check", ["g16", "g64"], [256, 4096], [1, 2], SIDE)
    yield from block("check", ["logistic_check"], [4096], [1, 2], SIDE)
    yield from block("nuts_check", ["logistic_check"], [1024, 4096], [1], ["nuts"], nuts=True)

    for phase in PHASES["technical"]:
        yield from block(phase, ["g128", "logistic"], [1024], range(1, 4), fit, tech=True)

    gaussian = [f"g32_m{m}" for m in COSTS]
    for n in (1024, 256, 4096):
        models = [*gaussian, "logistic_formal", "w1"] if n == 1024 else [gaussian[0], gaussian[-1]]
        if n == 4096:
            models.append("logistic_formal")
        for i in range(1, 33):
            yield from block("formal", models, [n], [i], MAIN if n == 1024 else SIDE)
            if n != 256:
                yield from block("formal", ["logistic_formal"], [n], [i], ["nuts"], nuts=True)


def inventory():
    rows = list(tasks())
    totals = Counter(r["category"] for r in rows)
    if totals != dict(development=1992, qualification=378, technical=72, formal=8128):
        raise ValueError("Category counts differ from the v2.1 plan")
    probes = sum(r["arm"] == "probe_only" for r in rows)
    if len({r["id"] for r in rows}) != 10570 or probes != 216:
        raise ValueError("Duplicate task or incorrect number of prediction-only calls")
    return dict(
        identity=IDENTITY,
        scope="Planning labels only. Execution order and inputs not frozen.",
        execution_authorized=False,
        calls=len(rows),
        counts=dict(totals),
        probe_only=probes,
        four_chain_calls=len(rows) - probes,
        tasks=rows,
    )


def write(destination):
    report = inventory()
    encoded = (
        json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()
    with destination.open("xb") as f:
        f.write(encoded)
    return dict(
        sha256=hashlib.sha256(encoded).hexdigest(),
        calls=report["calls"],
        counts=report["counts"],
        probe_only=report["probe_only"],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New path for the planning JSON")
    print(json.dumps(write(parser.parse_args().destination), sort_keys=True))
