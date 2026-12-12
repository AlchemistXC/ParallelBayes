"""Pure v2.1 analysis functions. No file reads, sampling, or publication.

co_primary receives the ordered 32 frozen hashes of paired initial states and
random arrays (not target data or task IDs), plus 32 records in any order.
Each record has input_sha256, complete (bool for first strategy delivery),
sequential, first_use, high_w4, high_w32, low_w4, low_w32. Times are positive
finite cold workflow seconds, or explicit None for unavailable/invalid outputs.
Keep all attempts elsewhere. Never use a later retry as a first delivery.

The caller verifies the array hashes, timing and numerical audits, and supplies
explicit flags for validation, explained missingness and robustness to missing
data. The flags are not determined by successful or fast calls.
"""

import math
import re

import numpy as np
from scipy.stats import beta, bootstrap

if __package__:
    from . import inventory
else:
    import inventory

TIMES = ("sequential", "first_use", "high_w4", "high_w32", "low_w4", "low_w32")


def condition_index():
    """One descriptor per formal MH condition in inventory order. NUTS is separate."""
    result = []
    for t in inventory.tasks():
        if t["category"] != "formal" or t["arm"] != "first_use" or t["replicate"] != 1:
            continue
        cell = {k: t[k] for k in ("model", "budget", "device", "kernel")}
        endpoint = (t["budget"], t["device"], t["kernel"]) == (1024, "cuda", "rwm")
        result.append(
            dict(
                **cell,
                planned=32,
                primary_speed=endpoint and t["model"] == "g32_m65536",
                interaction_input=endpoint and t["model"] in ("g32_m256", "g32_m65536"),
            )
        )
    return result


def _aligned(planned, rows):
    if (
        len(planned) != 32
        or any(not isinstance(k, str) or not re.fullmatch("[a-f0-9]{64}", k) for k in planned)
        or len(set(planned)) != 32
    ):
        raise ValueError("Expected 32 distinct SHA-256 input identities")
    data = {}
    for row in rows:
        key = row["input_sha256"]
        if key not in planned or key in data or type(row["complete"]) is not bool:
            raise ValueError("Unknown or duplicate input, or missing completion flag")
        values = [row[name] for name in TIMES]
        if any(
            x is not None and (type(x) not in (int, float) or not math.isfinite(x) or x <= 0)
            for x in values
        ):
            raise ValueError("Supply positive finite seconds or None")
        data[key] = [row["complete"], *values]
    if len(data) != 32:
        raise ValueError("Include one row per planned input, even for failures")
    return np.array([data[k] for k in planned], dtype=float).T


def _bands(contrasts, seed):
    # Resample input blocks together, keeping missingness in its own column.
    active = [
        i for i, x in enumerate(contrasts) if np.isfinite(x).sum() >= 20 and np.nanmin(x) < np.nanmax(x)
    ]
    result = [{}, {}]
    for level, key in ((0.975, "adjusted"), (0.95, "pointwise")):
        for row in result:
            row[key] = None
        if not active:
            continue
        ci = bootstrap(
            (contrasts[active],),
            np.nanmean,
            axis=-1,
            vectorized=True,
            method="BCa",
            confidence_level=level,
            n_resamples=9999,
            random_state=seed,
        ).confidence_interval
        for i, lo, hi in zip(active, ci.low, ci.high):
            if math.isfinite(lo) and math.isfinite(hi) and lo < hi:
                result[i][key] = (float(lo), float(hi))
    return result


def co_primary(planned, rows, *, validated, missing_explained, robust, seed=20261213):
    """CUDA/RWM at N=1024. High/low refer to 65,536/256 rows at d=32."""
    if type(seed) is not int or any(type(b) is not bool for b in (validated, missing_explained, robust)):
        raise ValueError("Specify an integer resampling seed and explicit audit flags")
    complete, seq, first, h4, h32, l4, l32 = _aligned(planned, rows)
    c = int(complete.sum())
    gain = np.where(complete == 1, np.log(seq) - np.log(first), np.nan)
    delta = (np.log(h4) - np.log(h32)) - (np.log(l4) - np.log(l32))
    speed, interaction = _bands(np.stack((gain, delta)), seed)
    for stats, contrast in ((speed, gain), (interaction, delta)):
        valid = np.isfinite(contrast)
        m = int(valid.sum())
        stats.update(
            pairs=m,
            estimate=float(contrast[valid].mean()) if m else None,
            missing=[k for k, ok in zip(planned, valid) if not ok],
        )
        stats["eligible"] = bool(
            validated and m >= 31 and stats["adjusted"] and (m == 32 or (missing_explained and robust))
        )
    if speed["estimate"] is not None:
        speed["estimate"] = math.exp(speed["estimate"])
    for key in ("adjusted", "pointwise"):
        if speed[key]:
            speed[key] = tuple(map(math.exp, speed[key]))
    speed.update(
        complete=c,
        completeness_lower=float(beta.ppf(0.05, c, 33 - c)) if c else 0.0,
        mean_seconds_saved=float(np.mean((seq - first)[np.isfinite(gain)])) if speed["pairs"] else None,
    )
    speed["recommended"] = bool(c >= 31 and speed["eligible"] and speed["adjusted"][0] > 1.10)
    speed["label"] = (
        "insufficient_evidence"
        if not speed["eligible"]
        else "recommended"
        if speed["recommended"]
        else "benefit_not_established"
    )
    limits = interaction["adjusted"]
    interaction["label"] = (
        "insufficient_evidence"
        if not interaction["eligible"]
        else "positive"
        if limits[0] > 0
        else "negative"
        if limits[1] < 0
        else "undetermined"
    )
    return dict(
        planned=32,
        seed=seed,
        resamples=9999,
        adjusted_level=0.975,
        pointwise_level=0.95,
        validated=validated,
        missing_explained=missing_explained,
        robust=robust,
        speed=speed,
        interaction=interaction,
    )
