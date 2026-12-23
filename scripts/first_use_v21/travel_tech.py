"""Isolated technical MALA comparisons. Cold, warm, then profiled on the same NPZ.

Compile only the named batched maps and the window scan. Control flow, scalar
reads and output delivery stay in Python. Never replace unavailable Inductor
with eager. Each worker owns exactly one cold/warm/profile triplet.
"""

import argparse
import math
import os
import tempfile
import traceback
from functools import lru_cache, partial
from importlib import util
from pathlib import Path
from time import perf_counter_ns as clock

import inventory
import phase1 as stage
import travel_plan as plan

PHASES = ("cold", "warm", "profile")
SEQ = ("sequential_batched_transition",)
WINDOW = ("window_batched_transition", "window_batched_jvp", "window_affine_scan")
PROFILE_CALLS = 12


def require(ok, message):
    if not ok:
        raise ValueError(message)


@lru_cache(maxsize=1)
def rows():
    return {t["id"]: t for t in inventory.tasks() if t["category"] == "technical"}


def bind(row, inputs):
    require(
        row.get("phase") == "cold" and rows().get(row["id"]) == row,
        "Not a technical cold task",
    )
    ids = {p: p + row["id"][4:] for p in PHASES}
    require(set(ids.values()) <= rows().keys(), "Incomplete technical triplet")
    return dict(
        row,
        campaign=plan.VERSION,
        phase_ids=ids,
        input_sha256=stage.sha(inputs),
        step_size=1.4 / row["dimension"] ** (1 / 3),
    )


def validate(task, inputs):
    expected = bind(rows()[task["id"]], inputs)
    require(
        math.isclose(task["step_size"], expected["step_size"], rel_tol=1e-15)
        and dict(expected, step_size=task["step_size"]) == task,
        "Changed technical assignment",
    )


def isolate_cache(root):
    """The process exits before cleanup is safe. Keep unique caches outside the result tree."""
    root.mkdir(exist_ok=True)
    require(
        not root.is_symlink() and not getattr(root, "is_junction", lambda: False)(),
        "Cache root linked",
    )
    folder = Path(tempfile.mkdtemp(prefix="c", dir=root))
    for key, name in (
        ("TORCHINDUCTOR_CACHE_DIR", "i"),
        ("TRITON_CACHE_DIR", "t"),
        ("CUDA_CACHE_PATH", "c"),
    ):
        (folder / name).mkdir()
        os.environ[key] = str(folder / name)
    os.environ["TORCHINDUCTOR_COMPILE_THREADS"] = "1"
    os.environ["TORCHINDUCTOR_FX_GRAPH_REMOTE_CACHE"] = "0"
    os.environ["TORCHINDUCTOR_AUTOTUNE_REMOTE_CACHE"] = "0"
    return folder.name


def sampler(optimize):
    """Reuse the exact sampling code with the executor's existing optimization hook.

    A private module instance leaves the package and the production eager path untouched.
    """
    from parallelbayes.torch_backend import sampling

    spec = util.spec_from_file_location(
        "parallelbayes.torch_backend._technical", sampling.__file__
    )
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.execute = partial(module.execute, optimize=optimize)
    return module.sample


def compiler_unavailable(exc):
    """Only explicit unsupported-compiler exceptions may be classified as a capability result."""
    seen = set()
    supported = False
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if isinstance(exc, (ArithmeticError, MemoryError, OSError)) or any(
            s in str(exc).lower()
            for s in ("out of memory", "illegal memory", "device-side assert")
        ):
            return False
        if (type(exc).__module__, type(exc).__name__) in {
            ("torch._inductor.exc", "TritonMissing"),
            ("torch._inductor.exc", "GPUTooOldForTriton"),
            ("torch._inductor.exc", "InvalidCxxCompiler"),
            ("torch._dynamo.exc", "Unsupported"),
        } or (isinstance(exc, ModuleNotFoundError) and exc.name == "triton"):
            supported = True
        exc = exc.__cause__ or exc.__context__
    return supported


