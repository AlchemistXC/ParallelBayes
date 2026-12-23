"""Synthetic CPU-only tests. No study inputs, Windows results or R timings."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/first_use_v21"))
import travel_worker as w

import models


class TravelWorker(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def fixture(self, phase, arm, model="g8", kernel="rwm", n=1024, skip=False):
        task = next(
            t
            for t in w.plan.tasks()
            if (t["phase"], t["arm"], t["model"], t["kernel"], t["device"], t["budget"])
            == (phase, arm, model, kernel, "cpu", n)
        )
        alias = "wells_proxy" if model == "wells_check" else model
        data = models.make_inputs(alias, 1, stream="test", priority=model == "g16")
        rng = np.random.default_rng(56874)
        main = self.root / "input.npz"
        for path, length in ((main, n + 512), (main.with_suffix(".probe.npz"), 64)):
            shape = (4, length, task["dimension"])
            np.savez(
                path,
                **dict(
                    data,
                    noise=rng.standard_normal(shape),
                    log_uniform=np.log1p(-rng.random(shape[:2])),
                    directions=(2 * rng.integers(0, 2, shape) - 1).astype(float),
                ),
            )
        cost = {
            "retained": n,
            "shared_seconds": 1.0,
            "setup_seconds": 1e6 if skip else 0.0,
            "sequential_step_seconds": 0.01,
        }
        task = w.plan.bind(
            task,
            {
                "inputs": main,
                "probe": main.with_suffix(".probe.npz") if task["probe_tape"] else None,
            },
            costs=cost
            if arm in ("first_use", "probe_only") or task["forced_preprobe"]
            else None,
            penalty="inf" if arm == "first_use" else None,
            wells={"version": w.plan.VERSION, "selected": {kernel: 1.0}, "review": []},
        )
        args = SimpleNamespace(
            inputs=main,
            output=self.root / "work",
            task=self.root / "task.json",
            rehearsal=True,
            rscript="stub",
            started_ns=w.clock(),
        )
        args.output.mkdir()
        w.base.save(args.task, task)
        return args, task

    def run_one(self, args, task):
        result = {"status": "failed"}
        # The production wrapper starts a fresh worker process for each task.
        with (
            patch.object(w.torch, "set_num_interop_threads"),
            patch.object(w.torch, "set_num_threads"),
            patch.object(w.base, "deliver", return_value={"status": "test"}),
        ):
            w.execute(args, result)
        self.assertEqual(result["status"], "completed")
        w.base.save(args.output / "result.json", result)
        with patch.object(
            w.base, "sample", side_effect=AssertionError("recheck dispatched")
        ):
            verified = w.recheck(task, args.inputs, args.output)
        return result, verified

    def test_direct_fit_side_4096_and_tamper_detection(self):
        args, task = self.fixture("fit_side", "sequential", n=4096)
        result, v = self.run_one(args, task)
        self.assertNotIn("decision", result)
        self.assertEqual(v["audit"]["checked_transitions"], 4 * 4608)
        self.assertEqual(v["variables"][0].shape, (4096, 4, 11))
        a, b, s = result["fit_costs"]
        self.assertAlmostEqual(a + b + s * 4608, result["end_to_end_seconds"])
        data = w.arrays(args.output / "path.npz")
        data["accept"][1, -1] ^= True
        np.savez(args.output / "path.npz", **data)
        with self.assertRaises(ValueError):
            w.recheck(task, args.inputs, args.output)

    def test_mala_prediction_only_never_opens_main(self):
        args, task = self.fixture("calibrate", "probe_only", kernel="mala")
        args.inputs.unlink()
        result, v = self.run_one(args, task)
        self.assertIsNone(v["audit"])
        self.assertIsNone(v["variables"])
        self.assertIsNone(result["main_read_ns"])
        self.assertEqual(set(result["prediction"]), set(w.policy.WINDOWS))
        self.assertTrue(
            all(r["checked_transitions"] == 256 for r in v["probes"].values())
        )
        for row in result["probe"]["micro"].values():
            self.assertEqual(row["diagnostics"]["iterations"], 1)
        (args.output / "decision.json").write_text("{}")
        with self.assertRaises(ValueError):
            w.recheck(task, args.inputs, args.output)

    def test_forced_window_and_precommit(self):
        args, task = self.fixture("calibrate", "w8", model="wells_proxy", skip=True)
        observed = []
        actual = np.load

        def gate(path, *a, **kw):
            if path == args.inputs:
                observed.append(w.read(args.output / "decision-lock.json"))
            return actual(path, *a, **kw)

        with patch.object(w.np, "load", side_effect=gate):
            result, v = self.run_one(args, task)
        self.assertTrue(observed)
        self.assertEqual(observed[0]["sha256"], result["decision_sha256"])
        self.assertEqual(result["decision"]["reason"], "forced")
        self.assertEqual(result["window"], 8)
        self.assertEqual(v["variables"][1], ["alpha", "beta"])

    def test_screened_strategy_skips_probe(self):
        args, task = self.fixture("check", "first_use", "g16", skip=True)
        args.inputs.with_suffix(".probe.npz").unlink()
        r, v = self.run_one(args, task)
        self.assertEqual(r["decision"]["reason"], "skip")
        self.assertEqual(v["probes"], {})

    def test_penalized_policy_and_probe_tamper(self):
        args, task = self.fixture("check", "first_use", "g16")
        r, v = self.run_one(args, task)
        self.assertEqual(r["decision"]["reason"], "low_score")
        self.assertEqual(r["executor"], "sequential")
        self.assertEqual(set(v["probes"]), set(w.policy.RACE))
        self.assertGreater(r["end_to_end_seconds"], r["decision"]["paid_seconds"])
        result = w.read(args.output / "result.json")
        result["probe"]["micro"]["w8"]["seconds"] *= 2
        with self.assertRaises(ValueError):
            w.verify(task, args.inputs, args.output, result, checking=True)

    def test_race_no_microbenchmarks(self):
        args, task = self.fixture("check", "short_race", "wells_check")
        r, v = self.run_one(args, task)
        self.assertEqual(r["probe"]["micro"], {})
        self.assertEqual(r["decision"]["reason"], "shortest_sample")
        self.assertEqual(v["variables"][0].shape, (1024, 4, 2))

    def test_failed_preprobe_is_recorded_and_quarantined(self):
        args, _ = self.fixture("check", "short_race", "g16")
        execute = w.base.sample

        def damaged(*a, **kw):
            out = execute(*a, **kw)
            out.update(
                status="failed",
                failed_trajectory=out["unconstrained"],
                stopping_reason="injected_failure",
            )
            return out

        result = {"status": "failed"}
        with (
            patch.object(w.torch, "set_num_interop_threads"),
            patch.object(w.torch, "set_num_threads"),
            patch.object(w.base, "sample", side_effect=damaged) as calls,
            self.assertRaisesRegex(ValueError, "Invalid pre-freeze probe"),
        ):
            w.execute(args, result)
        self.assertEqual(calls.call_count, 1)
        self.assertEqual(result["status"], "failed")
        self.assertNotIn("main_read_ns", result)
        self.assertTrue((args.output / "probe-sequential-path.npz").exists())
        self.assertFalse((args.output / "path.npz").exists())
        self.assertFalse((args.output / "decision-lock.json").exists())

    def test_formula_cannot_discount_underpaid_probe(self):
        _args, task = self.fixture("check", "short_race", "g16")
        with self.assertRaisesRegex(ValueError, "omits measured work"):
            w.decide(
                task,
                {
                    "paths": {arm: {"sample_seconds": 1.0} for arm in w.policy.RACE},
                    "micro": {},
                    "paid_seconds": 2.999,
                },
            )

    def test_reject_changed_assignment_and_false_production(self):
        args, task = self.fixture("check", "first_use", "g16")
        with self.assertRaises(ValueError):
            w.plan.validate(dict(task, phase="formal"))
        args.rehearsal = False
        with patch.object(w.sys, "platform", "darwin"), self.assertRaises(RuntimeError):
            w.execute(args, {})


if __name__ == "__main__":
    unittest.main()
