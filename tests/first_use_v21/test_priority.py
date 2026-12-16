"""No production sampler calls. Synthetic stop fixtures include one historical block."""

import hashlib
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/first_use_v21"))
import grid_origin
import inventory
import phase1 as stage
import priority as control
import priority_plan as pp
import worker

import models


def test_locked_scope_and_ledger():
    plan = pp.inventory()
    rows = plan["tasks"]
    full = list(inventory.tasks())
    assert len(rows) == 26 and plan["remaining_after"] == 10430 and not plan["automatic_release"]
    assert Counter(r["batch"] for r in rows) == {1: 16, 2: 2, 3: 8}
    assert all(r["kernel"] == "mala" and r["coefficient"] == 1.4 for r in rows)
    assert {r["id"] for r in rows} == {
        r["id"]
        for r in full
        if r["model"] in {"g16", "g64"}
        and r["phase"] == "check"
        and r["budget"] == 1024
        and r["kernel"] == "mala"
        and r["arm"] in pp.ARMS
    }
    assert Counter((r["model"], r["replicate"], r["arm"]) for r in rows if r["batch"] == 2) == {
        ("g64", 1, "w4"): 2
    }
    assert {t["id"] for t in rows} == set(stage.read(control.PRICE_FILE)["quotes"])
    for job in rows:
        valid = {**job, "input_sha256": "c" * 64}
        pp.validate(valid)
        for change in (
            {"kernel": "rwm"},
            {"model": "g32"},
            {"step_size": 1.0},
            {"replicate": 3},
            {"arm": "w8"},
            {"campaign": "old"},
        ):
            with pytest.raises(ValueError):
                pp.validate({**valid, **change})


def test_rehearsal_stream_and_prior_guards():
    for name in ("g16", "g64"):
        a, b = (models.make_inputs(name, i, draws=16, stream="test", priority=True) for i in (1, 2))
        assert np.array_equal(a["design"], b["design"])
        assert all(not np.array_equal(a[k], b[k]) for k in ("initial", *worker.TAPE))
        path, events = models.replay(name, a, "mala", 1.4 / int(name[1:]) ** (1 / 3))
        assert path.shape == (4, 16, int(name[1:])) and events.shape == (4, 16)
        with pytest.raises(ValueError):
            models.make_inputs(name, 2, draws=16, stream="test")
    with pytest.raises(ValueError):
        models.make_inputs("logistic", 1, stream="test", priority=True)


def test_first_gate_before_cuda_or_dirs(monkeypatch, tmp_path):
    floor = 1028 * 2**30
    assert control.check_space(floor) == floor
    with pytest.raises(RuntimeError, match="1028"):
        control.check_space(floor - 1)
    monkeypatch.setattr(stage, "windows_host", lambda: False)
    with pytest.raises(RuntimeError, match="native Windows"):
        control.native(tmp_path, tmp_path, None)


def test_environment_only_model_and_worker_extensions(tmp_path):
    old = {
        "commit": control.prior.COMMIT,
        "source": {**control.EXTENSIONS, "kernel": "fixed"},
        "driver": "test",
    }
    stage.commit(tmp_path / "repair.json", {"preflight": old})
    patched = {
        **old,
        "commit": "d" * 40,
        "source": {**old["source"], **{k: stage.sha(ROOT / k) for k in control.EXTENSIONS}},
    }
    control.check_environment(tmp_path, patched)
    for change in ({"driver": "bad"}, {"source": {**patched["source"], "kernel": "other"}}):
        with pytest.raises(ValueError):
            control.check_environment(tmp_path, {**patched, **change})