class Operators:
    """Cache the same compiled operator functions for a fixed target and step."""

    def __init__(self, backend):
        self.backend = backend
        self.functions = {}
        self.graphs = []
        self.fx = None
        self.pending = None
        self.profile = None
        if backend == "inductor":
            import torch._dynamo

            torch._dynamo.config.suppress_errors = False
            torch._dynamo.config.fail_on_recompile_limit_hit = True
            self.inductor = torch._dynamo.lookup_backend("inductor")

    def compile(self, name, fn):
        import torch

        def backend(gm, inputs):
            before = clock()
            compiled = self.inductor(gm, inputs)
            self.graphs.append(
                {
                    "component": name,
                    "nodes": len(list(gm.graph.nodes)),
                    "backend_seconds": (clock() - before) / 1e9,
                }
            )
            return compiled

        if name != "window_batched_jvp":
            return torch.compile(fn, backend=backend, fullgraph=True, dynamic=False)

        # Trace the nested vmap/JVP/grad composition into tensor operations before
        # Dynamo capture. Torch 2.13 can mix meta and physical tensors if Dynamo
        # sees the nested transforms directly. Tracing is charged to cold time.
        compiled = None

        def linearized(*args):
            nonlocal compiled
            if compiled is None:
                from torch.fx.experimental.proxy_tensor import make_fx

                begin = clock()
                gm = make_fx(fn, tracing_mode="real")(*args)
                self.fx = {
                    "trace_seconds": (clock() - begin) / 1e9,
                    "nodes": len(list(gm.graph.nodes)),
                    "component": name,
                }
                compiled = torch.compile(
                    gm, backend=backend, fullgraph=True, dynamic=False
                )
            return compiled(*args)

        return linearized

    def __call__(self, name, fn):
        if name not in self.functions:
            self.pending = name
            self.functions[name] = (
                self.compile(name, fn) if self.backend == "inductor" else fn
            )
            self.pending = None
        op = self.functions[name]
        if self.profile is not None:
            return self.profile.wrap(name, op)

        def invoke(*args):
            # The first invocation performs lazy compilation. Keep the failed component.
            self.pending = name
            value = op(*args)
            self.pending = None
            return value

        return invoke


class ComponentProfile:
    """Bounded Kineto region, with independent host counters over the full path."""

    def __init__(self):
        import torch

        self.host = {}
        self.regions = {}
        self.count = 0
        self.record = torch.profiler.record_function
        self.profiler = None
        available = torch.profiler.supported_activities()
        self.activities = [
            a
            for a in (
                torch.profiler.ProfilerActivity.CPU,
                torch.profiler.ProfilerActivity.CUDA,
            )
            if a in available
        ]
        if self.activities:
            self.profiler = torch.profiler.profile(activities=self.activities)

    def wrap(self, name, op):
        row = self.host[name] = {"calls": 0, "seconds": 0.0}

        def profiled(*args):
            active = self.profiler is not None and self.count < PROFILE_CALLS
            if active and not self.count:
                self.profiler.start()
            try:
                if active:
                    with self.record("PB21/" + name):
                        t = clock()
                        value = op(*args)
                        elapsed = clock() - t
                else:
                    t = clock()
                    value = op(*args)
                    elapsed = clock() - t
                row["seconds"] += elapsed / 1e9
                row["calls"] += 1
                return value
            finally:
                self.count += 1
                if active and self.count == PROFILE_CALLS:
                    self.close()

        return profiled

    def close(self):
        if self.profiler is None or not self.count:
            return
        profiler, self.profiler = self.profiler, None
        profiler.stop()
        for event in profiler.key_averages():
            if event.key.startswith("PB21/"):
                device = getattr(event, "device_time_total", 0.0)
                self.regions[event.key[5:]] = {
                    "calls": event.count,
                    "cpu_us": event.cpu_time_total,
                    "device_us": device if device > 0 else None,
                }

    def result(self):
        self.close()
        return {
            "host": self.host,
            "first_component_calls": PROFILE_CALLS,
            "activities": [str(x) for x in self.activities],
            "regions": self.regions,
            "note": "Separate non-additive host and device times. Null means unavailable.",
        }


def graph_breaks(backend):
    if backend == "eager":
        return 0
    from torch._dynamo.utils import counters

    return int(sum(counters["graph_break"].values()))


