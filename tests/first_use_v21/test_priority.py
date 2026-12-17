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
import middle_plan as mp
import phase1 as stage
import priority as control
import priority_plan as pp
import worker
from middle import Middle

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
            "window": (mp if task.get("campaign") == mp.VERSION else pp).WINDOWS[task["arm"]],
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
        (mp if task.get("campaign") == mp.VERSION else pp).validate(task)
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
        path(work, c.fault != "badpair" or task["arm"] not in ("w4", "w8"))
        r = result(task)
        if c.fault == "tape" and task["arm"] in ("w4", "w8"):
            r["tape_sha256"] = "other"
        stage.commit(work / "result.json", r)
        stage.commit(
            work / "diagnostics.json",
            {"tensor_device": task["device"], "tensor_dtype": "torch.float64"},
        )
        if len(c.calls) == c.pause:
            (c.root / "PAUSE").touch()
        return {"exit_code": 0, "worker_seconds": 4.0, "peak_job_commit": 1000, "sampled_rss_peak": 500}

    c.runner = runner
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


def test_middle_ledger_and_validation():
    rows = mp.tasks()
    expected = {
        r["id"]
        for r in inventory.tasks()
        if r["phase"] == "check"
        and r["model"] in ("g16", "g64")
        and r["budget"] == 1024
        and r["arm"] in ("w8", "w16")
        and r["kernel"] == "mala"
    }
    assert {t["id"] for t in rows} == expected == set(stage.read(Middle.price_file)["quotes"])
    assert len(rows) == 16 and not expected.intersection(t["id"] for t in pp.tasks())
    assert Counter(t["batch"] for t in rows) == {1: 8, 2: 4, 3: 4}
    info = mp.inventory()
    assert info["new_transitions"] == 98304 and info["remaining_after"] == 10414
    assert (
        not info["automatic_release"]
        and info["budget_hours"] == 418.59
        and info["minimum_free_gib"] == 1028
    )
    for row in rows:
        valid = {**row, "input_sha256": "b" * 64}
        mp.validate(valid)
        with pytest.raises(ValueError):
            pp.validate(valid)
        for change in (
            {"campaign": pp.VERSION},
            {"kernel": "rwm"},
            {"arm": "w32"},
            {"step_size": 2.0},
            {"replicate": True},
        ):
            with pytest.raises(ValueError):
                worker.valid_task({**valid, **change}, True)


@pytest.fixture
def middle_demo(demo, tmp_path, monkeypatch):
    c = demo
    c.run()
    assert len(c.calls) == 26
    prev = c.root
    c.root = tmp_path / "middle"
    c.root.mkdir()
    c.calls.clear()
    campaign = Middle(prev)
    c.campaign = campaign
    monkeypatch.setattr(mp, "PRIOR_SEAL", stage.sha(prev / "SHA256.json"))
    monkeypatch.setattr(mp, "PRIOR_COMMIT", "e" * 40)
    import middle

    monkeypatch.setattr(middle, "PRIOR_SUMMARY", stage.sha(prev / "summary.json"))
    monkeypatch.setattr(campaign, "check_environment", lambda fresh: None)
    monkeypatch.setattr(campaign, "predictions", lambda old: stage.read(Middle.price_file))
    c.run = lambda: control.drive(
        c.root,
        c.source,
        {"commit": "f" * 40},
        None,
        guard=lambda: None,
        space=lambda: c.free,
        runner=c.runner,
        campaign=campaign,
    )
    return c


def test_middle_resume_close_and_readonly(middle_demo, tmp_path, monkeypatch):
    import recheck

    c = middle_demo
    before = stage.hashes(c.campaign.previous)
    c.free = 1028 * stage.GIB - 1
    with pytest.raises(RuntimeError, match="1028"):
        c.run()
    assert not c.calls and not list(c.root.iterdir())
    c.free += 1
    for n in (1, 8, 12, 15):
        c.pause = n
        with pytest.raises(InterruptedError):
            c.run()
        assert len(c.calls) == n
        (c.root / "PAUSE").unlink()
    s = c.run()
    assert s["transitions"] == 98304 and s["new_pairs"] == 16 and s["pairs_including_prior"] == 40
    assert s["completed_total"] == 165 and s["remaining"] == 10414 and not s["automatic_release"]
    assert c.calls == [t["id"] for t in mp.tasks()]
    assert c.run() == s and len(c.calls) == 16
    assert stage.hashes(c.campaign.previous) == before
    assert stage.read(c.root / "inputs.json") == stage.read(c.campaign.previous / "inputs.json")
    zip_info = control.pack(c.root, plan=mp)
    assert zip_info == control.verify_zip(tmp_path / "middle-private.zip", c.root, plan=mp)
    with pytest.raises(ValueError):
        control.verify_zip(tmp_path / "middle-private.zip")
    monkeypatch.setattr(
        recheck,
        "one",
        lambda work, inputs, *, rscript: {
            "passed": True,
            "fresh_r": {"posterior": "1.7.0"},
            "task_id": work.parents[1].name,
            "audit": {"checked_transitions": 6144},
        },
    )
    replay = control.replay(c.root, c.source, tmp_path / "rscript", campaign=c.campaign)
    assert replay["verified"] == 16 and replay["new_sampler_calls"] == 0
    (c.root / "qualification.csv").write_text("bad")
    with pytest.raises(ValueError, match="manifest"):
        c.run()


@pytest.mark.parametrize("fault", ["badpair", "tape", "failed"])
def test_middle_first_bad_pair_stops(middle_demo, fault):
    c = middle_demo
    c.fault = fault
    with pytest.raises((ValueError, RuntimeError), match="acceptance|tape|Worker failed"):
        c.run()
    assert len(c.calls) == 1 and not (c.root / "batch-8.json").exists()
    with pytest.raises((ValueError, RuntimeError), match="acceptance|tape|Quarantined"):
        c.run()
    assert len(c.calls) == 1


@pytest.mark.parametrize("earlier", [True, False])
def test_middle_never_repairs_missing_input(middle_demo, earlier):
    c = middle_demo
    c.pause = 2
    with pytest.raises(InterruptedError):
        c.run()
    (c.root / "PAUSE").unlink()
    ((c.campaign.previous if earlier else c.root) / "inputs/g16-1.npz").unlink()
    with pytest.raises(ValueError, match="manifest|input"):
        c.run()
    assert len(c.calls) == 2
