"""Controller checks. No official processes or holdout inputs."""

import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/first_use_v21"))
import phase1 as s
import travel
import travel_checks as checks
import travel_store as store


def test_exact_coverage_and_no_holdout_workers():
    tasks = travel.queue()
    assert len(tasks) == 2238 and len(travel.BOUNDARIES) == 92
    assert len({i for t in tasks for i in travel.labels(t)}) == 2286
    assert all(t["category"] != "formal" and t["model"] != "w1" for t in tasks)
    assert all(t["kernel"] == "rwm" and t["phase"] == "check" for t in tasks[:42])
    assert sum(t["phase"] == "nuts_check" for t in tasks) == 2
    assert travel.describe()["first_three"] == [24, 6, 12]
    assert (
        sum(
            t["phase"] not in ("cold", "nuts_check", "tune_wells")
            and t["arm"] not in ("sequential", "probe_only")
            for t in tasks
        )
        == 1512
    )
    assert sum(t["arm"] == "probe_only" for t in tasks) == 216
    assert len([t for t in tasks if t["phase"] == "cold"]) == 24


def test_cost_binding_and_calibration():
    simulated = {}
    for t in travel.plan.tasks():
        if t["phase"] not in ("calibrate", "fit", "fit_side"):
            continue
        simulated[checks.key(t)] = {
            "task": dict(
                t,
                input_sha256=s.digest(t["initial_group"]),
                probe_sha256=s.digest(t["probe_tape"]),
            ),
            "fit_costs": [1 if t["arm"] == "sequential" else 2, 1, 0.01],
            "end_to_end_seconds": 1.0,
            "prediction": {w: 1.2 for w in checks.inventory.WINDOWS},
        }
    lock = checks.policy_lock(simulated)
    assert len(lock) == 36
    assert all(
        x["costs"]["setup_seconds"] == 1.0 and 0.18 < x["penalty"] < 0.19
        for x in lock.values()
    )
    name = next(k for k in simulated if k[0] == "calibrate" and k[-1] == "w32")
    simulated[name]["task"]["probe_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        checks.policy_lock(simulated)


def test_resource_hours_pause_and_clock(tmp_path):
    b = {"projected_windows_peak_bytes": 800 * s.GIB, "margin_h": 0}
    travel.check_budget(b, 1000 * s.GIB, 0)
    with pytest.raises(RuntimeError):
        travel.check_budget(b, 1000 * s.GIB, 1)
    with pytest.raises(RuntimeError):
        travel.check_budget(dict(b, margin_h=-0.1, required_h=418.69), 1200 * s.GIB, 0)
    for hr, yes in ((0, False), (9, True), (20, True), (21, False)):
        assert travel.daytime(datetime(2026, 12, 23, hr, tzinfo=travel.JST)) == yes
    (tmp_path / "PAUSE").touch()
    with pytest.raises(InterruptedError):
        travel.respect_hours(tmp_path, [], False)


def fake(root):
    data = root / "inputs.npz"
    data.write_bytes(b"mock synthetic input")
    task = {"id": "synthetic", "input_sha256": s.sha(data)}
    calls = []

    def worker(path, inp, rscript, script):
        calls.append(path.name)
        assert inp == data
        (path / "work").mkdir()
        s.commit(
            path / "work/result.json",
            {"task": task, "rehearsal": False, "status": "completed"},
        )
        return {"exit_code": 0, "worker_seconds": 0.1}

    def run(**kw):
        args = {
            "runner": worker,
            "observe": lambda _: {"state": "absent"},
            "guard": lambda: None,
        }
        args.update(kw)
        return store.one(root, task, data, None, "bound", "travel_worker.py", **args)

    return task, calls, run


def test_no_double_dispatch_or_silent_tamper(tmp_path):
    _t, calls, run = fake(tmp_path)
    assert run()[-1] is False
    path, _row, reused = run()
    assert reused and len(calls) == 1
    assert run(runner=None)[-1]
    (path / "work/result.json").write_text("{}")
    with pytest.raises(ValueError):
        run()
    assert len(calls) == 1


def test_failure_is_quarantined(tmp_path):
    _, calls, run = fake(tmp_path)
    with pytest.raises(RuntimeError):
        run(runner=lambda *args: {"exit_code": 1})
    with pytest.raises(ValueError):
        run()
    assert calls == []


def test_clean_interruption_once_only(tmp_path):
    t, calls, run = fake(tmp_path)
    partial = tmp_path / "runs" / t["id"] / "attempt-001"
    partial.mkdir(parents=True)
    s.commit(partial / "task.json", t)
    s.commit(partial / "binding.json", "bound")
    s.commit(partial / "launch.json", {"job": "synthetic"})
    with pytest.raises(RuntimeError):
        run(observe=lambda _: {"state": "active"})
    assert not calls
    _path, row, reused = run()
    assert (
        calls == ["attempt-002"] and not reused and row["prior"][0]["elapsed_unknown"]
    )
    assert run()[-1] and len(calls) == 1
    assert partial.exists()


@pytest.mark.parametrize(
    "filename", ["work/result.json", "work/path.npz", "stderr.log"]
)
def test_uncommitted_delivery_blocks_retry(tmp_path, filename):
    t, calls, run = fake(tmp_path)
    path = tmp_path / "runs" / t["id"] / "attempt-001" / filename
    path.parent.mkdir(parents=True)
    path.write_bytes(b"retain")
    with pytest.raises(ValueError):
        run()
    assert not calls and path.exists()


def test_incomplete_and_modified_batch(tmp_path):
    t, _, run = fake(tmp_path)
    path, _, _ = run()
    s.commit(tmp_path / "identity.json", {})
    store.prefix(tmp_path, [t["id"]], (1,))
    (tmp_path / "batch-0001.json").write_text("{}")
    (path / "receipt.json").unlink()
    with pytest.raises(ValueError):
        store.prefix(tmp_path, [t["id"]], (1,))


def test_archive_readback_and_recovery(tmp_path):
    root = tmp_path / "test"
    root.mkdir()
    (root / "a").write_bytes(b"a" * 200)
    (root / "b").write_bytes(b"b" * 200)
    s.commit(root / "SHA256.json", travel.grid_return.assets(root))
    staging = tmp_path / "test-private/staging"
    staging.mkdir(parents=True)
    bad = staging / "part-001.zip.old"
    bad.write_bytes(b"interrupted original")
    index = store.pack(root, limit=250)
    assert index["files"] == 3 and bad.read_bytes() == b"interrupted original"
    assert index == store.pack(root, write=False, limit=250)
    (tmp_path / "test-private/part-002.zip").unlink()
    with pytest.raises(FileNotFoundError):
        store.pack(root, limit=250)
    assert not (tmp_path / "test-private/part-002.zip").exists()


def test_only_native_windows_can_dispatch(tmp_path):
    with (
        patch.object(s, "windows_host", return_value=False),
        pytest.raises(RuntimeError),
    ):
        travel.native(tmp_path, (), Path("Rscript"), resume=False, day=False)


def test_both_nuts_budgets_reuse_existing_mh_inputs(tmp_path):
    requests = []

    def ready(root, first, prior, task, *, write):
        assert not write and task["replicate"] == 1 and not task["probe_tape"]
        requests.append(task["budget"])
        return {"inputs": f"input-{task['budget']}"}

    with (
        patch.object(travel.plan, "prepare_inputs", ready),
        patch("travel_nuts.bind", lambda task, path: task),
    ):
        for row in travel.queue()[-2:]:
            task, _path, script = travel.extra(row, tmp_path, (None, None, None), False)
            assert script == "travel_nuts.py" and task == row
    assert requests == [1024, 4096]


def test_dependency_lock_rejects_wrong_wheel(tmp_path):
    (tmp_path / "pyro_ppl-1.9.2-py3-none-any.whl").write_bytes(b"bad")
    with pytest.raises(ValueError):
        travel.travel_deps.wheels(tmp_path)


def test_missing_pyro_is_not_installed_on_resume(tmp_path):
    with (
        patch.object(travel.travel_deps, "native", return_value=None),
        patch("subprocess.run") as pip,
    ):
        with pytest.raises(FileNotFoundError):
            travel.travel_deps.prepare(tmp_path, allow_download=False)
        pip.assert_not_called()


def test_lock_cross_host_roundoff_only(tmp_path):
    first = {"cpu": {"penalty": 0.1, "costs": {"setup_seconds": 1.0}}}
    travel.check_lock(tmp_path, first, True)
    travel.check_lock(
        tmp_path,
        {"cpu": {"penalty": 0.10000000000000003, "costs": {"setup_seconds": 1.0}}},
        False,
    )
    with pytest.raises(ValueError):
        travel.check_lock(
            tmp_path, {"cpu": {"penalty": 0.11, "costs": {"setup_seconds": 1.0}}}, False
        )
    with pytest.raises(ValueError):
        travel.check_lock(
            tmp_path, {"cpu": {"penalty": 0.1, "costs": {"setup_seconds": 1.01}}}, False
        )


def test_each_task_gets_nonzero_storage_quote():
    for t in travel.queue():
        if t["phase"] in ("nuts_check", "cold"):
            continue
        assert checks.estimate(dict(t, base=0.001, stress=0.002))["attempt_bytes"] > 0


def test_review_counts_triple_once_and_preserves_unsupported(tmp_path):
    import csv

    from travel_report import render, status

    t = next(
        t for t in travel.queue() if t["phase"] == "cold" and t["backend"] == "inductor"
    )
    s.commit(tmp_path / "schedule.json", [t])
    a = tmp_path / "runs" / t["id"] / "attempt-001"
    (a / "work").mkdir(parents=True)
    s.commit(a / "work/result.json", {"status": "unsupported", "phases": {"cold": {}}})
    s.commit(a / "receipt.json", {"status": "completed"})
    row = {
        "id": t["id"],
        "labels": travel.labels(t),
        "attempt": a.name,
        "status": "unsupported",
        "worker_seconds": 2.0,
        "base_seconds": 3.0,
        "stress_seconds": 4.0,
        "time_review": True,
        "storage_review": False,
        "attempt_bytes": 100,
    }
    summary = {
        "planned": 3,
        "completed": 0,
        "unsupported": [t["id"]],
        "technical_unstarted": 2,
        "mh_pairs": 0,
        "interrupted": 0,
        "time_review": 1,
        "storage_review": 0,
        "records": [row],
        "commit": "fixture",
        "budget": {
            "known_seconds": 2.0,
            "remaining_base_h": 1.0,
            "remaining_stress_h": 2.0,
            "required_h": 3.0,
        },
    }
    render(tmp_path, summary, True)
    render(tmp_path, summary, False)
    with (tmp_path / "results.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert [r["outcome"] for r in rows] == ["unsupported", "not_started", "not_started"]
    assert sum(float(r["worker_seconds_once"] or 0) for r in rows) == 2.0
    assert status(tmp_path)["unsupported"] == 1 and status(tmp_path)["completed"] == 0
