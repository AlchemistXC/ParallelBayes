"""Read-only boundary checks on synthetic receipts, never native execution."""

import hashlib
import json
import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "r-package/inst/python"))
sys.path.insert(0, str(ROOT / "scripts/first_use_v21"))

import grid_origin as origin
import grid_plan as gp
import phase1 as stage
import plan


@contextmanager
def synthetic_origin(root, identity=None):
    """Use Mac scores with tiny mock files; isolate binary-only checks in other tests."""
    root.mkdir(parents=True, exist_ok=True)
    (root / ".writer").write_bytes(b"0")
    (root / "inputs").mkdir()
    inventory = stage.inventory()
    environment = {
        "identity": plan.VERSION,
        "commit": gp.BASE_COMMIT,
        "plan_sha256": stage.digest(inventory),
        "source": {"simulated": "test only"},
        **(identity or {}),
    }
    inputs = {}
    for name in {f"{t['model']}-{t['replicate']}.npz" for t in inventory["tasks"]}:
        path = root / "inputs" / name
        path.write_bytes(name.encode())
        inputs[name] = stage.sha(path)
    binding = stage.digest({"environment": environment, "files": inputs})
    stage.commit(root / "identity.json", environment)
    stage.commit(root / "inputs.json", inputs)
    stage.commit(root / "plan.json", inventory)
    reference = origin._reference()
    records, results = [], {}
    for item in plan.tuning():
        name = f"{item['model']}-{item['replicate']}.npz"
        key = item["id"]
        task = {**item, "input_sha256": inputs[name]}
        attempt = root / "runs" / key / "attempt-001"
        (attempt / "work/r-diagnostics").mkdir(parents=True)
        for filename in origin.FILES - {"work/result.json", "task.json"}:
            (attempt / filename).write_bytes(b"test")
        result = {
            "task": task,
            "status": "completed",
            "rehearsal": False,
            "fallback": False,
            "memory": {},
            "executor": "sequential",
            "rounds": 1536,
            "window": 1,
            "segments": {},
            "stopping_reason": "output_standard_met",
            "tape_sha256": inputs[name],
            "esjd": float(reference[key]["esjd"]),
            "acceptance_rate": float(reference[key]["acceptance"]),
            "moved_all_chains": True,
            "primary_nonconstant": True,
            "sample_seconds": 1.0,
            "session_seconds": 2.0,
            "end_to_end_seconds": 3.0,
            "audit_seconds": 0.5,
            "audit": {
                "passed": True,
                "oracle": "independent_numpy",
                "checked_transitions": 6144,
                "max_normalized_error": 1e-6,
                "acceptance_mismatches": 0,
                "rejection_self_transition_mismatches": 0,
                "rejected": int(reference[key]["all_rejections"]),
            },
            "delivery": {"undefined": {}, "roundtrip_sha256": hashlib.sha256(b"test").hexdigest()},
        }
        stage.commit(attempt / "task.json", task)
        stage.commit(attempt / "work/result.json", result)
        receipt = {
            "task": task,
            "binding": binding,
            "status": "completed",
            "exit_code": 0,
            "files": stage.hashes(attempt),
            "worker_seconds": 410.63 / 90,
            "sampled_rss_peak": 123,
            "peak_job_commit": 456,
        }
        stage.commit(attempt / "receipt.json", receipt)
        records.append(origin.record(attempt, receipt, result))
        results[key] = result
    locked = plan.select(results)
    locked.update(binding=binding, tuning_records_sha256=stage.digest(records))
    stage.commit(root / "selection.json", locked)
    with (
        patch.object(origin, "_read_tape", side_effect=lambda p: (stage.sha(p), None)),
        patch.object(origin, "_verify_path"),
    ):
        yield origin.validate(root)


def test_original_read_only_and_exact_stop(tmp_path):
    root = tmp_path / "paused"
    with synthetic_origin(root) as data:
        before = stage.hashes(root)
        assert data["selection"]["selected"] == gp.ORIGINAL_WINNERS
        assert data["selection"]["review"] == ["logistic/rwm: examine grid boundary"]
        assert len(data["records"]) == 90 and len(data["inputs"]) == 11
        assert len(before) == 1276 and origin.validate(root) == data and stage.hashes(root) == before
        (root / "runs" / plan.checks()[0]["id"]).mkdir()
        with pytest.raises(ValueError, match="only the 90"):
            origin.validate(root)


