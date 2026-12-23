"""Synthetic technical fixtures. No release, production stream or CUDA claim."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/first_use_v21"))
import travel_tech as tech
import travel_worker as tw

import models


def test_inventory_triplets(tmp_path):
    cold = [r for r in tech.rows().values() if r["phase"] == "cold"]
    assert len(cold) == 24 and len(tech.rows()) == 72
    source = tmp_path / "fixture"
    source.write_bytes(b"hash only")
    tasks = [tech.bind(t, source) for t in cold]
    assert sorted(key for t in tasks for key in t["phase_ids"].values()) == sorted(
        tech.rows()
    )
    with pytest.raises(ValueError):
        tech.bind({**cold[0], "model": "g32_m256"}, source)
    source.write_bytes(b"different")
    with pytest.raises(ValueError):
        tech.validate(tasks[0], source)


@pytest.mark.parametrize("model,arm", [("g128", "w32"), ("logistic", "sequential")])
def test_paired_cpu_profile_and_full_replay(model, arm):
    import torch

    data = models.make_inputs(model, 1, draws=32, stream="test")
    target = tech.plan.torch_model(model, data, torch.device("cpu"))
    t = {
        "model": model,
        "device": "cpu",
        "arm": arm,
        "backend": "eager",
        "kernel": "mala",
        "step_size": 1.4 / target.dimension ** (1 / 3),
    }
    ops = tech.Operators("eager")
    sample = tech.sampler(ops)
    for phase in tech.PHASES:
        if phase == "profile":
            ops.profile = tech.ComponentProfile()
        out = sample(target, tw.config(t, data, arm, 32), tw.tape(data))
        assert out["status"] == "completed"
        assert tw.audit(t, data, out["unconstrained"], out["accept"])["passed"]
        if phase == "cold":
            old = out
        else:
            np.testing.assert_array_equal(old["accept"], out["accept"])
            np.testing.assert_array_equal(old["unconstrained"], out["unconstrained"])
    row = {
        "components": sorted(ops.functions),
        "graph_breaks": 0,
        "fallback": False,
        "compiled_graphs": [],
        "profile": ops.profile.result(),
        "rounds": out["diagnostics"]["iterations"],
    }
    tech.check_coverage(t, row)
    with pytest.raises(ValueError):
        tech.check_coverage({**t, "backend": "inductor"}, row)
    with pytest.raises(ValueError):
        tech.check_coverage(t, dict(row, fallback=True))


def test_capability_exceptions_exclude_hardware_and_numerical_failures():
    known = ModuleNotFoundError("missing triton", name="triton")
    assert tech.compiler_unavailable(known)
    assert not tech.compiler_unavailable(RuntimeError("optimizer failure"))
    for exc in [
        RuntimeError("CUDA out of memory"),
        MemoryError(),
        FloatingPointError(),
        OSError(),
    ]:
        exc.__cause__ = known
        assert not tech.compiler_unavailable(exc)


def test_inductor_unavailable_never_counts_as_completed(tmp_path):
    cold = next(
        t
        for t in tech.rows().values()
        if t["backend"] == "inductor" and t["arm"] == "sequential"
    )
    source = tmp_path / "fixture"
    source.write_bytes(b"dummy")
    task = tech.bind(cold, source)
    result = {
        "task": task,
        "rehearsal": False,
        "cuda_device": "cuda:0",
        "cuda_allocator_fraction": 0.8,
        "started_ns": 1,
        "status": "unsupported",
        "failed_component": tech.SEQ[0],
        "phases": {"cold": {}},
        "error": "Missing compiler",
    }
    (tmp_path / "unsupported.log").write_text("compiler error")
    (tmp_path / "result.json").write_text(json.dumps(result))
    out = tech.recheck(task, source, tmp_path, None)
    assert (out["completed"], out["unsupported"], out["not_started"]) == (0, 1, 2)
    (tmp_path / "warm").mkdir()
    with pytest.raises(ValueError):
        tech.recheck(task, source, tmp_path, None)
