"""Pre-freeze v2.1 campaign. Inventory labels do not release formal inputs.

All draws use saved four-chain arrays. Existing qualification prefixes are
extended on the time axis only; a new shape passed to a four-chain RNG would
silently change the starting offset of chains 2, 3 and 4.
"""

import hashlib
import math
import os
import shutil
import uuid
from collections import Counter, defaultdict
from functools import lru_cache
from importlib import util
from itertools import accumulate, pairwise
from pathlib import Path
from statistics import mean

if __package__:
    from . import inventory, plan, policy
else:
    import inventory
    import plan
    import policy

VERSION = inventory.IDENTITY + "/phase2-travel"
_BATCH_SIZES = (
    24,
    6,
    12,
    36,
    30,
    48,
    32,
    32,
    16,
    *(24 for _ in range(15)),
    *(28 for _ in range(54)),
    16,
    16,
    16,
    16,
    16,
    16,
    8,
)
BATCH_ENDS = tuple(accumulate(_BATCH_SIZES))
TOTAL = BATCH_ENDS[-1]
_DEVELOPMENT = (*inventory.CORNERS, "logistic", "wells_proxy")
_CHECKS = ("g16", "g64", "logistic_check", "wells_check")
_SIDE = tuple((m, n) for m in inventory.CORNERS for n in (256, 4096)) + (
    ("logistic", 4096),
)
_TAPE = ("noise", "log_uniform", "directions")
_PRIOR = {
    "g16-1": "b5f4a85244d10398b1b35a833fde99317fe02c7d5986e1c5b7ff23298345960d",
    "g16-2": "7d604793a9a3ca4de2d96943645485fac154795d04eb07994de45601dc3701ea",
    "g64-1": "905f6c2be222f158544302383e3e51c0b19255e8b98fecba81845f737fad794f",
    "g64-2": "d4c380673308a486a31e7a621b31e93c7add55436e6d389cd2c5af1adef96e10",
    "logistic_check-1": "1239a00b25712297ed653edd04eb48273fdcacbae12ef79558265f39a0e631f1",
    "logistic-1": "0640d12d860769e17b3b507db69bf0514c41a4cc6ff41676a67a513a26c2a48c",
    "g8-1": "c20eb1b1b548a642d7e69c23c44a3294258252f0350ad1b6950a2a6e5cefbdf7",
    "g128-1": "e4ee1549babf94d4f8c3ad4e4b855504538c8644bba3a25b5c079f2c020959db",
}


def remaining():
    """All 10,414 outstanding rows, including unimplemented and sealed stages."""
    rows = [
        t
        for t in inventory.inventory()["tasks"]
        if not (
            t["phase"] in ("tune", "early")
            or (
                t["phase"] == "check"
                and t["model"] in ("g16", "g64")
                and t["budget"] == 1024
                and t["kernel"] == "mala"
                and t["arm"] in ("sequential", *inventory.WINDOWS)
            )
        )
    ]
    if Counter(x["category"] for x in rows) != {
        "development": 1902,
        "qualification": 312,
        "technical": 72,
        "formal": 8128,
    }:
        raise ValueError("Unexpected remaining tasks")
    return rows


def _batch(t):
    phase, m, n, i = t["phase"], t["model"], t["budget"], t["replicate"]
    if phase == "check":
        if t["arm"] in ("first_use", "short_race"):
            return (79 if n == 1024 else 83) + _CHECKS.index(m)
        if n != 1024:
            return 7 + _CHECKS.index(m)
        return {"g16": 1, "g64": 1 + i, "logistic_check": 4, "wells_check": 6}[m]
    if phase == "tune_wells":
        return 5
    if phase == "fit":
        return 10 + _DEVELOPMENT.index(m)
    if phase == "fit_side":
        return 16 + _SIDE.index((m, n))
    if phase == "calibrate":
        return 25 + 9 * _DEVELOPMENT.index(m) + i - 1
    raise ValueError("Outside the pre-freeze MH campaign")


def _coefficient(t, coeff):
    return {
        "coefficient": coeff,
        "step_size": (
            None
            if coeff is None
            else coeff / t["dimension"] ** (0.5 if t["kernel"] == "rwm" else 1 / 3)
        ),
    }