def test_reject_corruption_and_rewritten_receipt(tmp_path):
    root = tmp_path / "paused"
    with synthetic_origin(root):
        folder = root / "runs" / plan.tuning()[0]["id"]
        attempt = folder / "attempt-001"
        (attempt / "work/r-diagnostics/draws.f64.roundtrip").write_bytes(b"fail")
        with pytest.raises(ValueError, match="receipt or files"):
            origin.validate(root)
        receipt = stage.read(attempt / "receipt.json")
        receipt["files"] = stage.hashes(attempt)
        (attempt / "receipt.json").write_text(json.dumps(receipt))
        with pytest.raises(ValueError, match="R bytes"):
            origin.validate(root)
        (folder / "attempt-002").mkdir()
        with pytest.raises(ValueError, match="single original"):
            origin.validate(root)


def test_reject_changed_original_input_and_identity(tmp_path):
    root = tmp_path / "paused"
    with synthetic_origin(root):
        (root / "inputs" / "logistic-1.npz").write_bytes(b"changed")
        with pytest.raises(ValueError, match="inputs or manifest"):
            origin.validate(root)
        (root / "identity.json").write_text(
            json.dumps({"identity": plan.VERSION, "commit": "different"})
        )
        with pytest.raises(ValueError, match="identity"):
            origin.validate(root)


def test_reject_selection_override(tmp_path):
    root = tmp_path / "paused"
    with synthetic_origin(root) as data:
        altered = {**data["selection"], "review": []}
        (root / "selection.json").write_text(json.dumps(altered))
        with pytest.raises(ValueError, match="boundary selection"):
            origin.validate(root)


def test_original_record_digest_binds_receipt_timing(tmp_path):
    root = tmp_path / "paused"
    with synthetic_origin(root):
        path = root / "runs" / plan.tuning()[0]["id"] / "attempt-001/receipt.json"
        altered = {**stage.read(path), "worker_seconds": 7.5}
        path.write_text(json.dumps(altered))
        with pytest.raises(ValueError, match="record digest"):
            origin.validate(root)


def test_preserve_cross_platform_step_under_original_binding(tmp_path):
    p = stage.inventory()
    t = p["tasks"][0]
    original = t["step_size"]
    t["step_size"] = float(np.nextafter(original, np.inf))
    stage.commit(tmp_path / "plan.json", p)
    identity = {"identity": plan.VERSION, "commit": gp.BASE_COMMIT, "plan_sha256": stage.digest(p)}
    assert origin._inventory(tmp_path, identity)[0]["step_size"] == t["step_size"]
    t["step_size"] = original * 1.01
    (tmp_path / "plan.json").write_text(json.dumps(p))
    identity["plan_sha256"] = stage.digest(p)
    with pytest.raises(ValueError, match="inventory"):
        origin._inventory(tmp_path, identity)


def test_tape_and_event_comparison(tmp_path):
    from parallelbayes.torch_backend.sampling import tape_hash
    from reconstruct_tuning import measure

    x = np.zeros((4, 1536, 8), dtype=np.float64)
    event = np.zeros((4, 1536), dtype=np.bool_)
    event[:, 600:] = True
    x[:, 600:, 0] = np.arange(1, 937)
    initial = np.zeros((4, 8))
    a = {"noise": x, "log_uniform": np.full((4, 1536), -1.0), "directions": np.ones_like(x)}
    np.savez(tmp_path / "inputs.npz", **a, initial=initial)
    h, i = origin._read_tape(tmp_path / "inputs.npz")
    assert h == tape_hash(a) and np.array_equal(i, initial)

    (tmp_path / "work").mkdir()
    np.savez(tmp_path / "work/path.npz", path=x, accept=event)
    summary = measure(x, event)
    result = {
        "task": {"model": "g8", "id": "test-only"},
        "audit": {"rejected": summary["all_rejections"]},
        "esjd": summary["esjd"],
        "acceptance_rate": summary["acceptance"],
        "moved_all_chains": True,
        "primary_nonconstant": True,
    }
    origin._verify_path(tmp_path, result, summary, i)
    with pytest.raises(ValueError, match="events or jumps"):
        origin._verify_path(tmp_path, result, {**summary, "event_sha256": "wrong"}, i)
    i[0, 0] = -0.0
    with pytest.raises(ValueError, match="events or jumps"):
        origin._verify_path(tmp_path, result, summary, i)
