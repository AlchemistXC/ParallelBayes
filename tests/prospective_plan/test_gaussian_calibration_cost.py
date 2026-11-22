"""Bind development calibration to its actual cost cell and independent tape."""

import json
from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prospective_plan"))
from audit_real_calibration import verify_development_input
from gaussian_batches import MODEL, prepare
from gaussian_evidence import source_array


EXPENSIVE = "gaussian_d8_m65536"


def test_cost_specific_development_inputs_cannot_be_substituted(tmp_path):
    low = tmp_path / "low"
    high = tmp_path / "high"
    prepare(low, "fit", 1)
    prepare(high, "fit", 1, EXPENSIVE)
    assert verify_development_input(low, MODEL, "fit", 1) != verify_development_input(
        high, EXPENSIVE, "fit", 1)
    manifest = json.loads((high / "manifest.json").read_bytes())
    assert source_array(high, manifest, "target.npz")["design"].shape == (65536, 8)
    with pytest.raises(ValueError, match="cost identity differs"):
        verify_development_input(low, EXPENSIVE, "fit", 1)
    with pytest.raises(ValueError, match="Different input identity"):
        prepare(low, "fit", 1, EXPENSIVE)
    with pytest.raises(ValueError, match="independent development inputs"):
        prepare(tmp_path / "mislabelled", "first_block", 1, EXPENSIVE)