@lru_cache(maxsize=1)
def _ordered():
    # All calibration predictions in a block precede any of its measured arms.
    groups = defaultdict(list)
    for t in remaining():
        if t["phase"] not in ("tune_wells", "fit", "fit_side", "calibrate", "check"):
            continue
        m, k = t["model"], t["kernel"]
        c = t.get("coefficient")
        if not m.startswith("wells"):
            c = 1.4 if k == "mala" else 3.6 if m.startswith("logistic") else 2.4
        t.update(
            campaign=VERSION,
            batch=_batch(t),
            retained=t["budget"],
            **_coefficient(t, c),
        )
        rep = t["replicate"]
        dev, ker = inventory.DEVICES.index(t["device"]), inventory.KERNELS.index(k)
        groups[
            (
                t["batch"],
                t["arm"] != "probe_only",
                rep,
                t["budget"],
                (dev + rep - 1) % 2,
                (ker + rep - 1) % 2,
            )
        ].append(t)
    rows = []
    for key, group in sorted(groups.items()):
        # Input rotations cycle through arm positions, separately by device and kernel.
        _, _, rep, _, dev, ker = key
        j = (rep - 1 + 2 * dev + ker) % len(group)
        rows.extend(group[j:] + group[:j])
    if Counter(t["batch"] for t in rows) != dict(enumerate(_BATCH_SIZES, 1)):
        raise ValueError("Unexpected batch membership")
    return {t["id"]: t for t in rows}


def tasks():
    return [t.copy() for t in _ordered().values()]


def _expected(task):
    t = _ordered().get(task["id"])
    if t is None:
        raise ValueError("Not an executable development or qualification task")
    return t


def _digest(d):
    return (
        isinstance(d, str) and len(d) == 64 and all(c in "0123456789abcdef" for c in d)
    )


def validate(task, *, portable=False):
    """Verify all static fields, and the schema of controller-bound dynamic fields."""
    t = _expected(task).copy()
    if t["coefficient"] is None:
        c = task.get("coefficient")
        if c not in plan.CANDIDATES[t["kernel"]]:
            raise ValueError("Unknown wells step size")
        t.update(_coefficient(t, c))
    if portable and math.isclose(t["step_size"], task["step_size"], rel_tol=1e-15):
        t["step_size"] = task["step_size"]
    if not _digest(task.get("input_sha256")):
        raise ValueError("Invalid input digest")
    t.update(input_sha256=task["input_sha256"], probe_sha256=None)
    if t["probe_tape"]:
        if (
            not _digest(task.get("probe_sha256"))
            or task["probe_sha256"] == task["input_sha256"]
        ):
            raise ValueError("Invalid probe digest")
        t["probe_sha256"] = task["probe_sha256"]
    if t["arm"] in ("first_use", "probe_only") or t["forced_preprobe"]:
        try:
            costs = policy.Costs(**task["costs"])
        except (KeyError, TypeError) as e:
            raise ValueError("Missing or malformed fitted costs") from e
        if costs.retained != t["budget"]:
            raise ValueError("Fitted budget mismatch")
        t["costs"] = task["costs"]
    if t["arm"] == "first_use":
        p = task.get("penalty")
        if p != "inf" and (
            type(p) not in (int, float) or not math.isfinite(p) or p < 0
        ):
            raise ValueError("Invalid calibration discount")
        t["penalty"] = p
    if t != task or any(type(t[k]) is not type(task[k]) for k in t):
        raise ValueError("Changed v2.1 assignment")


def select_wells(results):
    """Mirror the first-stage ESJD rule. Callers must seal and recheck this lock."""
    tuned = [t for t in _ordered().values() if t["phase"] == "tune_wells"]
    if set(results) != {t["id"] for t in tuned}:
        raise ValueError("Expected all 30 wells candidates")
    seen = {}
    for t in tuned:
        r = results[t["id"]]
        task = r["task"]
        validate(task, portable=True)
        if (
            task["id"] != t["id"]
            or r["status"] != "completed"
            or r["audit"]["passed"] is not True
            or not math.isfinite(r["esjd"])
            or r["esjd"] < 0
            or not all(
                type(r[k]) is bool for k in ("moved_all_chains", "primary_nonconstant")
            )
        ):
            raise ValueError("Invalid wells candidate")
        if (
            seen.setdefault(t["replicate"], task["input_sha256"])
            != task["input_sha256"]
        ):
            raise ValueError("Mismatched wells tuning inputs")
    if len(set(seen.values())) != 3:
        raise ValueError("Wells tuning replicates overlap")
    selected, grid, review = {}, {}, []
    for k, candidates in plan.CANDIDATES.items():
        rows = []
        for c in candidates:
            reps = [
                results[t["id"]]
                for t in tuned
                if t["kernel"] == k and t["coefficient"] == c
            ]
            stalled = [
                r["task"]["id"]
                for r in reps
                if not (r["moved_all_chains"] and r["primary_nonconstant"])
            ]
            rows.append(
                {
                    "coefficient": c,
                    "score": mean(r["esjd"] for r in reps),
                    "eligible": not stalled,
                    "stalled": stalled,
                }
            )
        grid[k] = rows
        eligible = [row for row in rows if row["eligible"]]
        if not eligible:
            review.append(f"wells/{k}: no eligible coefficient")
            continue
        winner = max(eligible, key=lambda x: (x["score"], -x["coefficient"]))
        scores = [row["score"] for row in eligible]
        rising = all(x < y for x, y in pairwise(scores))
        falling = all(x > y for x, y in pairwise(scores))
        if (
            len(eligible) < 2
            or (winner is rows[0] and falling)
            or (winner is rows[-1] and rising)
        ):
            review.append(f"wells/{k}: examine grid boundary")
        selected[k] = winner["coefficient"]
    return {"version": VERSION, "selected": selected, "grid": grid, "review": review}


