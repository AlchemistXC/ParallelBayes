"""Exercise the next-corner input freezer without dispatching science."""

import json
from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prospective_plan"))
from audit_qualification import file_hash
from prepare_gaussian_corner_two import prepare, verify
from qualification_batches import batches


@pytest.fixture
def prior_batch(tmp_path):
    first = tmp_path / "artificial-first-batch"
    first.mkdir()
    asset = first / "fixture.txt"
    asset.write_text("synthetic metadata test only", encoding="utf-8")
    ids = batches()[0]["task_ids"]
    row = dict(attempt=1, status="completed", reason="", elapsed_seconds=0.,
               artifacts=[dict(path=asset.name, sha256=file_hash(asset))])
    ledger = first / "qualification_ledger.jsonl"
    ledger.write_text("".join(json.dumps(dict(row, task_id=task_id)) + "\n" for task_id in ids),
                      encoding="utf-8")
    (first / "batch.json").write_text(json.dumps(dict(scope="first_block", status="completed",
      count=len(ids), ledger_sha256=file_hash(ledger))), encoding="utf-8")
    replay = first / "replay.json"
    observed = dict(passed=True, acceptance_mismatches=0, rejection_self_transition_mismatches=0,
                    checked_warmup_and_retained=1536)
    replay.write_text(json.dumps(dict(scope="first_block", passed=True, new_sampling_calls=0,
                     paths=[dict(observed, task_id=task_id) for task_id in ids])), encoding="utf-8")
    return first, replay


def test_two_inputs_follow_exact_frame_and_verify_without_rng(prior_batch, tmp_path, monkeypatch):
    out = tmp_path / "next-batch"
    prepare(*prior_batch, out)
    before = {p: file_hash(p) for p in out.rglob("*") if p.is_file()}

    def forbidden_rng(*args, **kwargs):
        raise AssertionError("Verification must not generate replacement input")

    monkeypatch.setattr("prepare_gaussian_corner_two.np.random.default_rng", forbidden_rng)
    summary = verify(*prior_batch, out)
    assert (summary["batch"], summary["planned_tasks"], summary["frozen_inputs"],
            summary["science_calls"]) == (2, 64, 2, 0)
    actual = []
    for name in ("replicate-1", "replicate-2"):
        p = out / name / "manifest.json"
        manifest = json.loads(p.read_bytes())
        assert manifest["model"] == "gaussian_d8_m65536"
        assert len(manifest["task_ids"]) == 32
        actual += manifest["task_ids"]
    assert actual == batches()[1]["task_ids"]
    assert {p: file_hash(p) for p in before} == before
    with pytest.raises(FileExistsError):
        prepare(*prior_batch, out)
    with (out / "replicate-1/tape.npz").open("ab") as stream:
        stream.write(b"tamper fixture")
    with pytest.raises(ValueError, match="Frozen input file checksum differs"):
        verify(*prior_batch, out)


def test_unverified_first_block_refused_before_input_generation(prior_batch, tmp_path):
    first, replay = prior_batch
    record = json.loads(replay.read_bytes())
    record["paths"][0]["acceptance_mismatches"] = 1
    replay.write_text(json.dumps(record), encoding="utf-8")
    destination = tmp_path / "unopened"
    with pytest.raises(ValueError, match="independent path verification is incomplete"):
        prepare(first, replay, destination)
    assert not destination.exists()
