"""Synthetic stop, process boundaries and receipt history. No CUDA sampling."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pytest
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/first_use_v21"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cuda_resume as fix
import grid_continue as grid
import grid_origin
import grid_return
import grid_snapshot as snap
import phase1 as stage
import worker
from test_grid_origin import synthetic_origin


def test_real_torch_allocator_index_without_gpu():
    # Exercise PyTorch's own argument parser, stubbing only driver initialization and native writes.
    with (
        patch.object(torch.cuda.memory, "_lazy_init"),
        patch.object(torch._C, "_cuda_setMemoryFraction", create=True) as setter,
    ):
        with pytest.raises(ValueError, match="specified index"):
            torch.cuda.set_per_process_memory_fraction(0.8, torch.device("cuda"))
        torch.cuda.set_per_process_memory_fraction(0.8, torch.device("cuda:0"))
        setter.assert_called_once_with(0.8, 0)


def test_allocator_and_readback(monkeypatch):
    writes = []
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.cuda, "device_count", lambda: 1)
    monkeypatch.setattr(torch.cuda, "init", lambda: None)
    monkeypatch.setattr(torch.cuda, "get_device_name", lambda i: "NVIDIA GeForce RTX 5080")
    monkeypatch.setattr(
        torch.cuda, "set_per_process_memory_fraction", lambda f, d: writes.append((f, d.index))
    )
    monkeypatch.setattr(torch.cuda, "get_per_process_memory_fraction", lambda d: 0.8)
    assert worker.configure_cuda() == torch.device("cuda:0") and writes == [(0.8, 0)]
    monkeypatch.setattr(torch.cuda, "get_per_process_memory_fraction", lambda d: 1.0)
    with pytest.raises(RuntimeError, match="readback"):
        worker.configure_cuda()
    monkeypatch.setattr(torch.cuda, "device_count", lambda: 2)
    with pytest.raises(RuntimeError, match="single"):
        worker.configure_cuda()


def test_schedule_and_host_guard(monkeypatch, tmp_path):
    inv = fix.inventory()
    assert inv["tasks"] == stage.checks()[6:] and inv["total_new"] == 18
    assert inv["tasks"][0]["id"] == fix.FAILED and not inv["automatic_release"]
    assert sum(t["device"] == "cuda" for t in inv["tasks"]) == 12
    monkeypatch.setattr(stage, "windows_host", lambda: False)
    with pytest.raises(RuntimeError, match="native Windows"):
        fix.native(tmp_path, tmp_path, tmp_path, None)


@pytest.fixture
def stopped(tmp_path, monkeypatch):
    orig, bdy, src, review, dest = (
        tmp_path / n for n in ("original", "boundary", "grid1", "review", "repair")
    )
    for d in (bdy, src, review, dest):
        d.mkdir()
    (src / ".writer").write_bytes(b"0")
    env = {"source": {fix.WORKER: fix.OLD_WORKER, "kernel": "unchanged"}}
    with synthetic_origin(orig, env) as base:
        (bdy / "report-zh.md").write_bytes(b"old")
        (bdy / "tuning.csv").write_bytes(b"csv")
        stage.commit(bdy / "partial-files.json", stage.hashes(orig))
        monkeypatch.setattr(snap, "PROOFS", {k: stage.sha(bdy / k) for k in snap.PROOFS})
        fresh = {**base["identity"], "commit": fix.PREVIOUS}
        fixed = {
            **fresh,
            "commit": "b" * 40,
            "source": {**env["source"], fix.WORKER: stage.sha(stage.CODE / "worker.py")},
        }
        parent = snap.identity

        def old_identity(f, p):
            return {**parent(f, p), "continuation_source": fix.OLD_GRID}

        monkeypatch.setattr(snap, "identity", old_identity)
        c = SimpleNamespace(
            source=src, dest=dest, review=review, fresh=fixed, calls=[], pause=None, fault=None
        )

        def runner(a, job, inputs, rscript):
            name = job["id"]
            path = a / "work"
            path.mkdir()
            for file in ("launch.json", "stdout.log", "stderr.log"):
                (a / file).write_bytes(b"test")
            if a.is_relative_to(src) and name == fix.FAILED:
                stage.commit(
                    path / "result.json",
                    {"task": job, "rehearsal": False, "status": "failed", "error": fix.ERROR},
                )
                (path / "failed.log").write_text("set_per_process_memory_fraction\n" + fix.ERROR + "\n")
                return {"exit_code": 1, "worker_seconds": 1.90}
            if a.is_relative_to(dest):
                assert name not in c.calls and inputs.parent == dest / "prior/original/inputs"
                c.calls.append(name)
                if c.fault == "crash":
                    return {"exit_code": 1}
                if len(c.calls) == c.pause:
                    (dest / "PAUSE").touch()
            (path / "r-diagnostics").mkdir()
            for file in grid_origin.FILES - {"task.json", "work/path.npz", "work/result.json"}:
                (a / file).write_bytes(b"test")
            result = {
                **next(iter(base["results"].values())),
                "task": job,
                "tape_sha256": stage.sha(inputs),
                "esjd": 0.014 if job["coefficient"] == 3.6 else 0.009,
            }
            if job["device"] == "cuda":
                result.update(
                    cuda_device="cuda:0",
                    cuda_allocator_fraction=0.8,
                    memory={"peak_allocated_bytes": 100, "peak_reserved_bytes": 200},
                )
                if c.fault == "peak":
                    result["memory"] = {}
            np.savez(path / "path.npz", path=np.zeros((4, 5, 1)), accept=np.ones((4, 5), bool))
            stage.commit(path / "result.json", result)
            return {
                "exit_code": 0,
                "worker_seconds": 4.0,
                "sampled_rss_peak": 10,
                "peak_job_commit": 20,
            }

        with pytest.raises(RuntimeError, match="Worker failed"):
            grid.continue_stage(src, orig, bdy, fresh, None, runner=runner)
        for f in fix.PROOFS:
            (review / f).write_bytes(b"stub")
        monkeypatch.setattr(fix, "REPORT", stage.sha(review / "report-zh.md"))

        def sign():
            files = snap.files(src)
            assert len(files) == 1500
            monkeypatch.setattr(fix, "EXPECTED_BYTES", sum(p.stat().st_size for p in files.values()))
            (review / "partial-files.json").write_text(json.dumps(stage.hashes(src)))

        sign()
        c.sign = sign
        c.run = lambda: fix.recover(dest, src, review, c.fresh, None, runner=runner)
        yield c


def test_recover_and_return(stopped, tmp_path, monkeypatch):
    import recheck

    c = stopped
    before = stage.hashes(c.source)
    c.pause = 1
    with pytest.raises(InterruptedError):
        c.run()
    assert c.calls == [fix.FAILED]
    (c.dest / "PAUSE").unlink()
    summary = c.run()
    assert summary["paired_checks"] == 16 and summary["completed"] == 123
    assert (
        summary["recorded_attempts"] == 124 and summary["failed_attempts"][0]["worker_seconds"] == 1.9
    )
    assert summary["known_worker_seconds"] == pytest.approx(410.63 + 33 * 4 + 1.9)
    assert summary["audit"]["checked_transitions"] == 755712
    assert c.run() == summary and before == stage.hashes(c.source)
    assert c.calls == [t["id"] for t in fix.inventory()["tasks"]]
    dest = tmp_path / "local.zip"
    grid_return.pack(c.dest, dest)
    assert grid_return.verify(dest, check_root=c.dest)["sha256"] == stage.sha(dest)

    def one(folder, inputs, rscript):
        assert inputs == c.dest / "prior/original/inputs"
        return {
            "task_id": folder.parents[1].name,
            "passed": True,
            "audit": {"checked_transitions": 6144},
        }

    monkeypatch.setattr(recheck, "one", one)
    assert fix.replay(c.dest, "mock")["verified"] == 123
    (c.dest / "prior/runs" / fix.FAILED / "attempt-001/stderr.log").write_bytes(b"changed")
    with pytest.raises(ValueError, match="SHA256"):
        c.run()


def test_block_bad_proof_or_environment(stopped):
    c = stopped
    c.fresh["source"]["kernel"] = "tampered"
    with pytest.raises(ValueError, match="source"):
        c.run()
    c.fresh["source"]["kernel"] = "unchanged"
    (c.review / "report-zh.md").write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest"):
        c.run()
    assert not c.calls


def test_other_failure_never_retried(stopped):
    c = stopped
    a = c.source / "runs" / fix.FAILED / "attempt-001"
    f = a / "work/result.json"
    f.write_text(json.dumps({**stage.read(f), "error": "CUDA out of memory"}))
    receipt = a / "receipt.json"
    receipt.write_text(json.dumps({**stage.read(receipt), "files": stage.hashes(a)}))
    c.sign()
    with pytest.raises(ValueError, match="pre-sampling"):
        c.run()
    assert not c.calls


def test_quarantine_new_failure(stopped):
    c = stopped
    c.fault = "crash"
    with pytest.raises(RuntimeError, match="Worker failed"):
        c.run()
    with pytest.raises(RuntimeError, match="Quarantined"):
        c.run()
    assert c.calls == [fix.FAILED]


def test_no_credit_without_peak(stopped):
    c = stopped
    c.fault = "peak"
    with pytest.raises(ValueError, match="peak memory"):
        c.run()
    assert c.calls == [fix.FAILED]


def test_budget_is_provisional_and_includes_failure():
    from cuda_budget import sensitivity

    values = sensitivity()
    assert values["known_worker_seconds"] == pytest.approx(2996.91)
    assert values["measured"] + values["unmeasured"] == 24 and not values["automatic_release"]
    for label, plan_time in (("base", 166.868), ("stress", 288.316)):
        part = values[label]
        assert part["planned_transfer"]["later_hours"] == pytest.approx(plan_time, abs=0.001)
        assert (
            part["no_transfer"]["remaining_hours"]
            < part["direct_arms_only"]["remaining_hours"]
            < part["planned_transfer"]["remaining_hours"]
        )
    assert values["stress"]["no_transfer"]["required_capacity_hours"] == pytest.approx(
        158.06, abs=0.001
    )


def test_wrong_input_cannot_buy_a_retry(stopped):
    c = stopped
    a = c.source / "runs" / fix.FAILED / "attempt-001"
    task = stage.read(a / "task.json")
    task["step_size"] *= 2
    (a / "task.json").write_text(json.dumps(task))
    c.sign()
    with pytest.raises(ValueError, match="pre-sampling"):
        c.run()
    assert not c.calls


def test_missing_partial_inventory_member(stopped):
    c = stopped
    manifest = c.review / "partial-files.json"
    hashes = json.loads(manifest.read_bytes())
    hashes.pop("runs/" + fix.FAILED + "/attempt-001/receipt.json")
    manifest.write_text(json.dumps(hashes))
    with pytest.raises(ValueError, match="1,500"):
        c.run()
    assert not c.calls
