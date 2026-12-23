"""Two CPU Pyro qualification calls on the saved v2.1 synthetic logistic data.

There is no formal dispatch here. NUTS uses independent RNG streams and its
own adaptation. Validation covers the starting density, gradients, retained
outputs and R diagnostics, with no claim of path agreement with MH.
"""

import argparse
import hashlib
import math
import multiprocessing
import os
import random
import sys
import traceback
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns as clock

import inventory
import numpy as np
import recheck as checker
import travel_deps
import travel_plan as plan
import worker
from scipy.special import expit

travel_deps.activate()


PYRO = "1.9.2"
START = "cfa7738b2703210351786518708e091bd085962d6de6a10bc4a3f8d4f76f1ae6"
ROWS = {r["id"]: r for r in inventory.tasks() if r["phase"] == "nuts_check"}
SCALE = np.r_[0.05, 0.1, np.full(128, 0.5)]


def require(ok, label):
    if not ok:
        raise ValueError("NUTS qualification: " + label)


def preflight():
    import pyro
    import torch

    require(version("pyro-ppl") == pyro.__version__ == PYRO, "pyro-ppl==1.9.2 required")
    return {"pyro": pyro.__version__, "torch": str(torch.__version__)}


def bind(row, inputs, *, rehearsal=False):
    require(
        row == ROWS.get(row["id"])
        and row["model"] == "logistic_check"
        and row["budget"] in (1024, 4096)
        and row["replicate"] == 1,
        "wrong task",
    )
    cfg = {
        "campaign": plan.VERSION,
        "input_sha256": checker.sha(inputs),
        "warmup": 16 if rehearsal else 1024,
        "max_tree_depth": 8,
        "target_accept": 0.8,
        "chains": 4,
        "full_mass": False,
    }
    return dict(row, **cfg)


def load(task, inputs, rehearsal):
    require(
        task == bind(ROWS[task["id"]], inputs, rehearsal=rehearsal), "identity differs"
    )
    with np.load(inputs, allow_pickle=False) as a:
        trials, successes, u = (a[k] for k in ("trials", "successes", "initial"))
    fingerprint = hashlib.sha256(
        trials.tobytes() + successes.tobytes() + u.tobytes()
    ).hexdigest()
    require((fingerprint == START) == (not rehearsal), "wrong data or stream")
    require(
        u.shape == (4, 130) and u.dtype == np.float64 and np.isfinite(u).all(),
        "starting points",
    )
    require(
        trials.shape == successes.shape == (128,)
        and trials.dtype == successes.dtype
        and trials.dtype.kind in "iu"
        and np.all((trials >= 5) & (trials <= 24))
        and np.all((successes >= 0) & (successes <= trials)),
        "synthetic counts",
    )
    return trials, successes, u * SCALE


def seed(task, index, rehearsal):
    stream = ("rehearsal" if rehearsal else plan.VERSION) + "/" + task["nuts_stream"]
    return int.from_bytes(
        hashlib.sha256(f"{stream}/{index}".encode("ascii")).digest()[:4], "big"
    )


def starts(q, n, y):
    """Independent unscaled value and gradient of the target density."""
    mu, log_tau, z = q[0], q[1], q[2:]
    tau = math.exp(log_tau)
    eta = mu + tau * z
    e = y - n * expit(eta)
    value = np.sum(y * eta - n * np.logaddexp(0.0, eta))
    value -= 0.5 * ((mu / 2) ** 2 + log_tau**2 + np.sum(z**2))
    grad = np.r_[e.sum() - mu / 4, tau * np.dot(e, z) - log_tau, tau * e - z]
    return value, grad


