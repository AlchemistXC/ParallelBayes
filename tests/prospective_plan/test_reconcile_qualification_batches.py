"""Validate portable cross-batch accounting without sampling."""

import json
from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prospective_plan"))
from audit_qualification import file_hash
from qualification_batches import batches
from reconcile_qualification_batches import reconcile


def sample_ledger(root, directory, task_id, statuses):
    source = root / directory
    source.mkdir()
    result = source / "attempt.json"
    result.write_text("fixture only", encoding="utf-8")
    valid_asset = dict(path=result.name, sha256=file_hash(result))
    ledger = source / "qualification_ledger.jsonl"
    with ledger.open("x", encoding="utf-8", newline="\n") as stream:
        for index, status in enumerate(statuses, 1):
            stream.write(json.dumps(dict(task_id=task_id, attempt=index, elapsed_seconds=2.,
                status=status, reason="fixture failure" if status == "failed" else "",
                artifacts=[valid_asset])) + "\n")
    return ledger


def test_rebases_artifacts_preserves_failure_and_validates_full_denominator(tmp_path):
    root = tmp_path / "received"
    root.mkdir()
    a,b = [entry["task_ids"][0] for entry in batches()[:2]]
    inputs = [sample_ledger(root,"block-1",a,["failed","completed"]),
              sample_ledger(root,"block-2",b,["completed"])]
    before = [file_hash(path) for path in inputs]
    destination = tmp_path / "analysis"
    report = reconcile(root,[(2,"block-2"),(1,"block-1")],destination)
    assert (report["planned"],report["attempted"],report["total_attempts"]) == (880,2,3)
    assert report["first_failures"] == [dict(task_id=a,reason="fixture failure")]
    assert report["new_sampling_calls"] == 0
    rows = [json.loads(value) for value in (destination/"qualification_ledger.jsonl").read_text(
        encoding="utf-8").splitlines()]
    assert [row["task_id"] for row in rows] == [a,a,b]
    assert [row["artifacts"][0]["path"] for row in rows] == [
        "block-1/attempt.json","block-1/attempt.json","block-2/attempt.json"]
    assert [file_hash(path) for path in inputs] == before


def test_rejects_task_in_wrong_batch_before_writing_output(tmp_path):
    root = tmp_path / "received"
    root.mkdir()
    sample_ledger(root,"unexpected",batches()[1]["task_ids"][0],["completed"])
    destination = tmp_path / "analysis"
    with pytest.raises(ValueError,match="outside prespecified batch"):
        reconcile(root,[(1,"unexpected")],destination)
    assert not destination.exists()
