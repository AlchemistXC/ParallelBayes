"""Exercise the 90 + 9 + 24 controller with tiny simulated files, no sampling."""

import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/first_use_v21"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grid_continue as controller
import grid_origin
import grid_plan as gp
import grid_recheck
import grid_return
import grid_snapshot as snap
import phase1 as old
from test_grid_origin import synthetic_origin


@pytest.fixture
def campaign(tmp_path, monkeypatch):
    original, boundary, root = (tmp_path / name for name in ("old", "review", "new"))
    boundary.mkdir()
    root.mkdir()
    with synthetic_origin(original) as base:
        (boundary / "report-zh.md").write_bytes(b"simulated")
        (boundary / "tuning.csv").write_bytes(b"test only")
        old.commit(boundary / "partial-files.json", old.hashes(original))
        monkeypatch.setattr(snap, "PROOFS", {p: old.sha(boundary / p) for p in snap.PROOFS})
        c = SimpleNamespace(
            root=root,
            original=original,
            boundary=boundary,
            fresh={**base["identity"], "commit": "c" * 40},
            winner=3.6,
            calls=[],
            pause_after=None,
            fault=None,
        )

        def runner(attempt, task, inputs, rscript):
            assert task["id"] not in base["results"] and task["id"] not in c.calls
            assert inputs.parent == root / "original/inputs"
            assert old.sha(inputs) == task["input_sha256"]
            c.calls.append(task["id"])
            if c.fault == "crash":
                return {"exit_code": 7}
            work = attempt / "work"
            (work / "r-diagnostics").mkdir(parents=True)
            for filename in grid_origin.FILES - {"task.json", "work/path.npz", "work/result.json"}:
                (attempt / filename).write_bytes(b"test")
            result = deepcopy(next(iter(base["results"].values())))
            result.update(
                task=task,
                tape_sha256=task["input_sha256"],
                esjd=0.014 if task["coefficient"] == c.winner else 0.009,
            )
            fail_pair = task["arm"] == "w32"
            if c.fault == "tape" and fail_pair:
                result["tape_sha256"] = "wrong"
            np.savez(
                work / "path.npz",
                path=np.zeros((4, 5, 1)),
                accept=np.full((4, 5), not (fail_pair and c.fault == "events")),
            )
            old.commit(work / "result.json", result)
            if c.pause_after == len(c.calls):
                (root / "PAUSE").touch()
            return {
                "exit_code": 0,
                "worker_seconds": 4.0,
                "sampled_rss_peak": 10,
                "peak_job_commit": 20,
            }

        c.run = lambda: controller.continue_stage(
            root, original, boundary, c.fresh, None, runner=runner
        )
        yield c


def test_complete_resumable_return_and_replay(campaign, tmp_path, monkeypatch):
    c = campaign
    original = old.hashes(c.original)
    for count in (1, 11):
        c.pause_after = count
        with pytest.raises(InterruptedError):
            c.run()
        assert len(c.calls) == count
        with pytest.raises(InterruptedError):
            c.run()
        (c.root / "PAUSE").unlink()
    report = c.run()
    assert c.calls == [t["id"] for t in gp.inventory()["tasks"]]
    assert report == c.run()
    assert report["selected"]["logistic"]["rwm"] == 3.6
    assert report["completed"] == 123 and report["new_completed"] == 33
    assert report["audit"]["checked_transitions"] == 123 * 6144
    assert report["paired_checks"] == 16 and report["remaining_calls"] == 10456
    assert not report["automatic_release"] and old.hashes(c.original) == original
    archive = tmp_path / "private.zip"
    grid_return.pack(c.root, archive)
    assert grid_return.verify(archive, check_root=c.root)["sha256"] == old.sha(archive)

    def replay(work, inputs, *, rscript):
        assert inputs == c.root / "original/inputs"
        return {
            "passed": True,
            "task_id": old.read(work / "result.json")["task"]["id"],
            "audit": {"checked_transitions": 6144},
        }

    monkeypatch.setattr(grid_recheck.recheck, "one", replay)
    verified = grid_recheck.verify(c.root, rscript="mock")
    assert verified["verified"] == 123 and verified["paired_checks"] == 16
    (c.root / "REVIEW.md").write_bytes(b"changed")
    with pytest.raises(ValueError):
        c.run()


def test_still_at_boundary(campaign):
    c = campaign
    c.winner = 4.8
    for _ in range(2):
        with pytest.raises(RuntimeError, match="STOP after 9"):
            c.run()
    assert len(c.calls) == 9 and old.read(c.root / "selection.json")["review"]
    assert not (c.root / "summary.json").exists()


def test_untrusted_inputs_and_environment(campaign):
    c = campaign
    c.fresh["platform"] = "changed"
    with pytest.raises(ValueError, match="platform"):
        c.run()
    c.fresh.pop("platform")
    p = c.boundary / "partial-files.json"
    before = p.read_bytes()
    p.write_bytes(b"{}")
    with pytest.raises(ValueError, match="inventory SHA"):
        c.run()
    p.write_bytes(before)
    next((c.original / "inputs").glob("*.npz")).write_bytes(b"altered")
    with pytest.raises(ValueError, match="1,276"):
        c.run()
    assert not c.calls


def test_missing_receipt_or_changed_copy_never_relaunched(campaign):
    c = campaign
    c.pause_after = 2
    with pytest.raises(InterruptedError):
        c.run()
    (c.root / "PAUSE").unlink()
    (c.root / "runs" / c.calls[0] / "attempt-001/receipt.json").unlink()
    with pytest.raises(ValueError, match="Unsealed"):
        c.run()
    (c.root / "original/identity.json").write_bytes(b"changed")
    with pytest.raises(ValueError, match="Saved evidence"):
        c.run()
    assert len(c.calls) == 2


@pytest.mark.parametrize("fault,match", [("events", "acceptance events"), ("tape", "tape")])
def test_bad_pair(campaign, fault, match):
    c = campaign
    c.fault = fault
    with pytest.raises(ValueError, match=match):
        c.run()
    assert len(c.calls) == 12 and not (c.root / "summary.json").exists()


def test_failed_worker_is_quarantined(campaign):
    c = campaign
    c.fault = "crash"
    with pytest.raises(RuntimeError, match="Worker failed"):
        c.run()
    with pytest.raises(RuntimeError, match="Quarantined"):
        c.run()
    assert len(c.calls) == 1


def test_native_guard_and_disjoint(tmp_path, monkeypatch):
    monkeypatch.setattr(old, "windows_host", lambda: False)
    with pytest.raises(RuntimeError, match="native Windows"):
        controller.native(tmp_path, tmp_path, tmp_path, None)
    with pytest.raises(ValueError, match="separate"):
        snap.disjoint(tmp_path, tmp_path / "a")