@lru_cache(maxsize=1)
def _models():
    """Extend only a private module instance, leaving every old validator intact."""
    spec = util.spec_from_file_location(
        "_travel_models", Path(__file__).with_name("models.py")
    )
    m = util.module_from_spec(spec)
    spec.loader.exec_module(m)
    for name, code in (("g8_high", 14), ("g128_high", 15)):
        m._IDS[name] = code
        m._GAUSSIANS[name] = inventory.GAUSSIAN[name]
    return m


def _target_name(model):
    if model not in _DEVELOPMENT + _CHECKS:
        raise ValueError("Formal or unplanned target")
    return "wells_proxy" if model == "wells_check" else model


def torch_model(model, arrays, device):
    return _models().torch_model(_target_name(model), arrays, device)


def coordinates(model, arrays, u):
    return _models().coordinates(_target_name(model), arrays, u)


def _dimension(model):
    return _models()._dimension(_target_name(model))


def replay(model, arrays, kernel, step_size):
    """Carry each reference chain's own terminal value across 1,536-step segments."""
    import numpy as np

    m = _target_name(model)
    n = arrays["noise"].shape[1]
    if not 1 <= n <= 4608 or any(arrays[k].shape[1] != n for k in _TAPE):
        raise ValueError("Invalid replay budget")
    if n <= 1536:
        return _models().replay(m, arrays, kernel, step_size)
    initial, blocks = arrays["initial"], []
    for offset in range(0, n, 1536):
        part = dict(arrays, initial=initial)
        part.update({k: arrays[k][:, offset : offset + 1536] for k in _TAPE})
        path, events = _models().replay(m, part, kernel, step_size)
        blocks.append((path, events))
        initial = path[:, -1].copy()
    return tuple(np.concatenate(vals, axis=1) for vals in zip(*blocks))


def _sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def paths(root, task):
    """Resolve names using only the fixed ID index, never a user-provided path."""
    t = _expected(task)
    name = t["initial_group"].replace("/", "-") + f"-{t['budget']}.npz"
    main = Path(root) / "inputs" / name
    return {
        "inputs": main,
        "probe": main.with_suffix(".probe.npz") if t["probe_tape"] else None,
    }


def bind(task, paths, *, wells=None, costs=None, penalty=None):
    t = _expected(task)
    if task != t:
        raise ValueError("Changed unbound assignment")
    result = dict(
        t,
        input_sha256=_sha(paths["inputs"]),
        probe_sha256=_sha(paths["probe"]) if paths["probe"] else None,
    )
    if t["coefficient"] is None:
        if not wells or wells["version"] != VERSION or wells["review"]:
            raise ValueError("Missing or disputed wells step-size lock")
        result.update(_coefficient(t, wells["selected"][t["kernel"]]))
    if costs is not None:
        result["costs"] = costs
    if penalty is not None:
        result["penalty"] = penalty
    validate(result)
    return result


def _historical(source, previous, model, replicate):
    """Get the one stage-one data set or the exact previously issued input."""
    key = f"{model}-{replicate}" if model in ("g16", "g64") else f"{model}-1"
    if key not in _PRIOR:
        return None
    tree = (
        Path(previous) if model in ("g16", "g64") else Path(source) / "prior/original"
    )
    path = tree / "inputs" / (key + ".npz")
    if _sha(path) != _PRIOR[key]:
        raise ValueError("Changed historical input " + key)
    return path


