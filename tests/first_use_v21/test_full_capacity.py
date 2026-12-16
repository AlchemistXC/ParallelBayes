"""Offline checks for full-matrix storage and cross-host agreement."""

import sys
from copy import deepcopy
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/first_use_v21"))
import full_capacity as cap


def test_full_inventory_and_accounting():
    rows = [t for t in cap.inventory.tasks() if t["phase"] not in ("early", "tune")]
    result = cap.project(rows)
    assert result["calls"] == 10456
    assert result["counts"] == {
        "formal": 8128,
        "qualification": 354,
        "technical": 72,
        "development": 1902,
    }
    assert result["parts"]["nuts_allowance"] == 66 * 256 * cap.MIB
    assert result["parts"]["profiling_allowance"] == 72 * cap.GIB
    assert result["parts"]["inputs"] < result["input_copies_without_sharing"]
    assert result["allowance_bytes"] < result["no_input_sharing_bytes"]
    usage = cap.storage(result, cap.phase1.read(cap.LEGACY))
    assert cap.minimum_free_gib(usage["no_input_sharing_bytes"]) == {
        "mac_batched_peak": 627,
        "mac_colocated_peak": 1091,
        "windows_peak": 1028,
        "one_archive": 549,
        "mac_with_extra_archive": 1640,
    }
    assert cap.minimum_free_gib({"x": 4 * cap.GIB, "y": 4 * cap.GIB + 1}) == {"x": 5, "y": 6}


def test_path_and_r_delivery():
    raw, r = cap.payload(64, 1024, 3)
    assert raw + 506 == 3152378 and r == 2 * 2195456
    a, b = cap.payload(130, 4096, 2)
    assert (a, b) == (4 * 4608 * (130 * 8 + 1), 2 * 4 * 4096 * 132 * 8)


def test_probe_only_and_unshared():
    r = next(t for t in cap.inventory.tasks() if t["arm"] == "probe_only")
    p = cap.project([r, {**r, "device": "cuda"}])
    assert p["input_copies_without_sharing"] == 2 * p["parts"]["inputs"]
    assert p["parts"]["probe_outputs"] > 0
    assert not {"r_files", "paths"}.intersection(p["parts"])


def test_cross_host_discrepancies():
    sample = {
        "commit": cap.pin.COMMIT,
        "manifest_sha256": cap.pin.PIN["SHA256.json"],
        "passed": True,
        "verified": 123,
        "paired_checks": 16,
        "new_sampler_calls": 0,
        "failed_attempts": [{"id": "failed"}],
        "tasks": [],
    }
    for i in range(123):
        sample["tasks"].append(
            {
                "task_id": str(i),
                "input_sha256": "a",
                "tape_sha256": "b",
                "path_sha256": "c",
                "passed": True,
                "fresh_r": {"posterior": "1.7.0"},
                "rehearsal": False,
                "undefined": {"ess_tail": []},
                "audit": {
                    "checked_transitions": 6144,
                    "acceptance_mismatches": 0,
                    "rejection_self_transition_mismatches": 0,
                    "rejected": 23,
                    "passed": True,
                    "max_normalized_error": 1e-5,
                },
            }
        )
    other = deepcopy(sample)
    assert cap.compare(sample, other)["transitions"] == 755712
    other["tasks"][0]["tape_sha256"] = "swapped"
    with pytest.raises(ValueError, match="tape_sha256"):
        cap.compare(sample, other)
    other = deepcopy(sample)
    other["tasks"][0]["audit"]["max_normalized_error"] = 1.01
    with pytest.raises(ValueError, match="Invalid numerical"):
        cap.compare(sample, other)
