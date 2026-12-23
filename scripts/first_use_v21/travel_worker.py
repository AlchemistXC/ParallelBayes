"""One v2.1 synthetic development/qualification worker. No formal dispatch.

Only the three independent 64-step probes and five explicitly truncated
one-round cost measurements may precede a policy decision. A probe-only
worker never opens the main NPZ. Full-path auditing follows the delivery clock.
"""

import argparse
import hashlib
import json
import math
import sys
import traceback
from pathlib import Path
from time import perf_counter_ns as clock

import numpy as np
import policy
import torch
import travel_plan as plan
import worker as base
from parallelbayes.reference import fingerprint
from parallelbayes.torch_backend.executors import execute as execute_round
from parallelbayes.torch_backend.kernels import transition
from parallelbayes.torch_backend.sampling import settings


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def arrays(path):
    with np.load(path, allow_pickle=False) as data:
        return {k: data[k] for k in data.files}


def tape(data):
    return {k: data[k] for k in base.TAPE}


def budget(task):
    return task["budget"] + base.DISCARD


def config(task, data, arm, n):
    width = 1 if arm == "sequential" else int(arm[1:])
    executor = "online_picard" if task["kernel"] == "rwm" else "quasi_deer"
    return {
        "device": task["device"],
        "kernel": task["kernel"],
        "executor": "sequential" if width == 1 else executor,
        "step_size": task["step_size"],
        "window": width,
        "initial": data["initial"],
        "draws": n,
        "chains": 4,
        "max_iter": n if task["kernel"] == "rwm" else 2048,
        "atol": 1e-10,
        "rtol": 1e-10,
        "on_failure": "error",
        "audit": False,
    }


def variables(model, data, retained):
    # Identical transformations to the corresponding cheap development models.
    alias = {"wells_check": "wells_proxy", "g8_high": "g8", "g128_high": "g128"}
    return base.variables(alias.get(model, model), data, retained)


def audit(task, data, path, accept):
    """Apply the original v2.1 oracle checks, including signed zero on rejection."""
    model = task["model"]
    reference, events = plan.replay(model, data, task["kernel"], task["step_size"])
    require(
        path.dtype == np.float64
        and accept.dtype == np.bool_
        and path.shape == reference.shape
        and accept.shape == events.shape
        and np.isfinite(path).all()
        and np.isfinite(reference).all(),
        "Invalid trajectory",
    )
    previous = np.concatenate((data["initial"][:, None], path[:, :-1]), axis=1)
    bad = np.any(
        previous[~accept].view(np.uint64) != path[~accept].view(np.uint64), axis=-1
    )
    mismatches, rejects = int(np.count_nonzero(events != accept)), int(bad.sum())

    def error(x, y):
        return float(np.max(np.abs(x - y) / (1e-8 + 1e-8 * np.abs(y))))

    u = error(path, reference)
    q = error(
        plan.coordinates(model, data, path), plan.coordinates(model, data, reference)
    )
    return {
        "passed": not (mismatches or rejects) and u <= 1 and q <= 1,
        "oracle": "independent_numpy",
        "checked_transitions": accept.size,
        "normalized_u": u,
        "normalized_q": q,
        "max_normalized_error": max(u, q),
        "acceptance_mismatches": mismatches,
        "rejected": int(np.count_nonzero(~accept)),
        "rejection_self_transition_mismatches": rejects,
    }


def one_round(task, target, data, arm):
    """One synchronized executor round on the probe prefix. Never a sample.

    Limit the executor to one iteration on exactly one window. Status 1 means
    the deliberate truncation, not a successful solution of the whole window.
    """
    width = int(arm[1:])
    c = settings(dict(config(task, data, arm, width), max_iter=1))
    device = target.device
    x = [data["initial"], *(data[key][:, :width] for key in base.TAPE)]
    tensors = [torch.tensor(v, dtype=torch.float64, device=device) for v in x]
    step = transition(target.log_density, task["kernel"])
    base.sync(device)
    begin = clock()
    _, _, diag = execute_round(step, *tensors, c)
    base.sync(device)
    return {"seconds": (clock() - begin) / 1e9, "diagnostics": diag}


def check_diag(task, diag):
    require(
        diag["tensor_dtype"] == "torch.float64"
        and diag["tensor_device"] == ("cpu" if task["device"] == "cpu" else "cuda:0"),
        "Unexpected sampler device or precision",
    )