@pytest.fixture
def demo(tmp_path, monkeypatch):
    root, source = tmp_path / "result", tmp_path / "first"
    root.mkdir()
    old_inputs = source / "prior/original/inputs"
    old_inputs.mkdir(parents=True)

    def fake_arrays(model, i, *, priority):
        assert priority
        return {
            k: np.array([i if k not in ("design", "response") else 1])
            for k in ("design", "response", "initial", *worker.TAPE)
        }

    old = old_inputs / "g64-1.npz"
    np.savez(old, **fake_arrays("g64", 1, priority=True))
    monkeypatch.setattr(models, "make_inputs", fake_arrays)
    monkeypatch.setattr(control, "OLD_INPUT", stage.sha(old))

    def result(task):
        return {
            "task": task,
            "status": "completed",
            "rehearsal": False,
            "fallback": False,
            "audit": {
                "passed": True,
                "oracle": "independent_numpy",
                "checked_transitions": 6144,
                "rejected": 3000,
                "acceptance_mismatches": 0,
                "rejection_self_transition_mismatches": 0,
                "max_normalized_error": 0.001,
            },
            "delivery": {"undefined": {}, "roundtrip_sha256": hashlib.sha256(b"test").hexdigest()},
            "executor": "sequential" if task["arm"] == "sequential" else "quasi_deer",
            "window": pp.WINDOWS[task["arm"]],
            "memory": {"peak_allocated_bytes": 1, "peak_reserved_bytes": 2},
            "cuda_device": "cuda:0",
            "cuda_allocator_fraction": 0.8,
            "stopping_reason": "output_standard_met",
            "tape_sha256": task["input_sha256"],
            "moved_all_chains": True,
            "primary_nonconstant": True,
            "esjd": 0.01,
            "acceptance_rate": 0.25,
            "rounds": 10,
            "segments": {k: {"progress_per_round": 1.0} for k in ("discard", "retained")},
            "sample_seconds": 1.0,
            "session_seconds": 2.0,
            "end_to_end_seconds": 3.0,
            "audit_seconds": 0.1,
        }

    def path(work, good=True):
        np.savez(work / "path.npz", path=np.zeros((4, 5, 1)), accept=np.full((4, 5), good))

    for t in stage.checks()[:6] + stage.checks()[6:12]:
        if t["kernel"] != "mala":
            continue
        a = (
            (source / "prior" if t["device"] == "cpu" else source)
            / "runs"
            / t["id"]
            / "attempt-001/work"
        )
        a.mkdir(parents=True)
        path(a)
        stage.commit(
            a / "result.json",
            result(
                {
                    **t,
                    "input_sha256": stage.sha(old),
                    "coefficient": 1.4,
                    "step_size": 1.4 / 64 ** (1 / 3),
                }
            ),
        )
    c = SimpleNamespace(root=root, source=source, calls=[], pause=None, fault=None, free=1100 * 2**30)
    monkeypatch.setattr(control, "prior_evidence", lambda s: {"ok": True})
    monkeypatch.setattr(control, "check_environment", lambda s, f: None)
    monkeypatch.setattr(control, "predictions", lambda s: stage.read(control.PRICE_FILE))

    def runner(a, task, file, rscript):
        assert task["id"] not in c.calls and task["id"].startswith("check-")
        pp.validate(task)
        assert stage.sha(file) == task["input_sha256"]
        c.calls.append(task["id"])
        if c.fault == "failed":
            return {"exit_code": 1}
        work = a / "work"
        (work / "r-diagnostics").mkdir(parents=True)
        for k in grid_origin.FILES - {
            "work/result.json",
            "task.json",
            "work/path.npz",
            "work/diagnostics.json",
        }:
            (a / k).write_bytes(b"test")
        path(work, c.fault != "badpair" or task["arm"] != "w4")
        r = result(task)
        if c.fault == "tape" and task["arm"] == "w4":
            r["tape_sha256"] = "other"
        stage.commit(work / "result.json", r)
        stage.commit(
            work / "diagnostics.json",
            {"tensor_device": task["device"], "tensor_dtype": "torch.float64"},
        )
        if len(c.calls) == c.pause:
            (root / "PAUSE").touch()
        return {"exit_code": 0, "worker_seconds": 4.0, "peak_job_commit": 1000, "sampled_rss_peak": 500}

    c.run = lambda: control.drive(
        root,
        source,
        {"commit": "e" * 40},
        None,
        guard=lambda: None,
        space=lambda: c.free,
        runner=runner,
    )
    return c


def test_stops_pairs_replay_and_archive(demo, tmp_path, monkeypatch):
    import recheck

    c = demo
    before = stage.hashes(c.source)
    for count in (1, 16, 18, 25):
        c.pause = count
        with pytest.raises(InterruptedError):
            c.run()
        assert len(c.calls) == count
        (c.root / "PAUSE").unlink()
    summary = c.run()
    assert c.calls == [t["id"] for t in pp.tasks()]
    assert summary["transitions"] == 159744 and summary["new_pairs"] == 20
    assert summary["remaining"] == 10430 and summary["formal"] == summary["calibration"] == 0
    assert len(summary["time_flags"]) > 0 and not summary["automatic_release"]
    assert c.run() == summary and len(c.calls) == 26
    assert stage.hashes(c.source) == before
    receipt = control.pack(c.root)
    assert receipt == control.pack(c.root)
    assert receipt == control.verify_zip(tmp_path / "result-private.zip")

    def one(work, inputs, *, rscript):
        return {
            "passed": True,
            "fresh_r": {"posterior": "1.7.0"},
            "task_id": work.parents[1].name,
            "audit": {"checked_transitions": 6144},
        }

    monkeypatch.setattr(recheck, "one", one)
    out = control.replay(c.root, c.source, tmp_path / "rscript")
    assert out["verified"] == 26 and out["new_sampler_calls"] == 0
    (c.root / "REVIEW.md").write_text("altered")
    with pytest.raises(ValueError, match="manifest"):
        c.run()


def test_gate_failure_and_quarantine(demo):
    c = demo
    c.free = 1028 * 2**30 - 1
    with pytest.raises(RuntimeError, match="1028"):
        c.run()
    assert not c.calls and not list(c.root.iterdir())
    c.free += 1
    c.fault = "failed"
    with pytest.raises(RuntimeError, match="Worker failed"):
        c.run()
    with pytest.raises(RuntimeError, match="Quarantined"):
        c.run()
    assert len(c.calls) == 1


@pytest.mark.parametrize("problem", ["badpair", "tape"])
def test_path_and_tape_integrity(demo, problem):
    c = demo
    c.fault = problem
    with pytest.raises(ValueError, match="tape|acceptance"):
        c.run()
    assert len(c.calls) == 4 and not (c.root / "batch-16.json").exists()


def test_missing_and_changed_evidence(demo):
    c = demo
    c.pause = 3
    with pytest.raises(InterruptedError):
        c.run()
    (c.root / "PAUSE").unlink()
    (c.root / "runs" / c.calls[0] / "attempt-001/receipt.json").unlink()
    with pytest.raises(ValueError, match="receipt"):
        c.run()
    (c.root / "inputs/g64-1.npz").write_bytes(b"changed")
    with pytest.raises(ValueError, match="exact prior"):
        c.run()
    assert len(c.calls) == 3
