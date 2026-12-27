"""Exercise both accounting identities, copy isolation and the bounded recovery tail."""

import csv
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/first_use_v21"))
import phase1 as s
import travel
import travel_stop as stop
import travel_store as store
import travel_utf8 as recovery


def test_split_and_storage():
    tasks = travel.queue()
    r = recovery.describe(tasks)
    assert r["maximum_remaining_labels"] == 71
    assert r["formal"] == 0 and r["formal_locked"] == 8128
    with pytest.raises(ValueError):
        recovery.describe(tasks[:-1])
    balance = {"projected_windows_peak_bytes": 668 * s.GIB, "margin_h": 1}
    recovery.capacity(1127 * s.GIB, balance, 100 * s.GIB, copy=True)
    with pytest.raises(RuntimeError):
        recovery.capacity(1127 * s.GIB, balance, 140 * s.GIB, copy=True)
    recovery.capacity(1127 * s.GIB, balance, 140 * s.GIB, copy=False)
    with pytest.raises(RuntimeError):
        recovery.capacity(
            1127 * s.GIB, dict(balance, margin_h=-1, required_h=420), 1, copy=True
        )


def test_copy_is_independent(tmp_path):
    root = tmp_path / "new"
    source, review, logs = recovery.originals(root)
    logs.mkdir()
    (logs / "stderr.log").write_bytes(b"original log")
    source.mkdir()
    (source / ".writer").write_bytes(b"0")
    review.mkdir()
    (source / "a").write_bytes(b"original")
    (review / "b").write_bytes(b"proof")
    args = (
        root,
        source,
        review,
        {
            stop.RESULTS: {
                "a": s.sha(source / "a"),
                ".writer": s.sha(source / ".writer"),
            },
            stop.LOGS: {"stderr.log": s.sha(logs / "stderr.log")},
        },
        {"b": s.sha(review / "b")},
        {"sample": False},
    )
    recovery.publish_copy(*args)
    assert not (root / "a").samefile(source / "a")
    assert (root / "stop-review/b").read_bytes() == b"proof"
    with pytest.raises(FileExistsError):
        recovery.publish_copy(*args)
    (root / "a").write_bytes(b"changed")
    assert (source / "a").read_bytes() == b"original"
    (source / "a").write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        recovery.publish_copy(tmp_path / "other", *args[1:])
    assert not (tmp_path / "other").exists()


def test_dispatch_scope_and_no_replay_runner(tmp_path):
    failure = {"input_sha256": "locked"}
    link = {"failure": failure}
    tasks = travel.queue()
    for n, t in enumerate(tasks, 1):
        task = dict(t, input_sha256="locked")
        original, previous, runner = recovery.dispatch(n, task, link, "old", True)
        assert (original == "old") == (n < stop.N)
        assert (previous is not None) == (n == stop.N)
        assert (runner is None) == (n < stop.N)
        assert (runner is store.launch_utf8) == (t.get("backend") == "inductor")
        assert recovery.dispatch(n, task, link, "old", False)[2] is None
    with pytest.raises(ValueError):
        recovery.dispatch(
            stop.N, dict(tasks[stop.N - 1], input_sha256="changed"), link, "old", True
        )
    with pytest.raises(ValueError):
        recovery.dispatch(stop.N + 1, tasks[stop.N - 1], link, "old", True)
    with pytest.raises(ValueError):
        recovery.dispatch(2239, tasks[-1], link, "old", True)
    s.commit(tmp_path / "launch.json", {})
    with pytest.raises(ValueError):
        recovery.check_launch(tmp_path, tasks[stop.N - 1], failure)


