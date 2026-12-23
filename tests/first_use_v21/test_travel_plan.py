"""Offline tests of non-formal inventory, pairing, lock and stream separation."""

import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/first_use_v21"))
import inventory
import middle_plan
import priority_plan
import travel_plan as p

import models


def find(**fields):
    return next(t for t in p.tasks() if all(t[k] == v for k, v in fields.items()))


def test_scope_and_priority():
    rows = p.tasks()
    old = {r["id"] for r in priority_plan.tasks() + middle_plan.tasks()}
    old.update(t["id"] for t in inventory.tasks() if t["phase"] in ("early", "tune"))
    assert len(old) == 156  # The nine grid additions do not belong to the base grid.
    assert {t["id"] for t in p.remaining()} == {
        t["id"] for t in inventory.tasks()
    } - old
    assert Counter(t["category"] for t in rows) == {
        "qualification": 310,
        "development": 1902,
    }
    assert p.BATCH_ENDS[:3] == (24, 30, 42)
    assert len(p.BATCH_ENDS) == 85 and p.BATCH_ENDS[-1] == len(rows) == 2212
    assert all(t["kernel"] == "rwm" and t["model"] in ("g16", "g64") for t in rows[:42])
    assert not any(
        t["model"] in ("w1", "logistic_formal") or t["dimension"] == 32 for t in rows
    )
    assert Counter(t["kernel"] for t in rows) == {"rwm": 1106 + 21, "mala": 1106 - 21}
    for i, end in enumerate(p.BATCH_ENDS):
        block = rows[p.BATCH_ENDS[i - 1] if i else 0 : end]
        assert {x["batch"] for x in block} == {i + 1} and len(block) <= 48
        if block[0]["phase"] == "calibrate":
            assert all(t["arm"] == "probe_only" for t in block[:4])
            assert all(t["arm"] != "probe_only" for t in block[4:])
    assert rows[0]["id"] == "check-g16-1024-01-cpu-rwm-sequential"
    rows[0]["model"] = "w1"
    assert p.tasks()[0]["model"] == "g16"


def test_bound_worker_schema_and_guards(tmp_path):
    costs = {
        "retained": 1024,
        "shared_seconds": 1,
        "setup_seconds": 0,
        "sequential_step_seconds": 0.2,
    }
    for t in p.tasks():
        extra = {
            "input_sha256": "a" * 64,
            "probe_sha256": "b" * 64 if t["probe_tape"] else None,
        }
        if t["coefficient"] is None:
            extra.update(p._coefficient(t, 1.0))
        if t["arm"] in ("probe_only", "first_use") or t["forced_preprobe"]:
            extra.update(costs={**costs, "retained": t["budget"]})
        if t["arm"] == "first_use":
            extra.update(penalty="inf")
        p.validate({**t, **extra})
    t = find(arm="first_use", model="g64", budget=1024)
    t.update(input_sha256="0" * 64, probe_sha256="1" * 64, costs=costs, penalty=0.0)
    for change in (
        {"probe_sha256": None},
        {"probe_sha256": "0" * 64},
        {"input_sha256": "abc"},
        {"penalty": float("inf")},
        {"penalty": -1},
        {"costs": {**costs, "retained": 256}},
        {"batch": 1},
        {"retained": 4096},
        {"dimension": 32},
        {"model": "g32_m256"},
        {"step_size": 3.6},
        {"arm": "w8"},
        {"campaign": "old"},
        {"extra": True},
    ):
        with pytest.raises(ValueError):
            p.validate({**t, **change})
    formal = next(t for t in inventory.tasks() if t["category"] == "formal")
    with pytest.raises(ValueError):
        p.prepare_inputs(tmp_path, tmp_path, tmp_path, formal)
    with pytest.raises(ValueError):
        p._dimension("w1")
    assert not list(tmp_path.iterdir())


def test_historical_prefix_and_probe(tmp_path, monkeypatch):
    # Synthetic evidence only, using the independent test namespace.
    source = tmp_path / "old"
    previous = tmp_path / "priority"
    root = tmp_path / "campaign"
    prior = previous / "inputs/g16-1.npz"
    prior.parent.mkdir(parents=True)
    data = models.make_inputs("g16", 1, priority=True, stream="test")
    np.savez(prior, **data)
    monkeypatch.setitem(p._PRIOR, "g16-1", p._sha(prior))
    inputs = []
    probes = []
    for n in (256, 1024, 4096):
        t = find(model="g16", arm="first_use", budget=n)
        files = p.prepare_inputs(root, source, previous, t)
        assert p.paths(root, t) == files
        assert files == p.prepare_inputs(root, source, previous, t, write=False)
        with np.load(files["inputs"]) as a, np.load(files["probe"]) as b:
            inputs.append(dict(a))
            probes.append(dict(b))
        assert (n == 1024) == (p._sha(files["inputs"]) == p._sha(prior))
        for key in data:
            if key in p._TAPE:
                assert inputs[-1][key].shape[1] == n + 512
                assert not np.array_equal(inputs[-1][key][:, :64], probes[-1][key])
                assert np.array_equal(inputs[-1][key][:, :768], data[key][:, :768])
            else:
                assert np.array_equal(data[key], probes[-1][key])
            assert np.array_equal(probes[-1][key], probes[0][key])
    for k in p._TAPE:
        assert np.array_equal(inputs[-1][k][:, :1536], data[k])
    direct = p.tasks()[0]
    files = p.prepare_inputs(root, source, previous, direct)
    assert files["probe"] is None
    p.validate(p.bind(direct, files))
    files["inputs"].write_bytes(b"tampered")
    with pytest.raises(ValueError):
        p.prepare_inputs(root, source, previous, direct)
    assert files["inputs"].read_bytes() == b"tampered"
    prior.write_bytes(b"changed")
    with pytest.raises(ValueError, match="historical"):
        p.prepare_inputs(tmp_path / "other", source, previous, direct)


