"""Portable double of the Windows Job. No CUDA, sampler or official input."""

import math
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/first_use_v21"))
import phase1 as s
import travel_stop as stop
import travel_store as store
import travel_tech as tech


@pytest.fixture
def scenario(tmp_path, monkeypatch):
    data = tmp_path / "array"
    data.write_bytes(b"test array")
    task = tech.bind(tech.rows()[stop.TASK], data)
    # A permissible last-bit difference in the archived Windows calculation.
    task["step_size"] = math.nextafter(task["step_size"], math.inf)
    old = tmp_path / "runs" / stop.TASK / "attempt-001"
    new = old.with_name("attempt-002")

    def original(a, *_):
        assert a == old
        work = a / "work"
        work.mkdir()
        error = "UnicodeDecodeError: 'gbk' codec can't decode byte 0x94 in position 618"
        (work / "failed.log").write_text(
            "load_template cutedsl_mm_grouped\n" + error, encoding="utf-8"
        )
        s.commit(
            work / "result.json",
            {
                "task": task,
                "rehearsal": False,
                "status": "failed",
                "error": error,
                "phases": {"cold": {}},
            },
        )
        return {"worker_seconds": 4.0795407, "exit_code": 1}

    with (
        monkeypatch.context() as clock,
        pytest.raises(RuntimeError, match="Worker failed"),
    ):
        stamps = iter([0.0, 4.0809102999046445])
        clock.setattr(store, "time", SimpleNamespace(perf_counter=lambda: next(stamps)))
        store.one(
            tmp_path,
            task,
            data,
            None,
            "old",
            "travel_tech.py",
            runner=original,
            guard=lambda: None,
        )
    failure = stop.failed(tmp_path, task, "old")
    calls = []
    cfg = SimpleNamespace(
        task=task,
        old=old,
        new=new,
        data=data,
        calls=calls,
        failure=failure,
        interrupt=False,
        exit_code=0,
    )

    class Job:
        def __init__(self, name, *, commit_limit_bytes):
            assert commit_limit_bytes == 16 * s.GIB

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def launch_suspended(self, cmd, cwd, out, err, environment=None):
            calls.append(environment)
            assert cwd == s.ROOT and cmd[-2] == "--started-ns"
            self.work = Path(cmd[cmd.index("--output") + 1])
            if cfg.interrupt:
                raise KeyboardInterrupt
            return 123

        def resume(self):
            self.work.mkdir()
            if getattr(cfg, "modify_original", False):
                (old / "work/failed.log").write_text("changed")
            if cfg.exit_code == 0:
                s.commit(
                    self.work / "result.json",
                    {"task": task, "status": "completed", "rehearsal": False},
                )

        def poll(self):
            return cfg.exit_code

        def observe(self):
            return {"kernel_peak_job_commit_bytes": 100}

    monkeypatch.setitem(sys.modules, "job_objects", SimpleNamespace(Job=Job))
    monkeypatch.setitem(
        sys.modules,
        "psutil",
        SimpleNamespace(virtual_memory=lambda: SimpleNamespace(total=32 * s.GIB)),
    )
    monkeypatch.setenv("PYTHONUTF8", "0")
    monkeypatch.setenv("TEST_DO_NOT_LOG", "secret-value")

    def run(**kwargs):
        opts = {
            "root": tmp_path,
            "task": task,
            "inputs": data,
            "rscript": None,
            "binding": "new",
            "script": "travel_tech.py",
            "failure": failure,
            "runner": store.launch_utf8,
            "guard": lambda: None,
        }
        return store.one(**{**opts, **kwargs})

    cfg.run = run
    return cfg