def test_full_label_ledger_including_previous_failure(tmp_path, monkeypatch):
    # The full schedule and ledger are real. Replace numerical work and files by
    # fixtures so no scientific or Windows process is available to this test.
    tasks = travel.queue()
    prices = {key: t for t in tasks for key in travel.labels(t)}
    paid = 100.0
    failure = {
        "id": stop.TASK,
        "worker_seconds": 4.0795407,
        "elapsed_seconds": 4.0809102999046445,
        "input_sha256": "locked",
        "receipt_sha256": "receipt",
    }
    link = {"commit": "new", "failure": failure, "prior_bytes": 12}
    identity = {"commit": "old"}
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    files = [inputs / str(i) for i in range(198)]
    for f in files:
        f.touch()
    inps = {t["id"]: files[i % 198] for i, t in enumerate(tasks)}
    batches = []
    calls = []
    attempts = {}

    def balances(prices, prior, done):
        return {
            "known_seconds": prior + sum(v["worker_seconds"] for v in done.values()),
            "required_h": 1.0,
            "remaining_base_h": 1.0,
            "remaining_stress_h": 1.0,
        }

    def fake_one(
        root, t, inp, rscript, binding, script, *, runner, observe, guard, failure
    ):
        if runner:
            calls.append((t["id"], runner, failure))
        a = root / "runs" / t["id"] / ("attempt-002" if failure else "attempt-001")
        attempts[a / "work/result.json"] = {
            "status": "unsupported" if failure else "completed",
            "phases": {},
        }
        return a, {"worker_seconds": 2.0}, runner is None

    def record(t, a, r, row, prices):
        return {
            "id": t["id"],
            "attempt": a.name,
            "labels": travel.labels(t),
            "status": r["status"],
            "worker_seconds": 2.0,
            "attempt_bytes": 1,
            "base_seconds": 1.0,
            "stress_seconds": 1.0,
            "time_review": False,
            "storage_review": False,
            "interrupted": [],
        }

    def read(path):
        return attempts[path]

    def capture(path, value, write):
        if path.name.startswith("batch-"):
            batches.append(
                (
                    value["through"],
                    value["binding"],
                    value["budget"]["known_seconds"],
                    write,
                )
            )

    monkeypatch.setitem(
        sys.modules, "job_objects", SimpleNamespace(observe_named_job=None)
    )
    monkeypatch.setattr(travel.checks, "prices", lambda: (prices, paid))
    monkeypatch.setattr(travel.checks, "balances", balances)
    monkeypatch.setattr(
        travel.checks,
        "Pairs",
        lambda: SimpleNamespace(
            matched=1512,
            historical=lambda *_: None,
            add=lambda *_: None,
            finish=lambda *_: None,
        ),
    )
    monkeypatch.setattr(travel.checks, "controls", lambda *_: {})
    monkeypatch.setattr(travel.checks, "policy_lock", lambda *_: {})
    monkeypatch.setattr(travel, "check_lock", lambda *_: None)
    monkeypatch.setattr(travel.plan, "select_wells", lambda *_: {"review": []})
    monkeypatch.setattr(
        travel.plan,
        "prepare_inputs",
        lambda root, *args, write: {"inputs": inps[args[-1]["id"]]},
    )
    monkeypatch.setattr(travel.plan, "bind", lambda x, files: x)
    monkeypatch.setattr(
        travel,
        "extra",
        lambda x, *_: (
            dict(
                x,
                input_sha256="locked",
                phase_ids={k.split("-")[0]: k for k in travel.labels(x)},
            ),
            inps[x["id"]],
            "test",
        ),
    )
    monkeypatch.setattr(travel, "check_dependency", lambda: None)
    monkeypatch.setattr(store, "one", fake_one)
    monkeypatch.setattr(store, "read_or_commit", capture)
    monkeypatch.setattr(s, "read", read)
    monkeypatch.setattr(s, "check_pair", lambda *_: None)
    monkeypatch.setattr(recovery, "check_launch", lambda *_: None)
    monkeypatch.setattr(travel, "bound_task", lambda folder, t, write: t)
    monkeypatch.setattr(travel, "row_summary", record)
    monkeypatch.setattr(travel, "require_result", lambda *_: None)
    summary, _ = travel.run_queue(
        tmp_path, (), None, (), identity, run=True, recovery=link
    )
    assert len(calls) == 25 and calls[0] == (stop.TASK, store.launch_utf8, failure)
    assert sum(r is store.launch_utf8 for _, r, _ in calls) == 12
    assert sum(p is not None for _, _, p in calls) == 1
    assert len(batches) == 92
    for i, (n, binding, seconds, write) in enumerate(batches):
        assert write == (i >= 85)
        assert binding == s.digest(link if write else identity)
        assert seconds == pytest.approx(
            paid + 2 * n + (4.0795407 if write else 0), rel=0, abs=1e-10
        )
    assert summary["completed"] == 2283 and summary["technical_unstarted"] == 2
    assert summary["unsupported"] == [stop.TASK] and not summary["interrupted"]
    travel.travel_report.render(tmp_path, summary, True)
    travel.travel_report.render(tmp_path, summary, False)
    with (tmp_path / "results.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 2286
    assert (
        sum(float(r["previous_failure_seconds_once"] or 0) for r in rows) == 4.0795407
    )
    assert sum(float(r["worker_seconds_once"] or 0) for r in rows) == 4476.0
    assert [
        float(r["previous_failure_elapsed_seconds_info"])
        for r in rows
        if r["previous_failure_elapsed_seconds_info"]
    ] == [4.0809102999046445]
    note = (tmp_path / "REVIEW-zh.md").read_text(encoding="utf-8")
    assert (
        "attempt-002" in note and "4.0795407" in note and "4.0809102999046445" in note
    )
    calls.clear()
    batches.clear()
    (tmp_path / "SHA256.json").touch()
    attempts[tmp_path / "SHA256.json"] = {}
    monkeypatch.setattr(travel.grid_return, "assets", lambda *_: {})
    monkeypatch.setattr(travel, "independent", lambda *_: True)
    summary2, records = travel.run_queue(
        tmp_path, (), None, (), identity, run=False, recovery=link
    )
    assert summary2 == summary and len(records) == 2238 and not calls
    assert not any(w for *_, w in batches)
