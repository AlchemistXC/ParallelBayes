"""Read-only evidence gates. No official input arrays or sampling."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/first_use_v21"))

import phase1 as s
import travel
import travel_stop as stop
import travel_tech


def stopped(tmp_path):
    row = travel.queue()[stop.N - 1]
    assert row["id"] == stop.TASK
    data = tmp_path / "array"
    data.write_bytes(b"fake")
    task = travel_tech.bind(row, data)
    a = tmp_path / "runs" / stop.TASK / "attempt-001"
    (a / "work").mkdir(parents=True)
    error = "UnicodeDecodeError: 'gbk' codec can't decode byte 0x94 in position 618: illegal multibyte sequence"
    (a / "work/failed.log").write_text(
        "load_template cutedsl_mm_grouped\n" + error, encoding="utf8"
    )
    s.commit(
        a / "work/result.json",
        {
            "status": "failed",
            "rehearsal": False,
            "task": task,
            "phases": {"cold": {}},
            "error": error,
        },
    )
    s.commit(a / "task.json", task)
    s.commit(a / "binding.json", "original")
    s.commit(
        a / "receipt.json",
        {
            "task": task,
            "status": "failed",
            "exit_code": 1,
            "script": "travel_tech.py",
            "worker_seconds": 4.081,
            "binding": "original",
            "prior": [],
            "files": s.hashes(a),
        },
    )
    return task, a


def test_actual_boundary():
    tasks = travel.queue()
    assert tasks[stop.N - 1]["id"] == stop.TASK
    assert tasks[stop.N - 2]["backend"] == "eager"
    assert sum(len(travel.labels(t)) for t in tasks[: stop.N - 1]) == 2215
    assert sum(len(travel.labels(t)) for t in tasks[stop.N - 1 :]) == 71
    assert len(tasks[stop.N - 1 :]) == 25
    assert travel.BOUNDARIES[84:86] == (2212, 2216)


def test_original_attempt_bound_to_input_and_old_identity(tmp_path):
    task, a = stopped(tmp_path)
    info = stop.failed(tmp_path, task, "original")
    assert info["worker_seconds"] == 4.081
    assert info["receipt_sha256"] == s.sha(a / "receipt.json")
    for t, b in ((dict(task, input_sha256="other"), "original"), (task, "other")):
        with pytest.raises(ValueError):
            stop.failed(tmp_path, t, b)
    (a / "work/failed.log").write_text("edited")
    with pytest.raises(ValueError):
        stop.failed(tmp_path, task, "original")


@pytest.mark.parametrize(
    "case", ["other", "trajectory", "cost", "backend", "offset", "completed"]
)
def test_different_failure_with_rebuilt_manifest(tmp_path, case):
    task, a = stopped(tmp_path)
    receipt = s.read(a / "receipt.json")
    if case == "other":
        (a / "work/failed.log").write_text("CUDA OOM")
    elif case == "trajectory":
        (a / "work/path.npz").touch()
    elif case == "cost":
        receipt["worker_seconds"] = 0
    elif case == "backend":
        receipt["script"] = "travel_worker.py"
    elif case == "offset":
        p = a / "work/failed.log"
        p.write_text(p.read_text().replace("618", "604"))
    elif case == "completed":
        receipt["status"] = "completed"
    receipt["files"] = s.hashes(a)
    (a / "receipt.json").unlink()
    s.commit(a / "receipt.json", receipt)
    with pytest.raises(ValueError):
        stop.failed(tmp_path, task, "original")


@pytest.mark.parametrize("writer", [True, False])
def test_review_multiset_and_repeated_empty_logs(tmp_path, monkeypatch, writer):
    source = tmp_path / "tree"
    review = tmp_path / "review"
    source.mkdir()
    review.mkdir()
    (source / ".writer").write_bytes(b"0")
    for key in ("a", "b"):
        (source / key).touch()
    (review / "STOP-zh.md").write_bytes(b"report")
    s.commit(review / "processes.json", ["absent"])
    s.commit(review / "stop-evidence.json", {"state": "failed"})
    files = {
        p.name: s.sha(p) for p in source.iterdir() if writer or p.name != ".writer"
    }
    s.commit(review / "stop-file-manifest.json", files)
    s.commit(review / stop.REVIEW, {k: s.sha(review / k) for k in stop.PROOFS})
    monkeypatch.setattr(stop, "COUNT", len(files))
    monkeypatch.setattr(stop, "STOP", s.sha(review / "STOP-zh.md"))
    saved = stop.inventory(source, review)[0]
    assert len(saved) == 3 and saved["a"] == saved["b"]
    (source / "b").write_bytes(b"x")
    with pytest.raises(ValueError):
        stop.inventory(source, review)
    (source / "b").write_bytes(b"")
    (review / "processes.json").write_bytes(b"[]")
    with pytest.raises(ValueError):
        stop.inventory(source, review)