def check_coverage(task, row):
    names = set(SEQ if task["arm"] == "sequential" else WINDOW)
    graphs = row["compiled_graphs"]
    expected = names if task["backend"] == "inductor" else set()
    require(
        {g["component"] for g in graphs} == expected
        and not row["graph_breaks"]
        and not row["fallback"]
        and set(row["components"]) == names,
        "Missing or partial graph coverage",
    )
    require(
        all(g["nodes"] > 0 and 0 <= g["backend_seconds"] < math.inf for g in graphs),
        "Malformed compilation evidence",
    )
    if names == set(WINDOW) and expected:
        fx = row["jvp_fx"]
        require(
            fx["component"] == "window_batched_jvp"
            and fx["nodes"] > 0
            and 0 < fx["trace_seconds"] < math.inf,
            "Missing JVP graph trace",
        )
    if "profile" in row:
        details = row["profile"]
        host = details["host"]
        require(
            set(host) == names
            and all(
                v["calls"] >= row["rounds"] and v["seconds"] > 0 for v in host.values()
            ),
            "Incomplete host operation profile",
        )
        if details["activities"]:
            require(
                set(details["regions"]) == names
                and sum(v["calls"] for v in details["regions"].values())
                == PROFILE_CALLS,
                "Incomplete bounded profiler region",
            )


def evaluate(task, phase, work, data, target, sample, ops, rscript, issued, row):
    import numpy as np
    import travel_worker as tw

    base = tw.base
    graph_start = len(ops.graphs)
    if phase == "profile":
        ops.profile = ComponentProfile()
    c = tw.config(task, data, task["arm"], 1536)
    out = sample(target, c, tw.tape(data))
    diag, accept = out["diagnostics"], out["accept"]
    path = (
        out["unconstrained"]
        if out["status"] == "completed"
        else out["failed_trajectory"]
    )
    row.update(
        task_id=task["phase_ids"][phase],
        sample_seconds=out["timing"]["sample"],
        timing={
            k: v for k, v in out["timing"].items() if k not in ("compile", "warmup")
        },
        jvp_fx=ops.fx,
        rounds=diag["iterations"],
        memory=out["memory"],
        fallback=out["fallback"],
        tape_sha256=out["tape_sha256"],
        target_id=out["target_id"],
        stopping_reason=out["stopping_reason"],
        transform_error=out["transform_error"],
        executor=c["executor"],
        window=c["window"],
        components=sorted(ops.functions),
        compiled_graphs=ops.graphs.copy(),
        new_graphs=len(ops.graphs) - graph_start,
        graph_breaks=graph_breaks(task["backend"]),
        issued_ns=issued,
        host_scalar_reads=diag["host_scalar_reads"],
        host_scalar_wait_seconds=diag["host_scalar_wait_seconds"],
        forward_evals=diag["forward_evals"],
        jvp_evals=diag["jvp_evals"],
    )
    try:
        require(out["status"] == "completed", "Technical trajectory failed")
        if ops.profile is not None:
            row["profile"] = ops.profile.result()
        check_coverage(task, row)
        values, names = tw.variables(task["model"], data, path[:, base.DISCARD :])
        row["delivery"] = base.deliver(values, names, work / "r-diagnostics", rscript)
        base.sync(target.device)
        end = row["delivered_ns"] = clock()
        row["end_to_end_seconds"] = (end - issued) / 1e9
    finally:
        with (work / "path.npz").open("xb") as handle:
            np.savez(handle, path=path, accept=accept)
        base.save(work / "diagnostics.json", diag)
    tw.verify_path(task, data, task["arm"], work, "", row, checking=False)
    row["audit_seconds"] = (clock() - end) / 1e9


def run(args, result):
    task = stage.read(args.task)
    validate(task, args.inputs)
    require(stage.windows_host(), "Only native 64-bit Windows 11")
    result.update(
        task=task,
        rehearsal=False,
        phases={},
        cache=isolate_cache(Path(r"D:\PB21\tech-cache")),
        coverage="batched operators only, eager Python control and delivery",
    )

    # Torch and all CUDA library imports deliberately follow cache isolation.
    import torch
    import travel_worker as tw

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    device = tw.base.configure_cuda()
    result.update(
        cuda_device=str(device), cuda_allocator_fraction=0.8, started_ns=args.started_ns
    )
    ops = Operators(task["backend"])
    sample = sampler(ops)
    data = tw.arrays(args.inputs)
    target = plan.torch_model(task["model"], data, device)
    for phase in PHASES:
        issued = args.started_ns if phase == "cold" else clock()
        folder = args.output / phase
        folder.mkdir()
        row = result["phases"][phase] = {}
        try:
            evaluate(
                task,
                phase,
                folder,
                data,
                target,
                sample,
                ops,
                args.rscript,
                issued,
                row,
            )
        except Exception as exc:
            if (
                phase != "cold"
                or task["backend"] != "inductor"
                or ops.pending is None
                or not compiler_unavailable(exc)
            ):
                raise
            result.update(
                status="unsupported",
                failed_component=ops.pending,
                compiled_graphs=ops.graphs,
                jvp_fx=ops.fx,
                error=f"{type(exc).__name__}: {exc}",
                graph_breaks=graph_breaks(task["backend"]),
            )
            with (args.output / "unsupported.log").open("x", encoding="utf-8") as out:
                traceback.print_exc(file=out)
            return
        if phase != "cold":
            stage.check_pair(args.output / "cold/path.npz", folder / "path.npz")
    result["status"] = "completed"


