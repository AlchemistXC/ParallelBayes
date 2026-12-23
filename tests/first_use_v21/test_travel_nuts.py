"""Synthetic-only NUTS input, diagnostics and no-overlap tests.

For a live four-child rehearsal run this file directly with --rscript PATH
under an environment with pyro-ppl 1.9.2. No Windows qualification is issued.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/first_use_v21"))
import travel_nuts as n

import models


def fixture(root):
    data = models.make_inputs("logistic_check", 1, stream="test")
    path = root / "test.npz"
    np.savez(path, **data)
    task = n.bind(next(iter(n.ROWS.values())), path, rehearsal=True)
    return path, task, data


def test_two_accepted_ids_and_seed_domains(tmp_path):
    inp, task, source = fixture(tmp_path)
    assert len(n.ROWS) == 2
    assert {t["budget"] for t in n.ROWS.values()} == {1024, 4096}
    assert (
        len(
            {
                n.seed(t, i, flag)
                for t in n.ROWS.values()
                for i in range(4)
                for flag in (True, False)
            }
        )
        == 16
    )
    trials, successes, q = n.load(task, inp, True)
    np.testing.assert_array_equal(trials, source["trials"])
    np.testing.assert_array_equal(successes, source["successes"])
    np.testing.assert_array_equal(
        q, models.coordinates("logistic_check", source, source["initial"])
    )
    with pytest.raises(ValueError):
        n.load(task, inp, False)
    with pytest.raises(ValueError):
        n.load(n.bind(n.ROWS[task["id"]], inp), inp, False)
    for key, v in [
        ("phase", "formal"),
        ("model", "logistic_formal"),
        ("replicate", 2),
        ("budget", 16384),
        ("device", "cuda"),
        ("kernel", "rwm"),
    ]:
        with pytest.raises(ValueError):
            n.bind({**n.ROWS[task["id"]], key: v}, inp)
    with pytest.raises(ValueError):
        n.load({**task, "warmup": 512}, inp, True)
    with pytest.raises(ValueError):
        n.load({**task, "full_mass": True}, inp, True)


def test_scaled_and_unscaled_density_and_gradient(tmp_path):
    inp, task, a = fixture(tmp_path)
    trials, successes, starts = n.load(task, inp, True)
    value, gradient = models._oracle("logistic_check", a)
    jac = models.log_abs_det("logistic_check", a)
    for q, u in zip(starts, a["initial"], strict=True):
        lp, dlp = n.starts(q, trials, successes)
        np.testing.assert_allclose(lp + jac, value(u), atol=1e-10, rtol=1e-13)
        np.testing.assert_allclose(dlp * n.SCALE, gradient(u), atol=1e-10, rtol=1e-13)


def test_child_failure_or_missing_diagnostics_fail_closed(tmp_path):
    inp, task, _ = fixture(tmp_path)
    data = n.load(task, inp, True)
    for i in range(4):
        folder = tmp_path / f"chain-{i}"
        folder.mkdir()
        n.worker.save(folder / "result.json", {"status": "failed"})
    with pytest.raises(ValueError):
        n.collect(task, data, tmp_path, True)


def rehearsal(rscript):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        inp, task, _ = fixture(root)
        n.worker.save(root / "task.json", task)
        out = root / "work"
        subprocess.run(
            [
                sys.executable,
                "-B",
                str(n.__file__),
                "--rehearsal",
                "--inputs",
                str(inp),
                "--task",
                str(root / "task.json"),
                "--output",
                str(out),
                "--rscript",
                str(rscript),
                "--started-ns",
                str(perf_counter_ns()),
            ],
            check=True,
        )
        summary = n._check(task, inp, out, rscript, True)
        assert summary["shape"] == [12, 4, 132] and summary["new_sampler_calls"] == 0
        with pytest.raises(ValueError):
            n.recheck(task, inp, out, rscript)
        # Isolated synthetic output, deliberately damage the fourth chain.
        (out / "chain-3" / "chain.npz").write_bytes(b"broken")
        with pytest.raises(ValueError, match="hash"):
            n._check(task, inp, out, rscript, True)
        print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rscript", type=Path, required=True)
    rehearsal(parser.parse_args().rscript)