def check_round(task, arm, row):
    diag = row["diagnostics"]
    check_diag(task, diag)
    points = 4 * int(arm[1:])
    mala = task["kernel"] == "mala"
    require(
        diag["jvp_evals"] == (points if mala else 0)
        and diag["forward_evals"]
        in ((2 * points, 3 * points) if mala else (2 * points,))
        and diag["status"] in (0, 1)
        and diag["iterations"] == len(diag["rounds"]) == 1
        and math.isfinite(diag["residual"])
        and 0 < row["seconds"] < math.inf,
        "Invalid single-round cost measurement",
    )


def run_path(task, target, data, arm, n, key, pending):
    c = config(task, data, arm, n)
    out = base.sample(target, c, tape(data))
    diag = out["diagnostics"]
    path = (
        out["unconstrained"]
        if out["status"] == "completed"
        else out["failed_trajectory"]
    )
    pending[key] = (path, out["accept"], diag)
    row = {
        "sample_seconds": out["timing"]["sample"],
        "timing": out["timing"],
        "rounds": diag["iterations"],
        "memory": out["memory"],
        "fallback": out["fallback"],
        "tape_sha256": out["tape_sha256"],
        "stopping_reason": out["stopping_reason"],
        "target_id": out["target_id"],
        "executor": c["executor"],
        "window": c["window"],
        "transform_error": out["transform_error"],
    }
    return row, out["status"] == "completed" and not out["fallback"]


def decide(task, probe):
    """Reproducible only from frozen costs and independent short measurements."""
    arm = task["arm"]
    if arm == "first_use":
        penalty = math.inf if task["penalty"] == "inf" else task["penalty"]
        costs = policy.Costs(**task["costs"])
        screen = policy.first_use(costs, penalty)
        if screen["choice"] is not None:
            require(probe is None, "Screened strategy must not pay for probes")
            return screen
    if (
        arm not in ("first_use", "short_race", "probe_only")
        and not task["forced_preprobe"]
    ):
        require(probe is None, "Unexpected direct-arm probe")
        return None
    require(
        probe is not None and set(probe["paths"]) == set(policy.RACE),
        "Incomplete probe",
    )
    paths, micro = probe["paths"], probe["micro"]
    paid = probe["paid_seconds"]
    samples = {key: row["sample_seconds"] for key, row in paths.items()}
    require(
        sum(samples.values()) + sum(row["seconds"] for row in micro.values()) <= paid,
        "Probe expense omits measured work",
    )
    if arm == "short_race":
        require(not micro, "Race must not use one-round timings")
        result = policy.short_race(samples, paid_seconds=paid)
    else:
        costs = policy.Costs(**task["costs"])
        require(costs.retained == task["budget"], "Wrong forecast budget")
        require(set(micro) == set(policy.WINDOWS), "Incomplete microbenchmarks")
        for key, row in micro.items():
            check_round(task, key, row)
        kwargs = {
            "paid_seconds": paid,
            "sequential_64_seconds": samples["sequential"],
            "rounds": {k: paths[k]["rounds"] for k in ("w8", "w32")},
            "round_seconds": {k: v["seconds"] for k, v in micro.items()},
        }
        if arm == "first_use":
            result = policy.first_use(costs, penalty, **kwargs)
        else:
            seq, rows = policy.predict(costs, **kwargs)
            result = {
                "choice": None if arm == "probe_only" else arm,
                "reason": "forced",
                "paid_seconds": paid,
                "baseline_seconds": seq,
                "windows": rows,
            }
    require(result["reason"] != "failed_probe", "Failed pre-freeze probe")
    return result


def target_id(task, data):
    model = task["model"]
    if model == "wells_check":
        model = "wells_proxy"
    digests = {
        k: hashlib.sha256(np.ascontiguousarray(x)).hexdigest()
        for k, x in data.items()
        if k not in base.TAPE and k != "initial"
    }
    return fingerprint(
        {
            "kind": model,
            "coordinate_id": "first-use-v2.1-u-" + model,
            "dimension": task["dimension"],
            "data_sha256": digests,
            "scope": "synthetic_development",
        }
    )


def probe_summary(accept, diag, executor, window):
    n = 64
    blocks = list(base.confirmation_blocks(diag, executor, n, window, 4))
    return {
        "steps_per_chain": n,
        "weighted_rounds": diag["iterations"],
        "progress_per_round": n / diag["iterations"],
        "partial_width_rounds": sum(k for _, _, k, w in blocks if w < window),
        "acceptance_by_chain": accept.mean(axis=1).tolist(),
        "longest_rejection_by_chain": [
            int(np.diff(np.r_[-1, np.flatnonzero(x), n]).max() - 1) for x in accept
        ],
    }


