"""Check the second corner's task identity and refusal to rewrite history."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prospective_plan"))
from gaussian_batches import dispatch_batch
from gaussian_corner_two import calibration_binding
from gaussian_first_use import check_qualification_task
from prepare_gaussian_corner_two import MODEL, input_identity, input_plan
from qualification_inventory import tasks


def test_worker_checks_canonical_replicate_kernel_and_arm():
    _, groups = input_plan()
    chosen = next(row for row in tasks() if row["task_id"] in groups[1] and row["arm"] == "first_use")
    manifest = input_identity(1, groups[1])
    args = SimpleNamespace(qualification_task=chosen["task_id"], preprobe_window=False,
                           device=chosen["device"], kernel=chosen["kernel"], arm=chosen["arm"])
    assert manifest["model"] == MODEL
    check_qualification_task(args, manifest)
    args.arm = "sequential"
    with pytest.raises(ValueError, match="prespecified conditions"):
        check_qualification_task(args, manifest)
    args.arm = "first_use"
    with pytest.raises(ValueError, match="sealed input assignment"):
        check_qualification_task(args, input_identity(2, groups[2]))


def test_unknown_or_reordered_ledger_refused_before_accessing_inputs(tmp_path):
    root = tmp_path / "bad-resume"
    root.mkdir()
    _, groups = input_plan()
    selected = set(groups[1])
    rows = [row for row in tasks() if row["task_id"] in selected]
    task_started_without_selection = next(row for row in rows if row["arm"] == "sequential")
    ledger = root / "qualification_ledger.jsonl"
    ledger.write_text(json.dumps(dict(task_id=task_started_without_selection["task_id"])) + "\n",
                      encoding="utf-8")

    def cannot_enter(replicate):
        pytest.fail(f"Refused ledger must not access input {replicate}")

    before = ledger.read_bytes()
    with pytest.raises(ValueError, match="Prior task order"):
        dispatch_batch(root, tmp_path, None, "corner_two", rows, cannot_enter)
    assert ledger.read_bytes() == before
    assert list(root.iterdir()) == [ledger]


def test_wrong_cost_calibration_refused_before_hardware_or_files(tmp_path):
    (tmp_path / "intent.json").write_text(json.dumps(dict(
        model="gaussian_d8_m256", qualification_calls=0, formal_held_out_calls=0)), encoding="utf-8")
    with pytest.raises(ValueError, match="wrong cost or scope"):
        calibration_binding(tmp_path, None)