def test_separate_wells_streams_lock_and_ties(tmp_path):
    tasks = [t for t in p.tasks() if t["phase"] == "tune_wells"]
    results = {}
    for t in tasks:
        f = p.prepare_inputs(tmp_path, tmp_path, tmp_path, t)
        task = p.bind(t, f)
        results[t["id"]] = {
            "task": task,
            "status": "completed",
            "audit": {"passed": True},
            "moved_all_chains": True,
            "primary_nonconstant": True,
            "esjd": 1.0 if t["coefficient"] in (1.0, 1.4, 1.6) else 0.5,
        }
    lock = p.select_wells(results)
    assert not lock["review"] and lock["selected"] == {"rwm": 1.0, "mala": 1.0}
    fit = find(phase="fit", model="wells_proxy")
    cal = find(phase="calibrate", model="wells_proxy", arm="probe_only")
    check = find(phase="check", model="wells_check")
    paths = [
        p.prepare_inputs(tmp_path, tmp_path, tmp_path, t) for t in (fit, cal, check)
    ]
    with pytest.raises(ValueError, match="lock"):
        p.bind(fit, paths[0])
    p.validate(p.bind(fit, paths[0], wells=lock))
    with (
        np.load(paths[0]["inputs"]) as a,
        np.load(paths[1]["inputs"]) as b,
        np.load(paths[2]["inputs"]) as c,
    ):
        assert np.array_equal(a["x"], b["x"]) and not np.array_equal(a["x"], c["x"])
        for key in (*p._TAPE, "initial"):
            assert not np.array_equal(a[key], b[key])
    for r in results.values():
        r["esjd"] = r["task"]["coefficient"]
    locked = p.select_wells(results)
    assert len(locked["review"]) == 2
    with pytest.raises(ValueError, match="lock"):
        p.bind(fit, paths[0], wells=locked)
    del results[tasks[0]["id"]]
    with pytest.raises(ValueError):
        p.select_wells(results)


def test_private_target_extension_and_long_analytic_replay():
    with pytest.raises(ValueError):
        models.make_inputs("g8_high", 1)
    t = find(model="g8_high", phase="fit_side", budget=4096)
    a = p._arrays(t, None, False)
    assert a["design"].shape == (65536, 8)
    path, events = p.replay(t["model"], a, "rwm", t["step_size"])
    assert path.shape == (4, 4608, 8) and events.shape == (4, 4608)
    # Compute independent uninterrupted trajectories to catch restart offsets.
    from parallelbayes.reference import Model, numpy_reference

    density, gradient = models._oracle("g8", a)
    ref = Model({}, 8, None, density, gradient, np.asarray, [])
    for i in range(4):
        x, y = numpy_reference(
            ref,
            "rwm",
            a["initial"][i],
            a["noise"][i],
            a["log_uniform"][i],
            t["step_size"],
        )
        np.testing.assert_array_equal(path[i], x)
        np.testing.assert_array_equal(events[i], y)
    with pytest.raises(ValueError):
        models.make_inputs("g8_high", 1)


def test_technical_inputs(tmp_path, monkeypatch):
    t = [r for r in p.remaining() if r["category"] == "technical"]
    assert len(t) == 72
    assert len({r["initial_group"] for r in t}) == 6
    assert not {r["initial_group"] for r in t} & {r["initial_group"] for r in p.tasks()}
    fixture = tmp_path / "prior/original/inputs/g128-1.npz"
    fixture.parent.mkdir(parents=True)
    data = models.make_inputs("g128", 1, stream="test")
    np.savez(fixture, **data)
    monkeypatch.setitem(p._PRIOR, "g128-1", p._sha(fixture))
    group = [r for r in t if r["model"] == "g128" and r["replicate"] == 1]
    assert len(group) == 12
    files = {p.technical_inputs(tmp_path, tmp_path, tmp_path, r) for r in group}
    assert len(files) == 1
    fit = find(phase="fit", model="g128", replicate=1)
    cal = find(phase="calibrate", model="g128", replicate=1, arm="probe_only")
    with np.load(files.pop()) as stored:
        for other in (
            data,
            p._arrays(fit, fixture, False),
            p._arrays(cal, fixture, True),
        ):
            assert np.array_equal(stored["design"], other["design"])
            for k in ("initial", *p._TAPE):
                assert not np.array_equal(stored[k][:, :64], other[k][:, :64])
    with pytest.raises(ValueError):
        p.technical_inputs(tmp_path, tmp_path, tmp_path, fit)