def test_retry_once_preserves_original_and_limits_environment(scenario):
    c = scenario
    old = s.sha(c.old / "receipt.json"), s.hashes(c.old)
    path, row, cached = c.run()
    assert path == c.new and not cached and row["binding"] == "new"
    assert row["previous_failure"] == c.failure and row["prior"] == []
    assert c.calls == [{**os.environ, "PYTHONUTF8": "1"}]
    assert os.environ["PYTHONUTF8"] == "0"
    receipt = s.read(path / "launch.json")
    assert receipt["environment"] == {"PYTHONUTF8": "1"}
    assert "secret-value" not in str(receipt)
    assert c.run() == c.run(runner=None) == (path, row, True)
    assert len(c.calls) == 1
    assert (s.sha(c.old / "receipt.json"), s.hashes(c.old)) == old


@pytest.mark.parametrize(
    "change",
    [
        "input",
        "receipt",
        "same_binding",
        "old_binding",
        "task",
        "script",
        "missing",
        "ordinary",
        "no_permission",
        "read_only",
        "step",
    ],
)
def test_failure_gate_before_dispatch(scenario, change):
    c = scenario
    opts = {
        "receipt": {"failure": dict(c.failure, receipt_sha256="changed")},
        "same_binding": {"binding": "old"},
        "old_binding": {"failure": dict(c.failure, binding="foreign")},
        "task": {"task": dict(c.task, id="different-task")},
        "script": {"script": "travel_worker.py"},
        "ordinary": {"runner": store.launch},
        "no_permission": {"failure": None},
        "read_only": {"runner": None},
        "step": {"task": dict(c.task, step_size=9.0)},
    }
    if change == "input":
        c.data.write_bytes(b"changed")
    elif change == "missing":
        (c.old / "receipt.json").unlink()
    with pytest.raises(ValueError):
        c.run(**opts.get(change, {}))
    assert not c.new.exists() and not c.calls


@pytest.mark.parametrize("change", ["original", "link", "binding", "input", "prior"])
def test_recheck_both_receipts_on_replay(scenario, change):
    c = scenario
    c.run()
    if change == "input":
        c.data.write_bytes(b"changed")
    else:
        marker = (c.old if change == "original" else c.new) / "receipt.json"
        row = s.read(marker)
        if change == "original":
            row["error"] = "altered"
        elif change == "link":
            row["previous_failure"]["worker_seconds"] = 0
        elif change == "binding":
            (c.new / "binding.json").write_text('"foreign"')
            row["files"] = s.hashes(c.new)
        elif change == "prior":
            row["prior"].append(c.failure)
        marker.unlink()
        s.commit(marker, row)
    with pytest.raises(ValueError):
        c.run(runner=None)
    assert len(c.calls) == 1


@pytest.mark.parametrize("interrupted", [False, True])
def test_failed_or_interrupted_second_attempt_exhausts_retry(scenario, interrupted):
    c = scenario
    c.interrupt = interrupted
    c.exit_code = 1
    with pytest.raises(KeyboardInterrupt if interrupted else RuntimeError):
        c.run()
    if interrupted:
        assert not (c.new / "receipt.json").exists()
    else:
        row = s.read(c.new / "receipt.json")
        assert row["status"] == "failed" and row["previous_failure"] == c.failure
    with pytest.raises(ValueError):
        c.run()
    assert len(c.calls) == 1 and store.state(c.old.parent) == [c.old, c.new]


def test_original_evidence_changed_during_retry(scenario):
    c = scenario
    c.modify_original = True
    with pytest.raises(ValueError):
        c.run()
    row = s.read(c.new / "receipt.json")
    assert row["status"] == "failed" and row["previous_failure"] == c.failure


def test_utf8_launcher_is_inductor_only(scenario, tmp_path):
    c = scenario
    with pytest.raises(ValueError):
        store.launch_utf8(c.old, c.data, None, "travel_worker.py")
    eager = tech.bind(tech.rows()[stop.TASK.replace("inductor", "eager")], c.data)
    s.commit(tmp_path / "task.json", eager)
    with pytest.raises(ValueError):
        store.launch_utf8(tmp_path, c.data, None, "travel_tech.py")
    assert not c.calls
    store.launch(tmp_path, c.data, None, "travel_tech.py")
    assert c.calls == [None] and "environment" not in s.read(tmp_path / "launch.json")
