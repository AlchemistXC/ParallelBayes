"""Verify pairing and boundaries in the Gaussian part of the 880-task plan."""

from pathlib import Path
import sys

import numpy as np
import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prospective_plan"))
from audit_qualification import file_hash
from gaussian_qualification_plan import describe, grouped_plan
from prepare_gaussian_qualification import prepare, verify
from qualification_batches import batches


def test_groups_cover_corners_intermediate_and_longest():
    records = describe()
    assert (records["gaussian_tasks"], records["input_groups"]) == (576, 30)
    assert [batch["task_count"] for batch in grouped_plan()[:7]] == [32, 64, 32, 64, 64, 64, 64]
    assert [batch["task_count"] for batch in grouped_plan()[7:13]] == [24] * 6
    assert sorted(batch["task_count"] for batch in grouped_plan()[13:]) == [8, 8, 16, 16]
    assert records["new_sampling_calls"] == 0


def test_same_replicate_on_different_targets_keeps_distinct_input_groups():
    first_third = describe(3)["batches"][0]["inputs"][0]
    assert (first_third["dimension"], first_third["rows"], first_third["retained"]) == (128, 256, 1024)
    seventh = describe(7)["batches"][0]["inputs"]
    assert [(g["dimension"], g["rows"], g["replicate"]) for g in seventh] == [
        (8, 65536, 3), (128, 65536, 3)]
    assert sorted(task for group in seventh for task in group["task_ids"]) == sorted(batches()[6]["task_ids"])
    with pytest.raises(ValueError, match="no planned Gaussian qualification"):
        describe(14)


def test_third_batch_verifies_actual_saved_arrays_without_recreating_them(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="Preserve the existing"):
        prepare(tmp_path / "historical", 2)
    root = tmp_path / "third"
    prepare(root, 3)
    saved = {path: file_hash(path) for path in root.rglob("*") if path.is_file()}
    with np.load(root / "gaussian_d128_m256-n1024-r1" / "tape.npz", allow_pickle=False) as tape:
        assert tape["noise"].shape == (4, 1536, 128)

    def cannot_generate(*args, **kwargs):
        pytest.fail("Verification must not regenerate actual arrays")

    monkeypatch.setattr(np.random, "default_rng", cannot_generate)
    result = verify(root, 3)
    assert (result["batch"], result["planned_tasks"], result["sealed_inputs"],
            result["new_sampling_calls"]) == (3, 32, 1, 0)
    assert {path: file_hash(path) for path in saved} == saved
    with pytest.raises(ValueError, match="source frame differs"):
        verify(root, 4)