def _arrays(t, earlier, probe):
    import numpy as np

    model = t["model"]
    d, i = t["dimension"], t["replicate"]
    length = 64 if probe else 512 + t["budget"]
    # A stable per-phase address. Repeated budgets share each chain's prefix.
    group = t["initial_group"]
    material = hashlib.sha256((VERSION + "/" + group).encode("ascii")).digest()

    def rng(addr):
        return np.random.default_rng(
            np.random.SeedSequence([int.from_bytes(material, "big"), addr])
        )

    if earlier is not None:
        with np.load(earlier, allow_pickle=False) as z:
            saved = {k: z[k] for k in z.files}
        a = {k: v for k, v in saved.items() if k not in _TAPE and k != "initial"}
    else:
        # Each synthetic wells data set is fixed across all its input blocks.
        data = np.random.default_rng([20261223, 2102, int(model == "wells_check")])
        a = _models()._target(_target_name(model), data)
    prefix = (
        earlier is not None
        and t["phase"] == "check"
        and (model in ("g16", "g64") or (model == "logistic_check" and i == 1))
    )
    a["initial"] = saved["initial"] if prefix else rng(0).standard_normal((4, d))
    span = 64 if probe else 4608
    shape = (4, span, d)
    start = 10 if probe else 20
    a.update(
        noise=rng(start).standard_normal(shape),
        log_uniform=np.log1p(-rng(start + 1).random(shape[:2])),
        directions=(2 * rng(start + 2).integers(0, 2, shape) - 1).astype(float),
    )
    for key in _TAPE:
        if prefix and not probe:
            a[key][:, :1536] = saved[key]
        a[key] = np.ascontiguousarray(a[key][:, :length])
    return a


def _verify_arrays(path, arrays, *, portable):
    import numpy as np

    with np.load(path, allow_pickle=False) as z:
        if sorted(z.files) != sorted(arrays):
            raise ValueError("Unexpected v2.1 input fields")
        for k, v in arrays.items():
            actual = z[k]
            if v.dtype != actual.dtype or v.shape != actual.shape:
                raise ValueError("Unexpected v2.1 input format")
            # Only synthetic cosine targets may differ in the last bits across hosts.
            if (
                portable
                and k in ("design", "response")
                and np.allclose(v, actual, rtol=1e-13, atol=1e-14)
            ):
                continue
            if actual.tobytes() != v.tobytes():
                raise ValueError("Unexpected v2.1 input array: " + k)


# Each NPZ is shared by multiple task IDs. Verify once per process and rehash
# on every reuse. On restart repeat array checks, including before read-only use.
_checked = {}


def prepare_inputs(root, source, previous, task, *, write=True):
    t = _expected(task)
    return _prepare(paths(root, t), source, previous, t, write)


@lru_cache(maxsize=1)
def _technical():
    return {t["id"]: t for t in remaining() if t["category"] == "technical"}


def technical_inputs(root, first, prior, row, write=True):
    """Separate developer test stream, common to both backends and all three phases."""
    t = _technical().get(row["id"])
    if (
        t is None
        or row != t
        or t["probe_tape"]
        or t["model"] not in ("g128", "logistic")
    ):
        raise ValueError("Unexpected technical assignment")
    path = Path(root) / "inputs" / (t["initial_group"].replace("/", "-") + "-1024.npz")
    _prepare({"inputs": path}, first, prior, t, write)
    return path


def _prepare(files, source, previous, t, write):
    import numpy as np

    for kind, path in files.items():
        if path is None:
            continue
        if path.is_symlink():
            raise ValueError("Symlink in input set")
        cache = (
            path.absolute(),
            Path(source).absolute(),
            Path(previous).absolute(),
            write,
        )
        if cache in _checked:
            if _sha(path) != _checked[cache]:
                raise ValueError("Changed assigned input")
            continue
        earlier = _historical(source, previous, t["model"], t["replicate"])
        copy = (
            earlier is not None
            and kind == "inputs"
            and t["phase"] == "check"
            and t["budget"] == 1024
            and (t["model"] in ("g16", "g64") or t["replicate"] == 1)
        )
        arrays = None if copy else _arrays(t, earlier, kind == "probe")
        if not path.exists():
            if not write:
                raise ValueError("Missing sealed input")
            path.parent.mkdir(exist_ok=True, parents=True)
            tmp = path.with_suffix("." + uuid.uuid4().hex + ".tmp")
            with tmp.open("xb") as f:
                if copy:
                    with earlier.open("rb") as prior:
                        shutil.copyfileobj(prior, f)
                else:
                    np.savez(f, **arrays)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        if copy:
            if _sha(path) != _sha(earlier):
                raise ValueError("Historical input must be copied exactly")
        else:
            _verify_arrays(path, arrays, portable=not write and earlier is None)
        _checked[cache] = _sha(path)
    return files
