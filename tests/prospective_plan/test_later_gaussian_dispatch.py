"""Verification of later Gaussian task routing using an explicit non-sampling adapter."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prospective_plan"))
from audit_qualification import file_hash
from gaussian_batches import dispatch_batch
from gaussian_first_use import check_qualification_task
from gaussian_qualification_plan import describe
from prepare_gaussian_qualification import input_identity, input_label
from qualification_batches import batches
from qualification_inventory import tasks
from run_gaussian_qualification import bind_short_forecasts, policy_path, previous_binding


def test_later_worker_checks_batch_even_with_valid_task_id():
    frame = describe(3)["batches"][0]
    group = frame["inputs"][0]
    first = next(row for row in tasks() if row["task_id"] in group["task_ids"] and row["arm"]=="first_use")
    opts = SimpleNamespace(qualification_task=first["task_id"], preprobe_window=False,
                           device=first["device"],kernel=first["kernel"],arm=first["arm"])
    check_qualification_task(opts,input_identity(3,group))
    with pytest.raises(ValueError,match="prespecified Gaussian block"):
        check_qualification_task(opts,input_identity(4,group))


def test_intermediate_tasks_need_cost_and_budget_binding():
    frame = describe(8)["batches"][0]
    group = frame["inputs"][0]
    first = next(row for row in tasks() if row["task_id"] in group["task_ids"] and row["arm"]=="first_use")
    opts = SimpleNamespace(qualification_task=first["task_id"], preprobe_window=False,
                           device=first["device"],kernel=first["kernel"],arm=first["arm"])
    check_qualification_task(opts,input_identity(8,group))
    model = group["model"]
    assert policy_path(f"{model}:256=D:/case") == ((model,256),Path("D:/case"))
    assert bind_short_forecasts([],frame["inputs"]) == {}
    with pytest.raises(ValueError,match="frozen 256-step forecast"):
        bind_short_forecasts([],describe(11)["batches"][0]["inputs"])


def test_mixed_block_uses_target_specific_input_and_policy_and_orders_first_use(tmp_path, monkeypatch):
    frame = describe(7)["batches"][0]
    root = tmp_path / "results"
    root.mkdir()
    sources = {}
    for group in frame["inputs"]:
        source = root / input_label(group)
        source.mkdir()
        (source/"manifest.json").write_text(json.dumps({"files":{}}),encoding="utf-8")
        sources[group["model"]] = source
    chosen = {task_id for group in frame["inputs"] for task_id in group["task_ids"]}
    rows = [row for row in tasks() if row["task_id"] in chosen]
    records = []

    def capture(source, output, device, kernel, arm, rscript, *, fitted, calibration, qualification_task):
        task = next(row for row in rows if row["task_id"]==qualification_task)
        assert source == sources[task["model"]]
        if arm=="first_use":
            assert fitted == root/task["model"]/f"{device}-{kernel}"/"fit.json"
            assert calibration == root/task["model"]/f"{device}-{kernel}"/"calibration.json"
        records.append(task)
        output.mkdir()
        status = dict(status="completed",reason="",elapsed_seconds=0.,files={})
        (output/"terminal.json").write_text(json.dumps(status),encoding="utf-8")
        return status

    monkeypatch.setattr("gaussian_batches.execute",capture)
    dispatch_batch(root,None,None,"gaussian_qualification",rows,lambda row:sources[row["model"]],
                   policy_for=lambda row:root/row["model"])
    assert len(records)==64
    for offset in range(0,64,8):
        steps = records[offset:offset+8]
        assert len({(x["model"],x["device"],x["kernel"]) for x in steps})==1
        assert steps[0]["arm"]=="first_use"


def test_missing_preceding_attempts_cannot_be_masked_by_receipt(tmp_path):
    ledger = tmp_path/"qualification_ledger.jsonl"
    ledger.write_bytes(b"")
    preceding = batches()[1]
    (tmp_path/"batch.json").write_text(json.dumps(dict(status="completed",count=64,ledger_sha256=file_hash(ledger))),
                                      encoding="utf-8")
    replay = tmp_path/"replay.json"
    replay.write_text("{}",encoding="utf-8")
    with pytest.raises(ValueError,match="preceding prespecified qualification batch has not closed"):
        previous_binding(tmp_path,replay,preceding)