def verify_path(task, data, arm, work, key, row, *, checking):
    n = 64 if key else budget(task)
    c = config(task, data, arm, n)
    saved = arrays(work / (key + "path.npz"))
    path, accept = saved["path"], saved["accept"]
    diag = read(work / (key + "diagnostics.json"))
    check_diag(task, diag)
    require(
        path.shape == (4, n, task["dimension"])
        and accept.shape == (4, n)
        and row["target_id"] == target_id(task, data)
        and row["window"] == c["window"]
        and row["executor"] == c["executor"]
        and row["rounds"] == diag["iterations"]
        and row["fallback"] is False
        and row["stopping_reason"] == "output_standard_met"
        and row["transform_error"] is None
        and row["tape_sha256"] == base.tape_hash(tape(data))
        and 0 < row["sample_seconds"] == row["timing"]["sample"] < math.inf,
        "Path contract",
    )
    summary = probe_summary if key else base.segment_summary
    segments = summary(accept, diag, c["executor"], c["window"])
    report = audit(task, data, path, accept)
    if checking:
        old = row["audit"]
        require(
            old["max_normalized_error"]
            == max(old["normalized_u"], old["normalized_q"]),
            "Inconsistent audit maximum",
        )
        for k, v in report.items():
            # A fresh NumPy oracle may round differently on another CPU.
            if k not in ("normalized_q", "normalized_u", "max_normalized_error"):
                require(old[k] == v, "Replayed path audit differs")
            else:
                require(0 <= old[k] <= 1, "Invalid original audit")
        require(row["segments"] == segments, "Changed progress or acceptance summary")
    else:
        row.update(audit=report, segments=segments)
    require(report["passed"], "NumPy oracle disagrees with trajectory")
    return path, accept, report


def compare_decision(saved, fresh):
    """Permit only roundoff in the arithmetic. The chosen executor must agree."""
    if isinstance(fresh, dict):
        require(
            isinstance(saved, dict) and saved.keys() == fresh.keys(),
            "Decision keys differ",
        )
        for key, item in fresh.items():
            compare_decision(saved[key], item)
    elif type(fresh) is float:
        require(
            math.isclose(saved, fresh, abs_tol=0, rel_tol=1e-13),
            "Decision values differ",
        )
    else:
        require(saved == fresh, "Different strategy decision")


def check_probe(task, inputs, work, result, *, checking):
    probe = result.get("probe")
    selection = decide(task, probe)
    if selection is None:
        require(
            "decision" not in result
            and "prediction" not in result
            and not (work / "decision-lock.json").exists(),
            "Spurious decision",
        )
        return task["arm"], {}, None
    decision = read(work / "decision.json")
    lock = read(work / "decision-lock.json")
    until = (
        result["delivery_end_ns"]
        if task["arm"] == "probe_only"
        else result["main_read_ns"]
    )
    require(
        lock["sha256"] == result["decision_sha256"] == sha(work / "decision.json")
        and decision == result["decision"]
        and lock["id"] == task["id"]
        and result["session_start_ns"]
        <= lock["sealed_ns"]
        <= until
        <= result["delivery_end_ns"],
        "Decision seal or timing",
    )
    compare_decision(decision, selection)
    if selection["reason"] == "forced":
        require(
            result["prediction"]
            == {k: d["speedup"] for k, d in decision["windows"].items()},
            "Prediction vector changed",
        )
    if probe is None:
        return selection["choice"], {}, None
    require(
        probe["paid_seconds"] <= result["session_seconds"]
        and probe["paid_seconds"] == decision["paid_seconds"],
        "Probe time outside session",
    )
    source = inputs.with_suffix(".probe.npz")
    require(sha(source) == task["probe_sha256"], "Changed probe input")
    data = arrays(source)
    audits = {}
    for arm, row in probe["paths"].items():
        _, _, audits[arm] = verify_path(
            task, data, arm, work, "probe-" + arm + "-", row, checking=checking
        )
    return selection["choice"], audits, data


