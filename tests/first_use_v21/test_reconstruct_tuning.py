"""Only the original development grid and synthetic check paths."""

import csv
import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.first_use_v21 import reconstruct_tuning as review

DATA = ROOT / "docs/prospective-first-use-v2.1/boundary-review"


def test_first_discard_boundary_and_denominator():
    path = np.zeros((4, 1536, 2))
    path[:, 512:] = 1
    events = np.zeros((4, 1536), dtype=bool)
    events[:, 512] = True
    r = review.measure(path, events)
    assert r["esjd"] == r["acceptance"] == 1 / 1024
    assert r["max_rejection_streak"] == 1023 and r["min_accepts"] == 1
    assert r["event_sha256"] == hashlib.sha256(events.tobytes()).hexdigest()
    assert r["mobile"] and not r["nonconstant"]
    assert r["first_half"] == 1 / 512 and r["second_half"] == 0
    path[0, 513, 0] = 0
    with pytest.raises(ValueError, match="rejection"):
        review.measure(path, events)


def test_original_denominators_and_scores():
    report = json.loads((DATA / "reference-only.json").read_text())
    data = DATA / "reconstructed-90.csv"
    assert hashlib.sha256(data.read_bytes()).hexdigest() == report["csv_sha256"]
    with data.open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len({r["id"] for r in rows}) == report["tasks"] == 90
    assert {r["id"] for r in rows} == {t["id"] for t in review.plan.tuning()}
    assert len({r["input_npz_sha256"] for r in rows}) == 9
    assert report["transitions"] == 552960
    assert sum(int(r["all_rejections"]) for r in rows) == report["rejections"] == 292111
    assert not any(
        report[k]
        for k in (
            "windows_execution_count",
            "additional_candidates",
            "qualification_calls",
            "formal_calls",
        )
    )
    assert all(r["mobile"] == r["nonconstant"] == "True" for r in rows)
    for family, kernel, expected in [
        ("g", "rwm", 2.4),
        ("g", "mala", 1.4),
        ("logistic", "rwm", 4.0),
        ("logistic", "mala", 1.4),
    ]:
        scores = {}
        for c in review.plan.CANDIDATES[kernel]:
            scores[c] = np.mean(
                [
                    float(r["esjd"])
                    for r in rows
                    if r["model"].startswith(family)
                    and r["kernel"] == kernel
                    and float(r["coefficient"]) == c
                ]
            )
        assert max(scores, key=scores.get) == expected


def test_three_inputs_and_ranking_sensitivity():
    with (DATA / "reconstructed-90.csv").open(encoding="utf8") as f:
        rows = [r for r in csv.DictReader(f) if r["model"] == "logistic" and r["kernel"] == "rwm"]
    for r in rows:
        r["replicate"] = int(r["replicate"])
        for k in ("coefficient", "esjd", "acceptance", "first_half", "second_half"):
            r[k] = float(r[k])
        for k in ("mobile", "nonconstant"):
            r[k] = r[k] == "True"
    r = review.paired(rows[::-1])
    assert [x["winner_omitting_input"] for x in r["effects"]] == [3.2, 4.0, 4.0]
    assert [x["ranking"][0] for x in r["effects"]] == [4.0, 3.2, 4.0]
    assert round(r["relative"] * 100, 2) == 1.71
    assert [round(v["esjd"], 6) for v in r["averages"].values()] == [
        0.004836,
        0.008842,
        0.012150,
        0.012910,
        0.013130,
    ]
    assert [round(v["acceptance"] * 100, 2) for v in r["averages"].values()] == [
        63.13,
        45.35,
        27.80,
        16.71,
        10.95,
    ]
    with pytest.raises(ValueError, match="3 x 5"):
        review.paired(rows[:-1])
    rows[0]["input_npz_sha256"] = "different"
    with pytest.raises(ValueError, match="Unpaired"):
        review.paired(rows)


def test_refuse_new_grid_before_input_creation():
    with (
        patch.object(
            review.plan, "CANDIDATES", dict(review.plan.CANDIDATES, rwm=(1.0, 1.6, 2.4, 3.2, 9.0))
        ),
        patch.object(review.models, "make_inputs") as make,
    ):
        with pytest.raises(ValueError, match="b938609"):
            review.reconstruct()
        make.assert_not_called()