def chain(task, j, trials, successes, initial, out, rehearsal):
    """Exactly one independent chain per native child. Never call MCMC.diagnostics."""
    out.mkdir()
    row = {"chain": j, "pid": os.getpid(), "status": "failed"}
    try:
        import pyro
        import torch
        from pyro.infer.mcmc import MCMC, NUTS

        row.update(preflight())
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.set_default_dtype(torch.float64)
        row.update(threads=torch.get_num_threads(), seed=seed(task, j, rehearsal))
        pyro.set_rng_seed(row["seed"])
        rng = np.random.get_state()
        with (out / "rng.npz").open("xb") as f:
            np.savez(f, torch=torch.get_rng_state().numpy(), numpy_keys=rng[1])
        worker.save(
            out / "rng.json", {"python": random.getstate(), "numpy": [rng[0], *rng[2:]]}
        )
        q0 = torch.as_tensor(initial)
        n, y = (torch.as_tensor(x, dtype=torch.float64) for x in (trials, successes))
        calls = 0

        def potential(params):
            nonlocal calls
            calls += 1
            q = params["q"]
            eta = q[0] + torch.exp(q[1]) * q[2:]
            zero = torch.zeros_like(eta)
            nll = y * torch.logaddexp(zero, -eta) + (n - y) * torch.logaddexp(zero, eta)
            return nll.sum() + 0.5 * ((q[0] / 2).square() + q[1:].square().sum())

        q = q0.clone().requires_grad_()
        lp = -potential({"q": q})
        grad = torch.autograd.grad(lp, q)[0].detach().numpy()
        row["initial_value"] = lp.detach().item()
        expected, gradient = starts(initial, trials, successes)
        require(
            np.allclose(row["initial_value"], expected, rtol=1e-11, atol=1e-11)
            and np.allclose(grad, gradient, rtol=1e-11, atol=1e-11),
            "target or gradient",
        )
        row.update(legacy_diagnostics_called=False, warmup_steps=0, retained_steps=0)

        def forbid(*args, **kwargs):
            row["legacy_diagnostics_called"] = True
            raise RuntimeError("Legacy ESS allocation prohibited")

        def observe(kernel, params, stage, i):
            field = {"Warmup": "warmup_steps", "Sample": "retained_steps"}[
                stage.split()[0]
            ]
            require(i == row[field], "incomplete iteration trace")
            row[field] += 1
            if field == "retained_steps" and i == 0:
                row["step_size"] = float(kernel.step_size)
                row["inverse_mass"] = kernel.inverse_mass_matrix[("q",)].tolist()

        MCMC.diagnostics = forbid
        kernel = NUTS(
            potential_fn=potential,
            target_accept_prob=task["target_accept"],
            max_tree_depth=task["max_tree_depth"],
            full_mass=False,
            adapt_step_size=True,
            adapt_mass_matrix=True,
        )
        draws = 12 if rehearsal else task["budget"]
        mcmc = MCMC(
            kernel,
            num_samples=draws,
            warmup_steps=task["warmup"],
            num_chains=1,
            initial_params={"q": q0.clone()},
            disable_progbar=True,
            hook_fn=observe,
        )
        before = clock()
        mcmc.run()
        samples = mcmc.get_samples(group_by_chain=True)["q"].detach().cpu().numpy()
        row.update(seconds=(clock() - before) / 1e9, potential_calls=calls)
        captured = mcmc._diagnostics
        require(
            len(captured) == 1 and isinstance(captured[0], dict),
            "Pyro kernel diagnostics",
        )
        require(
            samples.shape == (1, draws, 130) and np.isfinite(samples).all(),
            "incomplete samples",
        )
        with (out / "chain.npz").open("xb") as f:
            np.savez(f, initial=initial, initial_gradient=grad, q=samples[0])
        row.update(
            status="completed",
            kernel_diagnostics=captured[0],
            tree_depth_hits=None,
            hashes={
                name: checker.sha(out / name)
                for name in ("chain.npz", "rng.json", "rng.npz")
            },
        )
    except BaseException:
        row.update(error=traceback.format_exc())
        raise
    finally:
        worker.save(out / "result.json", row)


def collect(task, data, work, rehearsal):
    trials, successes, initial = data
    draws = 12 if rehearsal else task["budget"]
    records, paths, state_hashes = [], [], set()
    for j in range(4):
        directory = work / f"chain-{j}"
        r = checker.read(directory / "result.json")
        records.append(r)
        require(
            r["status"] == "completed"
            and r["chain"] == j
            and r["seed"] == seed(task, j, rehearsal)
            and r["threads"] == 1
            and r["pyro"] == PYRO
            and r["legacy_diagnostics_called"] is False
            and r["warmup_steps"] == task["warmup"]
            and r["retained_steps"] == draws
            and r["potential_calls"] > 0
            and 0 < r["seconds"] < math.inf,
            "chain record",
        )
        require(
            r["hashes"]
            == {
                k: checker.sha(directory / k)
                for k in ("chain.npz", "rng.json", "rng.npz")
            },
            "chain or RNG hash",
        )
        with np.load(directory / "rng.npz", allow_pickle=False) as rng:
            state_hashes.add(hashlib.sha256(rng["torch"].tobytes()).hexdigest())
            require(rng["numpy_keys"][0] == r["seed"], "wrong NumPy stream")
        diag = r["kernel_diagnostics"]
        require(
            0 <= diag["acceptance rate"] <= 1
            and all(type(x) is int and 0 <= x < draws for x in diag["divergences"]),
            "kernel diagnostics",
        )
        masses = np.asarray(r["inverse_mass"], dtype=float)
        require(
            masses.shape == (130,)
            and np.all(masses > 0)
            and np.isfinite(masses).all()
            and 0 < r["step_size"] < math.inf,
            "invalid adaptation",
        )
        expected, gradient = starts(initial[j], trials, successes)
        with np.load(directory / "chain.npz", allow_pickle=False) as a:
            require(
                np.array_equal(a["initial"], initial[j])
                and np.allclose(expected, r["initial_value"], rtol=1e-11, atol=1e-11)
                and np.allclose(
                    gradient, a["initial_gradient"], rtol=1e-11, atol=1e-11
                ),
                "initial density or gradient differs",
            )
            q = a["q"]
            require(
                q.shape == (draws, 130)
                and q.dtype == np.float64
                and np.isfinite(q).all(),
                "retained output",
            )
            paths.append(q)
    require(
        len({r["pid"] for r in records}) == len(state_hashes) == 4,
        "reused process or RNG state",
    )
    q = np.stack(paths, axis=1)
    with np.errstate(over="raise", invalid="raise"):
        tau = np.exp(q[..., 1])
        probs = expit(q[..., :1] + tau[..., None] * q[..., 2:]).mean(axis=-1)
    require(np.isfinite(probs).all() and np.all(tau > 0), "invalid transformed draws")
    values = np.concatenate((q, tau[..., None], probs[..., None]), axis=-1)
    names = [
        "mu",
        "log_tau",
        *(f"z{i + 1}" for i in range(128)),
        "tau",
        "mean_group_probability",
    ]
    return records, values, names