def verify(task, inputs, work, result, *, checking):
    arm, probes, probe = check_probe(task, inputs, work, result, checking=checking)
    if arm is None:
        require(
            task["arm"] == "probe_only"
            and not (work / "path.npz").exists()
            and result["main_read_ns"] is None
            and not (work / "r-diagnostics").exists(),
            "Prediction-only task ran a main chain",
        )
        return {"audit": None, "probes": probes, "variables": None}
    require(
        result["session_start_ns"]
        <= result["main_read_ns"]
        <= result["sample_call_ns"]
        < result["delivery_end_ns"],
        "Inconsistent main call time",
    )
    require(sha(inputs) == task["input_sha256"], "Changed main input")
    data = arrays(inputs)
    if probe is not None:
        require(data.keys() == probe.keys(), "Probe input schema differs")
        for k, a in data.items():
            frozen = probe[k]
            if k in base.TAPE:
                require(
                    not np.array_equal(a[:, :64], frozen),
                    "Main prefix reused for probe",
                )
            else:
                require(
                    a.shape == frozen.shape
                    and a.dtype == frozen.dtype
                    and a.tobytes() == frozen.tobytes(),
                    "Probe data or start differs",
                )
        require(
            all(
                p["target_id"] == result["target_id"]
                for p in result["probe"]["paths"].values()
            ),
            "Probe and main target fingerprints differ",
        )
    path, accept, report = verify_path(
        task, data, arm, work, "", result, checking=checking
    )
    values, names = variables(task["model"], data, path[:, base.DISCARD :])
    jumps = np.diff(path[:, base.DISCARD - 1 :], axis=1)
    primary = names.index("beta") if task["model"].startswith("wells") else 0
    summary = {
        "esjd": float(np.mean(jumps**2)),
        "moved_all_chains": bool(np.any(jumps != 0, axis=(1, 2)).all()),
        "primary_nonconstant": bool((np.ptp(values[..., primary], axis=0) > 0).all()),
        "acceptance_rate": float(accept[:, base.DISCARD :].mean()),
    }
    if task["phase"] in ("fit", "fit_side"):
        startup = (result["sample_call_ns"] - result["started_ns"]) / 1e9 + result[
            "timing"
        ]["input"]
        delivery = result["end_to_end_seconds"] - startup - result["sample_seconds"]
        require(
            0 < startup < math.inf and 0 < delivery < math.inf, "Clock decomposition"
        )
        summary["fit_costs"] = [
            startup,
            delivery,
            result["sample_seconds"] / budget(task),
        ]
    if checking:
        for k, v in summary.items():
            compare_decision(result[k], v)
    else:
        result.update(summary)
    return {"audit": report, "probes": probes, "variables": (values, names)}


def recheck(task, inputs, work):
    """Read-only. Return rederived variables to the parent for independent R verification."""
    plan.validate(task, portable=True)
    result = read(work / "result.json")
    require(
        result["task"] == task and result["status"] == "completed",
        "Incomplete or wrong task",
    )
    end, start, issued = (
        result["delivery_end_ns"],
        result["session_start_ns"],
        result["started_ns"],
    )
    if task["device"] == "cuda":
        require(
            result["cuda_device"] == "cuda:0"
            and result["cuda_allocator_fraction"] == 0.8,
            "CUDA binding or allocator limit changed",
        )
    require(
        0 < issued <= start < end
        and result["end_to_end_seconds"] == (end - issued) / 1e9
        and result["session_seconds"] == (end - start) / 1e9,
        "Clock mismatch",
    )
    return verify(task, inputs, work, result, checking=True)


def preflight(task, device, inputs, work, result, pending):
    """No access to the main file, including its hash, until the decision is locked."""
    arm = task["arm"]
    if not task["probe_tape"]:
        return arm, None
    bundle = target = None
    if arm != "first_use" or policy.Costs(**task["costs"]).needs_probe:
        with np.load(inputs.with_suffix(".probe.npz"), allow_pickle=False) as f:
            # The same target preparation is paid once by every executor.
            data = {k: f[k] for k in f.files if k not in base.TAPE}
            target = plan.torch_model(task["model"], data, device)
            base.sync(device)
            start = clock()
            data.update({k: f[k] for k in base.TAPE})
        bundle = result["probe"] = {"paths": {}, "micro": {}}
        for key in policy.RACE:
            row, ok = run_path(
                task, target, data, key, 64, "probe-" + key + "-", pending
            )
            bundle["paths"][key] = row
            require(ok, "Invalid pre-freeze probe trajectory")
        if arm != "short_race":
            for key in policy.WINDOWS:
                row = one_round(task, target, data, key)
                bundle["micro"][key] = row
                check_round(task, key, row)
        base.sync(device)
        if device.type == "cuda":
            bundle["peak_allocated_bytes"] = torch.cuda.max_memory_allocated(device)
            bundle["peak_reserved_bytes"] = torch.cuda.max_memory_reserved(device)
        # Include a full selection pass, then refresh once with its elapsed cost.
        bundle["paid_seconds"] = (clock() - start) / 1e9
        decide(task, bundle)
        bundle["paid_seconds"] = (clock() - start) / 1e9
    selected = decide(task, bundle)
    result["decision"] = selected
    if selected["reason"] == "forced":
        result["prediction"] = {k: d["speedup"] for k, d in selected["windows"].items()}
    base.save(work / "decision.json", selected)
    result["decision_sha256"] = sha(work / "decision.json")
    base.save(
        work / "decision-lock.json",
        {"id": task["id"], "sha256": result["decision_sha256"], "sealed_ns": clock()},
    )
    return selected["choice"], target


