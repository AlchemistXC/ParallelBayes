"""Synthetic receipts and tiny arrays only. No sampler or production inputs."""

import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/first_use_v21"))
import grid_plan as gp
import grid_recheck as replay
import phase1 as stage
import plan


def row(task):
    pair = f"{task['model']}-{task['replicate']}"
    family = "logistic" if task["model"].startswith("logistic") else "gaussian"
    target = gp.ORIGINAL_WINNERS[family][task["kernel"]]
    return {
        "task": dict(task, input_sha256=pair, step_size=math.nextafter(task["step_size"], math.inf)),
        "tape_sha256": "tape-" + pair,
        "status": "completed",
        "fallback": False,
        "rehearsal": False,
        "esjd": 10 - abs(task["coefficient"] - target),
        "moved_all_chains": True,
        "primary_nonconstant": True,
        "audit": {
            "passed": True,
            "oracle": "independent_numpy",
            "checked_transitions": 6144,
            "acceptance_mismatches": 0,
            "rejection_self_transition_mismatches": 0,
            "max_normalized_error": 0.01,
        },
        "sample_seconds": 0.25,
        "session_seconds": 0.5,
        "end_to_end_seconds": 0.75,
        "audit_seconds": 0.1,
        "acceptance_rate": 0.5,
        "rounds": 10,
        "segments": {},
        "memory": {},
        "delivery": {"undefined": {}},
    }


@pytest.fixture
def tree(tmp_path, monkeypatch):
    identity = {"commit": "test"}
    binding = stage.digest(identity)
    orig = {t["id"]: row(t) for t in plan.tuning()}
    added = {t["id"]: row(t) for t in gp.extra()}
    locked = gp.select(orig, added)
    inputs = {}
    old = {
        "binding": "old",
        "results": orig,
        "inputs": inputs,
        "records": [{"id": name, "worker_seconds": 1.0} for name in orig],
    }
    records = old["records"].copy()
    for t in gp.extra() + gp.checks(locked):
        result = row(t)
        task = result["task"]
        inputs[task["input_sha256"] + ".npz"] = task["input_sha256"]
        d = tmp_path / "runs" / t["id"] / "attempt-001"
        (d / "work").mkdir(parents=True)
        stage.commit(d / "task.json", task)
        stage.commit(d / "work/result.json", result)
        np.savez(d / "work/path.npz", accept=np.ones((4, 2), bool), path=np.zeros((4, 2, 1)))
        for rel in replay.grid_origin.FILES:
            path = d / rel
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"mock")
        receipt = {
            "worker_seconds": 1.0,
            "exit_code": 0,
            "status": "completed",
            "sampled_rss_peak": 1,
            "peak_job_commit": 1,
            "task": task,
            "binding": binding,
            "files": stage.hashes(d),
        }
        stage.commit(d / "receipt.json", receipt)
        records.append(replay.grid_origin.record(d, receipt, result))
    locked.update(binding=binding, extra_records_sha256=stage.digest(records[90:99]))
    stage.commit(tmp_path / "selection.json", locked)
    stage.commit(tmp_path / "SHA256.json", {})
    summary = {
        "original_commit": gp.BASE_COMMIT,
        "commit": identity["commit"],
        "original_binding": "old",
        "binding": binding,
        "known_worker_seconds": 123.0,
        "records": records,
        "selected": locked["selected"],
        "paired_checks": 16,
        "previous_incomplete_attempts": [],
        "forecast": stage.estimate.forecast({k: 1.0 for k in stage.estimate.MATCH}),
    }
    monkeypatch.setattr(replay.grid_origin, "validate", lambda root: old)
    monkeypatch.setattr(replay.grid_snapshot, "audit_snapshot", lambda root: identity)
    monkeypatch.setattr(replay.grid_return, "verify_manifest", lambda root: summary)
    return tmp_path, summary


def test_all_123_replayed_against_original_inputs(tree, monkeypatch):
    root, summary = tree
    visited = []

    def one(work, inputs, *, rscript):
        name = work.parents[1].name
        assert work.parents[3] == (root / "original" if len(visited) < 90 else root)
        assert inputs == root / "original/inputs" and rscript == "local"
        visited.append(name)
        return {"task_id": name, "passed": True, "audit": {"checked_transitions": 6144}}

    monkeypatch.setattr(replay.recheck, "one", one)
    out = replay.verify(root, rscript="local")
    assert visited == [r["id"] for r in summary["records"]]
    assert out["verified"] == 123 and out["paired_checks"] == 16 and out["new_sampler_calls"] == 0


def test_rejects_stale_summary_and_decision(tree):
    root, summary = tree
    summary["records"][-1]["worker_seconds"] = 100.0
    with pytest.raises(ValueError, match="summary"):
        replay.verify(root)
    (root / "selection.json").write_text("{}")
    with pytest.raises(ValueError, match="selection"):
        replay.verify(root)


def test_rejects_changed_delivery_and_previous_sealed_attempt(tree):
    root, _ = tree
    d = root / "runs" / gp.extra()[0]["id"] / "attempt-001"
    (d / "work/path.npz").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="Receipt"):
        replay.verify(root)
    d.rename(d.with_name("attempt-002"))
    d.mkdir()
    stage.commit(d / "receipt.json", {"status": "failed"})
    with pytest.raises(ValueError, match="attempt history"):
        replay.verify(root)


def test_requires_exact_input_tape_and_step_in_each_block(tmp_path):
    key = "input", "tape", 0.1
    for wrong in (("other", "tape", 0.1), ("input", "other", 0.1), ("input", "tape", 0.11)):
        groups = {i: {a: (key, tmp_path) for a in plan.ARMS} for i in range(8)}
        groups[0]["w32"] = wrong, tmp_path
        with pytest.raises(ValueError, match="input, tape or step"):
            replay._compare_pairs(groups)


def test_cli_cannot_write_inside_return(tmp_path, monkeypatch):
    report = tmp_path / "report.json"
    monkeypatch.setattr(
        sys,
        "argv",
        ["grid_recheck", "--root", str(tmp_path), "--rscript", sys.executable, "--output", str(report)],
    )
    with pytest.raises(SystemExit):
        replay.main()
    assert not report.exists()