def _check(task, inputs, work, rscript, rehearsal):
    result = checker.read(work / "result.json")
    require(
        result["task"] == task
        and result["status"] == "completed"
        and result["rehearsal"] is rehearsal,
        "invalid worker record",
    )
    start, ready, stop = (
        result[k] for k in ("started_ns", "session_start_ns", "delivery_end_ns")
    )
    require(
        0 < start <= ready < stop
        and result["session_seconds"] == (stop - ready) / 1e9
        and result["end_to_end_seconds"] == (stop - start) / 1e9,
        "incorrect clocks",
    )
    rows, values, names = collect(task, load(task, inputs, rehearsal), work, rehearsal)
    require(
        rows == result["chains"]
        and result["dependencies"]["pyro"] == PYRO
        and all(r["torch"] == result["dependencies"]["torch"] for r in rows),
        "child records",
    )
    undefined, fresh = checker.verify_r(
        work / "r-diagnostics", result["delivery"], values, names, rscript
    )
    return {
        "passed": True,
        "shape": list(values.shape),
        "undefined": undefined,
        "fresh_r": fresh,
        "divergences": [r["kernel_diagnostics"]["divergences"] for r in rows],
        "tree_depth_hits": None,
        "new_sampler_calls": 0,
    }


def recheck(task, inputs, work, rscript):
    return _check(task, inputs, work, rscript, False)


def execute(args, result):
    task = checker.read(args.task)
    if not args.rehearsal:
        require(sys.platform == "win32" and sys.maxsize > 2**32, "native Windows only")
    result.update(
        task=task,
        rehearsal=args.rehearsal,
        started_ns=args.started_ns,
        dependencies=preflight(),
        session_start_ns=clock(),
    )
    require(0 < args.started_ns <= result["session_start_ns"], "invalid start")
    data = load(task, args.inputs, args.rehearsal)
    trials, successes, initial = data
    ctx = multiprocessing.get_context("spawn")
    children = [
        ctx.Process(
            target=chain,
            args=(
                task,
                j,
                trials,
                successes,
                initial[j],
                args.output / f"chain-{j}",
                args.rehearsal,
            ),
        )
        for j in range(4)
    ]
    before = clock()
    active = []
    try:
        for child in children:
            child.start()
            active.append(child)
        for child in active:
            child.join()
    finally:
        for child in active:
            if child.is_alive():
                child.terminate()
                child.join()
    require(all(c.exitcode == 0 for c in children), "child failed")
    rows, values, names = collect(task, data, args.output, args.rehearsal)
    result.update(chains=rows, sample_seconds=(clock() - before) / 1e9, memory={})
    result["delivery"] = worker.deliver(
        values, names, args.output / "r-diagnostics", args.rscript
    )
    end = clock()
    result.update(
        delivery_end_ns=end,
        end_to_end_seconds=(end - args.started_ns) / 1e9,
        session_seconds=(end - result["session_start_ns"]) / 1e9,
        status="completed",
    )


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
    except BaseException:
        result.update(status="failed", error=traceback.format_exc())
        raise
    finally:
        worker.save(args.output / "result.json", result)


if __name__ == "__main__":
    main()