def execute(args, result):
    task = read(args.task)
    begin_validation = clock()
    plan.validate(task)
    # This includes building the finite assignment list. Keep it in the
    # end-to-end clock even when comparing with an earlier batch.
    result["validation_seconds"] = (clock() - begin_validation) / 1e9
    if args.rehearsal:
        require(task["device"] == "cpu", "Only synthetic CPU rehearsals allowed")
    elif sys.platform != "win32" or sys.maxsize <= 2**32:
        raise RuntimeError("Native 64-bit Windows required")
    result.update(task=task, rehearsal=args.rehearsal, started_ns=args.started_ns)
    device = torch.device(task["device"])
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    if device.type == "cuda":
        device = base.configure_cuda()
        result.update(cuda_device=str(device), cuda_allocator_fraction=0.8)
    base.sync(device)
    start = result["session_start_ns"] = clock()
    require(0 < args.started_ns <= start, "Invalid issue time")
    pending = {}
    try:
        choice, target = preflight(
            task, device, args.inputs, args.output, result, pending
        )
        if choice is not None:
            result["main_read_ns"] = clock()
            if target is None:
                data = arrays(args.inputs)
                target = plan.torch_model(task["model"], data, device)
            else:
                # Target and start came from the probe file. Verify agreement
                # against the main file during the independent audit.
                with np.load(args.inputs, allow_pickle=False) as f:
                    data = {k: f[k] for k in ("initial", *base.TAPE)}
                    if task["model"].startswith("wells"):
                        data["x"] = f["x"]
            result["sample_call_ns"] = clock()
            row, ok = run_path(task, target, data, choice, budget(task), "", pending)
            result.update(row)
            require(ok, "Invalid main trajectory")
            values, names = variables(
                task["model"], data, pending[""][0][:, base.DISCARD :]
            )
            result["delivery"] = base.deliver(
                values, names, args.output / "r-diagnostics", args.rscript
            )
        else:
            require(task["arm"] == "probe_only", "Missing policy choice")
            result.update(main_read_ns=None, memory={}, fallback=False)
        base.sync(device)
        end = clock()
        result.update(
            delivery_end_ns=end,
            session_seconds=(end - start) / 1e9,
            end_to_end_seconds=(end - args.started_ns) / 1e9,
        )
    finally:
        # Successful or failed partial trajectories are retained outside delivery.
        for prefix, (path, accept, diag) in pending.items():
            with (args.output / (prefix + "path.npz")).open("xb") as out:
                np.savez(out, path=path, accept=accept)
            base.save(args.output / (prefix + "diagnostics.json"), diag)
    if device.type == "cuda" and "probe" in result:
        probe = result["probe"]
        for metric in ("peak_allocated_bytes", "peak_reserved_bytes"):
            result["memory"][metric] = max(
                probe[metric],
                result["memory"].get(metric, 0),
                *(r["memory"][metric] for r in probe["paths"].values()),
            )
    verify(task, args.inputs, args.output, result, checking=False)
    result.update(audit_seconds=(clock() - end) / 1e9, status="completed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("task", "inputs", "output", "rscript"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--started-ns", type=int, required=True)
    parser.add_argument("--rehearsal", action="store_true")
    args = parser.parse_args()
    args.output.mkdir()
    result = {"status": "failed"}
    try:
        execute(args, result)
    except BaseException as exc:
        result.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        with (args.output / "failed.log").open("x", encoding="utf-8") as out:
            traceback.print_exc(file=out)
        raise
    finally:
        base.save(args.output / "result.json", result)


if __name__ == "__main__":
    main()