def recheck(task, inputs, work, rscript):
    import recheck as replay
    import travel_worker as tw

    validate(task, inputs)
    result = stage.read(work / "result.json")
    require(
        result["task"] == task
        and result["rehearsal"] is False
        and result["cuda_device"] == "cuda:0"
        and result["cuda_allocator_fraction"] == 0.8
        and result["started_ns"] > 0,
        "Unbound technical task",
    )
    if result["status"] == "unsupported":
        names = SEQ if task["arm"] == "sequential" else WINDOW
        require(
            task["backend"] == "inductor"
            and result["failed_component"] in names
            and result["phases"] == {"cold": {}}
            and (work / "unsupported.log").stat().st_size
            and not any((work / p / "path.npz").exists() for p in PHASES)
            and not (work / "warm").exists()
            and not (work / "profile").exists(),
            "Invalid capability skip",
        )
        return {
            "status": "unsupported",
            "completed": 0,
            "unsupported": 1,
            "not_started": 2,
            "checked_transitions": 0,
            "error": result["error"],
        }
    require(
        result["status"] == "completed" and set(result["phases"]) == set(PHASES),
        "Incomplete technical work",
    )
    data = tw.arrays(inputs)
    graphs = []
    last = 0
    rows = {}
    for phase in PHASES:
        row = result["phases"][phase]
        folder = work / phase
        require(
            row["task_id"] == task["phase_ids"][phase]
            and last < row["issued_ns"] < row["delivered_ns"]
            and (phase != "cold" or row["issued_ns"] == result["started_ns"])
            and 0
            < row["memory"]["peak_allocated_bytes"]
            <= row["memory"]["peak_reserved_bytes"]
            and row["end_to_end_seconds"]
            == (row["delivered_ns"] - row["issued_ns"]) / 1e9
            and 0 < row["sample_seconds"] <= row["end_to_end_seconds"]
            and ("profile" in row) == (phase == "profile"),
            "Changed technical timings",
        )
        last = row["delivered_ns"]
        check_coverage(task, row)
        require(
            row["compiled_graphs"][: len(graphs)] == graphs
            and row["new_graphs"] == len(row["compiled_graphs"]) - len(graphs),
            "Inconsistent graph history",
        )
        graphs = row["compiled_graphs"]
        path, _, report = tw.verify_path(
            task, data, task["arm"], folder, "", row, checking=True
        )
        diag = stage.read(folder / "diagnostics.json")
        for k in (
            "host_scalar_reads",
            "host_scalar_wait_seconds",
            "forward_evals",
            "jvp_evals",
        ):
            require(diag[k] == row[k], "Profiler counters differ")
        values, names = tw.variables(task["model"], data, path[:, tw.base.DISCARD :])
        replay.verify_r(
            folder / "r-diagnostics", row["delivery"], values, names, rscript
        )
        if phase != "cold":
            stage.check_pair(work / "cold/path.npz", folder / "path.npz")
        rows[phase] = report["checked_transitions"]
    require(set(rows.values()) == {6144}, "Incomplete technical replay")
    return {
        "status": "completed",
        "completed": 3,
        "unsupported": 0,
        "not_started": 0,
        "checked_transitions": sum(rows.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("task", "inputs", "output", "rscript"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--started-ns", type=int, required=True)
    args = parser.parse_args()
    args.output.mkdir()
    result = {"status": "failed"}
    try:
        run(args, result)
    except BaseException as exc:
        result.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        with (args.output / "failed.log").open("x", encoding="utf-8") as out:
            traceback.print_exc(file=out)
        raise
    finally:
        # Preserve nonfinite solver diagnostics as strings on failed attempts.
        if result["status"] == "failed":
            import worker

            worker.save(args.output / "result.json", result)
        else:
            stage.commit(args.output / "result.json", result)


if __name__ == "__main__":
    main()
