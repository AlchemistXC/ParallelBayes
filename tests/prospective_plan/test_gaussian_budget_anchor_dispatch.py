"""Auxiliary acquisition control tested with a sampler-free attempt adapter."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"scripts/prospective_plan"))
from audit_qualification import file_hash
from gaussian_corner_two import calibration_files
from gaussian_first_use import check_qualification_task
from prepare_gaussian_budget_anchor import assignments, prepare
from run_gaussian_budget_anchor import read_completed, run


@pytest.mark.parametrize("retain_failure",[False,True])
def test_auxiliary_dispatch_preserves_terminal_failures_and_stays_out_of_grid(tmp_path, monkeypatch, retain_failure):
    model = "gaussian_d8_m256"
    rows = assignments(model)
    original = tmp_path/"forecast.json"
    original.write_text(json.dumps(dict(revision="1024_anchor",target_retained=16384,new_sampling_calls=0,
        estimates=rows,observations=[dict(row,retained=1024,tape_sha256="fixture") for row in rows])),
        encoding="utf-8")
    prepared = tmp_path/"prepared"
    prepare(original,model,prepared)
    manifest = json.loads((prepared/"input/manifest.json").read_bytes())
    for row in rows:
        check_qualification_task(SimpleNamespace(qualification_task=row["task_id"],preprobe_window=False,
            device=row["device"],kernel=row["kernel"],arm=row["arm"]),manifest)
    calibration = tmp_path/"calibration"
    for name in calibration_files():
        policy = calibration/"campaign"/name
        policy.parent.mkdir(parents=True,exist_ok=True)
        policy.write_text("{}",encoding="utf-8")
    result = tmp_path/"result"
    command = SimpleNamespace(model=model,inputs=prepared,original_forecast=original,calibration_run=calibration,
        output=result,rscript=None,owned_command=None,check=False,resume=False)
    observed = []

    def fixture_worker(source, output, device, kernel, arm, rscript, *, fitted, calibration, qualification_task):
        assert source == result/"sealed/input"
        observed.append(qualification_task)
        output.mkdir()
        asset = output/"fixture.txt"
        asset.write_text("no sampling",encoding="utf-8")
        failed = retain_failure and len(observed)==1
        result_row = dict(status="failed" if failed else "completed",device=device,kernel=kernel,arm=arm,
            binding={"input_manifest":file_hash(source/"manifest.json")},files={asset.name:file_hash(asset)})
        (output/"terminal.json").write_text(json.dumps(result_row),encoding="utf-8")
        return result_row

    monkeypatch.setattr("run_gaussian_budget_anchor.verify_owned_entry",lambda owner:None)
    monkeypatch.setattr("run_gaussian_budget_anchor.calibration_binding",lambda *args:{"fixture":True})
    monkeypatch.setattr("run_gaussian_budget_anchor.execute",fixture_worker)
    receipt = run(command)
    assert len(receipt["attempts"])==len(observed)==8
    assert receipt["qualification_grid_calls"]==receipt["formal_held_out_calls"]==0
    assert not (result/"qualification_ledger.jsonl").exists()
    if retain_failure:
        assert receipt["attempts"][0]["status"]=="failed"
        with pytest.raises(ValueError,match="did not close"):
            read_completed(result)
    else:
        checked, _ = read_completed(result)
        assert [row["task_id"] for row in checked]==observed
