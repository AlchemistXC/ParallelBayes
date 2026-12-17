"""One synthetic v2.1 task in a fresh process. No tuning or formal dispatch here."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from itertools import groupby

import numpy as np
import torch
from scipy.special import expit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "r-package/inst/python"))
from parallelbayes.torch_backend.sampling import sample, sync, tape_hash
from models import coordinates, replay, torch_model

DISCARD, RETAIN = 512, 1024
TAPE = ("noise", "log_uniform", "directions")


def save(path, value):
    """Publish a JSON completion marker only after flushing its full content."""

    def clean(x):
        if isinstance(x, dict):
            return {k: clean(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [clean(v) for v in x]
        if isinstance(x, float) and not math.isfinite(x):
            return str(x)
        return x

    temporary = path.with_suffix(".partial")
    if path.exists():
        raise FileExistsError(path)
    with temporary.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(clean(value), stream, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def valid_task(task, rehearsal):
    if "campaign" in task:
        import middle_plan
        if task["campaign"] == middle_plan.VERSION:
            from middle_plan import validate
        else:
            from priority_plan import validate

        validate(task)
        if (rehearsal and task["device"] != "cpu") or (not rehearsal and sys.platform != "win32"):
            raise RuntimeError("Priority qualification requires native Windows or CPU rehearsal")
        return
    model, dev, rep = task["model"], task["device"], task["replicate"]
    arm, kernel, step = task["arm"], task["kernel"], task["step_size"]
    if (
        not task["id"]
        or dev not in ("cpu", "cuda")
        or kernel not in ("rwm", "mala")
        or arm not in ("sequential", "w32", "w64")
        or type(step) not in (float, int)
        or not math.isfinite(step)
        or step <= 0
        or type(rep) is not int
        or not 1 <= rep <= 3
    ):
        raise ValueError("Invalid phase-one task")
    if rehearsal:
        if dev != "cpu":
            raise ValueError("Rehearsals use synthetic CPU inputs only")
    elif sys.platform != "win32":
        raise RuntimeError("Production worker requires native Windows")
    if model in ("g64", "logistic_check"):
        if rep != 1:
            raise ValueError("Only the first cost-check block is available")
    elif model in ("g8", "g128", "logistic"):
        if not rehearsal and (arm != "sequential" or dev != "cpu"):
            raise ValueError("Tuning uses CPU sequential execution")
    elif not (rehearsal and model == "wells_proxy"):
        raise ValueError("Model outside the synthetic phase-one inventory")


def confirmation_blocks(diag, executor, n, window, chains):
    """Yield offset, confirmed length, iterations and actual width. Validate trace."""
    if diag["status"] != 0 or diag["confirmed"] != n * chains:
        raise ValueError("Incomplete solver confirmation")
    trace = diag["rounds"]
    if executor == "sequential":
        if diag["iterations"] != n or trace:
            raise ValueError("Inconsistent sequential counters")
        yield 0, n, n, 1
        return
    if len(trace) != diag["iterations"]:
        raise ValueError("Iteration count differs from trace")
    start = 0
    for offset, entries in groupby(trace, key=lambda r: r["offset"]):
        rows = list(entries)
        width = min(window, n - start)
        if offset != start or width <= 0:
            raise ValueError("Gap or overlap in confirmed trajectory")
        if executor == "online_picard":
            length = rows[0]["confirmed_prefix"]
            if len(rows) != 1 or not 0 < length <= width:
                raise ValueError("Invalid common prefix")
        elif executor == "quasi_deer":
            length = width
            if (
                any(
                    r["iteration"] != j
                    or r["confirmed"] != start * chains
                    or not math.isfinite(r["residual"])
                    or r["residual"] < 0
                    for j, r in enumerate(rows, 1)
                )
                or rows[-1]["residual"] > 1
                or not rows[-1].get("projection_acceptance_consistent", True)
            ):
                raise ValueError("Invalid quasi-DEER iteration or final residual")
        else:
            raise ValueError("Unknown executor")
        yield start, length, len(rows), width
        start += length
    if start != n:
        raise ValueError("Unconfirmed end of trajectory")


def segment_summary(accept, diag, executor, window, discard=DISCARD):
    """Prorate a straddling confirmation by its steps. Do not restart the solver."""
    chains, n = accept.shape
    if not 0 < discard < n:
        raise ValueError("Empty segment")
    blocks = list(confirmation_blocks(diag, executor, n, window, chains))
    result = {}
    for name, lo, hi in (("discard", 0, discard), ("retained", discard, n)):
        events = accept[:, lo:hi]
        rounds, shortened, boundary = 0.0, 0.0, 0
        for start, length, count, width in blocks:
            overlap = min(hi, start + length) - max(lo, start)
            if overlap <= 0:
                continue
            share = count * (overlap / length)
            rounds += share
            if executor != "sequential":
                shortened += share if width < window else 0.0
                boundary += int(overlap < length)
        longest = [int(np.diff(np.r_[-1, np.flatnonzero(a), len(a)]).max() - 1) for a in events]
        result[name] = dict(
            steps_per_chain=hi - lo,
            weighted_rounds=rounds,
            progress_per_round=(hi - lo) / rounds,
            partial_width_rounds=shortened,
            boundary_blocks=boundary,
            acceptance_by_chain=events.mean(axis=1).tolist(),
            longest_rejection_by_chain=longest,
        )
    return result


def audit(task, arrays, path, accept):
    model = task["model"]
    expected, events = replay(model, arrays, task["kernel"], task["step_size"])
    if (
        expected.shape != path.shape
        or events.shape != accept.shape
        or accept.dtype != np.bool_
        or not np.isfinite(path).all()
        or not np.isfinite(expected).all()
    ):
        raise ValueError("Invalid actual or reference trajectory")
    previous = np.concatenate((arrays["initial"][:, None], path[:, :-1]), axis=1)
    mismatches = int(np.count_nonzero(events != accept))
    # Preserve the exact float64 representation, including the sign of zero.
    rejects = int(
        np.count_nonzero(
            np.any(previous[~accept].view(np.uint64) != path[~accept].view(np.uint64), axis=-1)
        )
    )

    def max_error(actual, reference):
        return float(np.max(np.abs(actual - reference) / (1e-8 + 1e-8 * np.abs(reference))))

    u = max_error(path, expected)
    q = max_error(coordinates(model, arrays, path), coordinates(model, arrays, expected))
    return dict(
        passed=not (mismatches or rejects) and u <= 1 and q <= 1,
        oracle="independent_numpy",
        checked_transitions=accept.size,
        max_normalized_error=max(u, q),
        normalized_u=u,
        normalized_q=q,
        acceptance_mismatches=mismatches,
        rejected=int(np.count_nonzero(~accept)),
        rejection_self_transition_mismatches=rejects,
    )


def variables(model, arrays, retained):
    q = coordinates(model, arrays, retained).transpose(1, 0, 2)
    if model.startswith("g"):
        z = (q[..., 0] + 1 / 3) * np.sqrt(3.0)
        values = np.concatenate((q, np.stack((z, z * z, z > 1), axis=-1)), axis=-1)
        names = [f"q{i + 1}" for i in range(q.shape[-1])] + ["z", "z_squared", "z_above_one"]
    elif model == "wells_proxy":
        values, names = q, ["alpha", "beta"]
    else:
        tau = np.exp(q[..., 1])
        p = expit(q[..., :1] + tau[..., None] * q[..., 2:]).mean(axis=-1)
        values = np.concatenate((q, tau[..., None], p[..., None]), axis=-1)
        names = ["mu", "log_tau", *(f"z_{j + 1}" for j in range(128)), "tau", "mean_group_probability"]
    if not np.isfinite(values).all():
        raise FloatingPointError("Nonfinite delivered variable")
    return values, names


def deliver(values, names, directory, rscript):
    directory.mkdir()
    data = values.astype("<f8", copy=False).tobytes(order="F")
    with (directory / "draws.f64").open("xb") as f:
        f.write(data)
    save(
        directory / "transport.json",
        dict(
            scope="v2.1 synthetic development",
            independent_unit="one four-chain input",
            fits=[dict(id="joint", input="draws.f64", shape=list(values.shape), names=names)],
        ),
    )
    command = [
        str(rscript),
        "--vanilla",
        str(ROOT / "scripts/completion/posterior_diagnostics.R"),
        str(directory),
    ]
    with (directory / "stdout.log").open("xb") as out, (directory / "stderr.log").open("xb") as err:
        subprocess.run(command, stdout=out, stderr=err, check=True)
    if (directory / "draws.f64.roundtrip").read_bytes() != data:
        raise ValueError("R draw ordering or values changed")
    report = json.loads((directory / "posterior.json").read_text(encoding="utf-8"))
    metrics = report["results"]["joint"]
    fields = ("mean", "sd", "rhat", "ess_bulk", "ess_tail", "mcse_mean")
    if [r["variable"] for r in metrics] != names or not np.allclose(
        [r["mean"] for r in metrics], values.mean(axis=(0, 1)), rtol=1e-10, atol=1e-12
    ):
        raise ValueError("R diagnostics differ from delivered variables")
    return dict(
        variables=len(names),
        R=report["R"],
        posterior=report["posterior"],
        roundtrip_sha256=hashlib.sha256(data).hexdigest(),
        undefined={key: [r["variable"] for r in metrics if r[key] is None] for key in fields},
    )


def configure_cuda():
    """Use the only visible adapter for both the allocator and the sampler."""
    if (
        not torch.cuda.is_available()
        or torch.cuda.device_count() != 1
        or "RTX 5080" not in torch.cuda.get_device_name(0)
    ):
        raise RuntimeError("Requested single native RTX 5080 unavailable")
    torch.cuda.init()
    device = torch.device("cuda:0")
    torch.cuda.set_per_process_memory_fraction(0.8, device)
    if not math.isclose(torch.cuda.get_per_process_memory_fraction(device), 0.8, abs_tol=1e-7):
        raise RuntimeError("CUDA allocator limit readback differs")
    return device


def execute(args, result):
    task = json.loads(args.task.read_text(encoding="utf-8"))
    valid_task(task, args.rehearsal)
    result.update(task=task, rehearsal=args.rehearsal)
    model, device = task["model"], torch.device(task["device"])
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    if device.type == "cuda":
        device = configure_cuda()
        result["cuda_device"] = str(device)
        result["cuda_allocator_fraction"] = 0.8
    sync(device)
    start = time.perf_counter_ns()
    with np.load(args.inputs, allow_pickle=False) as source:
        arrays = {k: source[k] for k in source.files}
    target = torch_model(model, arrays, device)
    tape = {k: arrays[k] for k in TAPE}
    window = {"sequential": 1, "w4": 4, "w8": 8, "w16": 16, "w32": 32, "w64": 64}[task["arm"]]
    executor = (
        "sequential" if window == 1 else "online_picard" if task["kernel"] == "rwm" else "quasi_deer"
    )
    config = dict(
        device=task["device"],
        kernel=task["kernel"],
        executor=executor,
        step_size=task["step_size"],
        window=window,
        initial=arrays["initial"],
        draws=DISCARD + RETAIN,
        chains=4,
        max_iter=DISCARD + RETAIN if task["kernel"] == "rwm" else 2048,
        atol=1e-10,
        rtol=1e-10,
        on_failure="error",
        audit=False,
    )
    output = sample(target, config, tape)
    diag = output["diagnostics"]
    path = output["unconstrained"] if output["status"] == "completed" else output["failed_trajectory"]
    accept = output["accept"]
    result.update(
        sample_seconds=output["timing"]["sample"],
        timing=output["timing"],
        rounds=diag["iterations"],
        memory=output["memory"],
        fallback=output["fallback"],
        tape_sha256=output["tape_sha256"],
        stopping_reason=output["stopping_reason"],
        target_id=output["target_id"],
        executor=executor,
        window=window,
        transform_error=output["transform_error"],
    )
    try:
        if output["status"] != "completed" or output["fallback"]:
            raise ValueError("Solver or numerical failure, see path.npz and diagnostics.json")
        values, names = variables(model, arrays, path[:, DISCARD:])
        result["delivery"] = deliver(values, names, args.output / "r-diagnostics", args.rscript)
        sync(device)
        end = time.perf_counter_ns()
        result.update(session_start_ns=start, delivery_end_ns=end, session_seconds=(end - start) / 1e9)
        if args.started_ns is not None:
            if not 0 < args.started_ns <= start:
                raise ValueError("Invalid parent start time")
            result["end_to_end_seconds"] = (end - args.started_ns) / 1e9
    finally:
        # This is the research copy of the full path (including discarded draws).
        # The ordinary delivery clock ends before archiving it and the solver trace.
        with (args.output / "path.npz").open("xb") as stream:
            np.savez(stream, path=path, accept=accept)
        save(args.output / "diagnostics.json", diag)
    if tape_hash(tape) != result["tape_sha256"]:
        raise ValueError("Sampler used different random arrays")
    result["segments"] = segment_summary(accept, diag, executor, window)
    result["audit"] = audit(task, arrays, path, accept)
    if not result["audit"]["passed"]:
        raise ValueError("Independent replay mismatch")
    jumps = np.diff(path[:, DISCARD - 1 :], axis=1)
    result.update(
        esjd=float(np.mean(jumps**2)),
        moved_all_chains=bool(np.any(jumps != 0, axis=(1, 2)).all()),
        primary_nonconstant=bool((np.ptp(values[..., 0], axis=0) > 0).all()),
        acceptance_rate=float(accept[:, DISCARD:].mean()),
        audit_seconds=(time.perf_counter_ns() - end) / 1e9,
        status="completed",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("task", "inputs", "output", "rscript"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--started-ns", type=int)
    parser.add_argument("--rehearsal", action="store_true")
    args = parser.parse_args()
    args.output.mkdir()
    result = {"status": "failed"}
    try:
        execute(args, result)
    except BaseException as error:
        result.update(status="failed", error=f"{type(error).__name__}: {error}")
        with (args.output / "failed.log").open("x", encoding="utf-8") as stream:
            traceback.print_exc(file=stream)
        raise
    finally:
        save(args.output / "result.json", result)


if __name__ == "__main__":
    main()
