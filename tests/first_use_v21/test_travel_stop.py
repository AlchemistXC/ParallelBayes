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
            "worker_seconds": 4.0795407,
            "elapsed_seconds": 4.0809102999046445,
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
    assert info["worker_seconds"] == 4.0795407
    assert info["elapsed_seconds"] == 4.0809102999046445
    assert round(info["elapsed_seconds"], 3) == 4.081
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


@pytest.fixture
def intake(tmp_path, monkeypatch):
    source = tmp_path / stop.RESULTS
    logs = tmp_path / stop.LOGS
    review = tmp_path / "review"
    source.mkdir()
    (logs / "session").mkdir(parents=True)
    review.mkdir()
    (source / ".writer").write_bytes(b"0")
    (source / "a").write_bytes(b"one")
    (source / "b").touch()
    (logs / "session/stdout.log").touch()
    (logs / "session/stderr.log").write_bytes(b"two")
    (review / "STOP-zh.md").write_bytes(b"report")
    s.commit(review / "processes.json", ["absent"])
    s.commit(review / "stop-evidence.json", {"state": "failed"})
    rows = [
        {
            "path": p.relative_to(tmp_path).as_posix(),
            "bytes": p.stat().st_size,
            "sha256": s.sha(p),
        }
        for folder in (source, logs)
        for p in folder.rglob("*")
        if p.is_file()
    ]
    monkeypatch.setattr(stop, "COUNTS", {stop.RESULTS: 3, stop.LOGS: 2})
    monkeypatch.setattr(stop, "STOP", s.sha(review / "STOP-zh.md"))
    return source, logs, review, rows


def seal(review, rows):
    s.commit(review / "stop-file-manifest.json", rows)
    s.commit(review / stop.REVIEW, {k: s.sha(review / k) for k in stop.PROOFS})


@pytest.mark.parametrize(
    "schema", ["list", "absolute", "mapping", "grouped", "nested", "array"]
)
def test_two_roots_and_repeated_empty_logs(intake, schema):
    source, _logs, review, rows = intake
    if schema == "absolute":
        rows = {
            "files": [
                {
                    "FullPath": "D:\\PB21\\" + r["path"].replace("/", "\\"),
                    "Length": r["bytes"],
                    "SHA256": r["sha256"].upper(),
                }
                for r in rows
            ]
        }
    elif schema == "mapping":
        rows = {r["path"]: r["sha256"] for r in rows}
    elif schema == "grouped":
        rows = {
            tree: {
                r["path"].split("/", 1)[1]: r["sha256"]
                for r in rows
                if r["path"].startswith(tree + "/")
            }
            for tree in stop.COUNTS
        }
    elif schema == "nested":
        rows = {
            "records": [
                {
                    "root": r["path"].split("/")[0],
                    "relative_path": r["path"].split("/", 1)[1],
                    "bytes": r["bytes"],
                    "sha256": r["sha256"],
                }
                for r in rows
            ]
        }
    elif schema == "array":
        rows = [[r["path"], r["bytes"], r["sha256"]] for r in rows]
    seal(review, rows)
    assets, _ = stop.inventory(source, review)
    assert assets[stop.RESULTS]["b"] == assets[stop.LOGS]["session/stdout.log"]
    assert stop.original_bytes(source.parent, assets) == 7
    (review / "processes.json").write_bytes(b"[]")
    with pytest.raises(ValueError):
        stop.inventory(source, review)


@pytest.mark.parametrize(
    "case",
    [
        "swapped",
        "extra",
        "missing",
        "writer",
        "writer-omitted",
        "path",
        "size",
        "duplicate",
        "moved",
        "logs",
        "rename",
        "pause",
    ],
)
def test_refuse_changed_evidence(intake, case):
    source, logs, review, rows = intake
    if case == "swapped":
        (source / "a").write_bytes(b"two")
        (logs / "session/stderr.log").write_bytes(b"one")
    elif case == "extra":
        (logs / "new.log").touch()
    elif case == "missing":
        (logs / "session/stderr.log").unlink()
    elif case == "writer":
        (source / ".writer").write_bytes(b"1")
    elif case == "writer-omitted":
        rows = [r for r in rows if ".writer" not in r["path"]]
    elif case == "size":
        rows[0]["bytes"] += 1
    elif case == "path":
        rows[0]["path"] = "../" + rows[0]["path"]
    elif case == "duplicate":
        rows.append(rows[0])
    elif case == "moved":
        (logs / "session/stdout.log").rename(source / "extra")
    elif case == "rename":
        (logs / "session/stdout.log").rename(logs / "session/other")
    elif case == "pause":
        (logs / "PAUSE").touch()
    else:
        (logs / "session/stderr.log").write_bytes(b"new")
    seal(review, rows)
    with pytest.raises(InterruptedError if case == "pause" else ValueError):
        stop.inventory(source, review)


def test_preservation_through_zip_and_replay(intake, tmp_path):
    from zipfile import ZipFile

    import grid_return
    import travel_store
    import travel_utf8 as recovery

    source, _logs, review, rows = intake
    seal(review, rows)
    assets, proofs = stop.inventory(source, review)
    root = tmp_path / "recovery"
    recovery.publish_copy(root, source, review, assets, proofs, {"simulation": True})
    assert not (root / ".writer").exists()
    (root / ".writer").write_bytes(b"independent")
    recovery.verify_snapshot(root, assets)
    s.commit(root / "SHA256.json", grid_return.assets(root))
    index = travel_store.pack(root)
    assert travel_store.pack(root, write=False) == index
    replay = tmp_path / "replay"
    for part in index["parts"]:
        with ZipFile(tmp_path / "recovery-private" / part) as z:
            z.extractall(replay)
    assert not (replay / ".writer").exists()
    assert (replay / stop.ARCHIVE / stop.RESULTS / ".writer").read_bytes() == b"0"
    recovery.verify_snapshot(replay, s.read(replay / "stop-files.json"))
    for path in (
        replay / stop.ARCHIVE / stop.LOGS / "session/stderr.log",
        replay / stop.ARCHIVE / stop.RESULTS / ".writer",
    ):
        original = path.read_bytes()
        path.write_bytes(b"changed")
        with pytest.raises(ValueError, match="Changed original"):
            recovery.verify_snapshot(replay, assets)
        path.write_bytes(original)
    assert stop.inventory(source, review) == (assets, proofs)


def test_real_manifest_denominators():
    assert stop.COUNTS == {"phase2-travel": 42964, "phase2-travel-logs": 14}
    assert sum(stop.COUNTS.values()) == 42978


@pytest.mark.parametrize(
    "field,value",
    [
        ("elapsed_seconds", None),
        ("elapsed_seconds", 4.0),
        ("worker_seconds", False),
        ("worker_seconds", 4.081),
        ("worker_seconds", -1),
        ("elapsed_seconds", "4.081"),
    ],
)
def test_reject_missing_swapped_or_invalid_clocks(tmp_path, field, value):
    task, a = stopped(tmp_path)
    path = a / "receipt.json"
    row = s.read(path)
    if value is None:
        row.pop(field)
    else:
        row[field] = value
    path.unlink()
    s.commit(path, row)
    with pytest.raises(ValueError, match="worker_seconds"):
        stop.failed(tmp_path, task, "original")
