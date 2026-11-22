"""Exercise forecast identity and explicit cost boundaries without running a sampler."""

import json
from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prospective_plan"))
from first_use_policy import DISCARD
from prepare_gaussian_budget_anchor import assignments, prepare, verify
from qualification_budget_forecast import evaluate, forecasts, positive_affine
from qualification_inventory import tasks


def measured(n):
    transitions = n+DISCARD
    return dict(model="gaussian_d8_m256",device="cpu",kernel="rwm",arm="first_use",
                retained=n,task_id=str(n),tape_sha256=f"fixture-{n}",setup_seconds=1.,probe_seconds=.25,
                sampling_seconds=.001*transitions,diagnostic_delivery_seconds=.5+.001*n,
                other_seconds=2.,executed_rounds=transitions,
                path_bytes=100*transitions,retained_diagnostic_bytes=8*n,solver_record_bytes=200+transitions,
                other_bytes=100,shared_tape_bytes=20*transitions,shared_other_bytes=50,
                wall_seconds=1.25+.001*transitions+.5+.001*n+2.,
                logical_attempt_bytes=100*transitions+8*n+200+transitions+100)


def test_original_fixed_cost_sensitivity_and_measured_update():
    first = measured(1024)
    original = forecasts([first])
    proposal = original["estimates"][0]
    assert proposal["clock_components"]["sampling_and_fallback"] == pytest.approx(16.896)
    assert proposal["clock_components"]["diagnostic_delivery"]["point"] == pytest.approx(1.524)
    assert proposal["clock_components"]["diagnostic_delivery"]["upper"] == pytest.approx(16*1.524)
    assert not original["statistical_intervals"] and not original["volume_capacity_verified"]
    revised = forecasts([measured(4096),first],original)
    assert revised["estimates"][0]["clock_components"]["diagnostic_delivery"]["point"] == pytest.approx(16.884)
    assert revised["estimates"][0]["wall_seconds"]["lower"] is None
    comparison = evaluate([measured(16384)],original,revised)[0]
    assert comparison["time"]["actual_over_prediction"][1] == pytest.approx(1.)
    assert comparison["time"]["factor"] == 1.25
    assert comparison["bytes"]["factor"] == 1.10
    assert comparison["bytes"]["actual_over_prediction"][1] == pytest.approx(1.)


def test_changed_anchor_and_later_outcomes_cannot_enter_original():
    first = measured(1024)
    before = forecasts([first])
    with pytest.raises(ValueError,match="prespecified measured anchor"):
        forecasts([first,measured(4096)])
    with pytest.raises(ValueError,match="must preserve the original"):
        forecasts([dict(first,probe_seconds=1.5),measured(4096)],before)
    with pytest.raises(ValueError,match="cannot count twice"):
        forecasts([first,first])


def test_intermediate_target_and_nonnegative_fit():
    intermediate = forecasts([measured(256)],target=4096)
    assert (intermediate["revision"],intermediate["target_retained"]) == ("256_anchor",4096)
    assert positive_affine([(1024,2.),(4096,1.)],16384) == pytest.approx(1.5)


def test_auxiliary_anchor_has_distinct_addresses_and_stays_out_of_qualification_grid(tmp_path):
    model = "gaussian_d8_m256"
    original = tmp_path/"forecast.json"
    observations = [dict(measured(1024),device=row["device"],kernel=row["kernel"],arm=row["arm"])
                    for row in assignments(model)]
    original.write_text(json.dumps(forecasts(observations)),encoding="utf-8")
    target = tmp_path/"new-anchor"
    prepare(original,model,target)
    status = verify(original,model,target)
    assert (status["retained"],status["auxiliary_workflows"],status["qualification_grid_calls"]) == (4096,8,0)
    auxiliary = {row["task_id"] for row in assignments(model)}
    assert len(auxiliary)==8 and auxiliary.isdisjoint(row["task_id"] for row in tasks())
    with pytest.raises(ValueError,match="same planned cost"):
        verify(original,"gaussian_d128_m65536",target)
