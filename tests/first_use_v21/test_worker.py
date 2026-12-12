"""Scientific checks for the v2.1 synthetic single-task worker."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/first_use_v21"))
import worker
from models import make_inputs, replay


def task(**changes):
    return dict(
        {
            "id": "test",
            "model": "g8",
            "replicate": 1,
            "kernel": "rwm",
            "device": "cpu",
            "arm": "sequential",
            "step_size": 1.0,
        },
        **changes,
    )


class Segments(unittest.TestCase):
    def test_sequential(self):
        events = np.full((4, 1536), True)
        events[0, 509:522] = False
        diag = dict(iterations=1536, confirmed=events.size, status=0, rounds=[])
        r = worker.segment_summary(events, diag, "sequential", 1)
        self.assertEqual(r["discard"]["longest_rejection_by_chain"], [3, 0, 0, 0])
        self.assertEqual(r["retained"]["longest_rejection_by_chain"], [10, 0, 0, 0])
        for segment in r.values():
            self.assertEqual(segment["progress_per_round"], 1.0)
            self.assertEqual(segment["partial_width_rounds"], 0.0)

    def test_picard_straddling_512_and_truncated_suffix(self):
        events = np.zeros((4, 540), dtype=bool)
        rounds = [dict(offset=i * 30, confirmed_prefix=30) for i in range(18)]
        diag = dict(iterations=len(rounds), confirmed=events.size, status=0, rounds=rounds)
        r = worker.segment_summary(events, diag, "online_picard", 32)
        self.assertAlmostEqual(r["discard"]["weighted_rounds"], 17 + 2 / 30)
        self.assertAlmostEqual(r["retained"]["weighted_rounds"], 28 / 30)
        self.assertAlmostEqual(r["retained"]["progress_per_round"], 30)
        self.assertAlmostEqual(r["discard"]["partial_width_rounds"], 2 / 30)
        self.assertAlmostEqual(r["retained"]["partial_width_rounds"], 28 / 30)
        self.assertEqual(r["discard"]["boundary_blocks"], 1)
        self.assertEqual(r["retained"]["longest_rejection_by_chain"], [28] * 4)
        for change in (dict(offset=511), dict(confirmed_prefix=29), dict(confirmed_prefix=31)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                bad = rounds[:-1] + [dict(rounds[-1], **change)]
                worker.segment_summary(events, dict(diag, rounds=bad), "online_picard", 32)

    def test_quasi_deer_counts_each_iteration(self):
        events = np.zeros((4, 530), dtype=bool)
        rounds = [
            dict(offset=i, iteration=j, residual=(100.0 if j == 1 else 0.2), confirmed=4 * i)
            for i in range(0, 530, 64)
            for j in (1, 2)
        ]
        diag = dict(iterations=len(rounds), confirmed=events.size, status=0, rounds=rounds)
        r = worker.segment_summary(events, diag, "quasi_deer", 64)
        self.assertEqual(r["discard"]["progress_per_round"], 32)
        self.assertEqual(r["retained"]["weighted_rounds"], 2)
        self.assertEqual(r["retained"]["partial_width_rounds"], 2)
        self.assertEqual(r["retained"]["progress_per_round"], 9)
        for change in (
            dict(residual=1.01),
            dict(residual=np.nan),
            dict(iteration=1),
            dict(projection_acceptance_consistent=False),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                bad = rounds[:-1] + [dict(rounds[-1], **change)]
                worker.segment_summary(events, dict(diag, rounds=bad), "quasi_deer", 64)


class Integrity(unittest.TestCase):
    def test_phase_and_platform_boundaries(self):
        with patch.object(worker.sys, "platform", "win32"):
            worker.valid_task(task(), False)
            worker.valid_task(task(model="g64", arm="w64", device="cuda"), False)
            for change in (
                dict(model="g32"),
                dict(model="wells_proxy"),
                dict(model="ode"),
                dict(arm="w32"),
                dict(device="cuda"),
                dict(model="g64", replicate=2),
                dict(arm="first_use"),
                dict(step_size=float("nan")),
            ):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    worker.valid_task(task(**change), False)
        with patch.object(worker.sys, "platform", "darwin"), self.assertRaises(RuntimeError):
            worker.valid_task(task(), False)
        with self.assertRaises(ValueError):
            worker.valid_task(task(model="wells"), True)
        with self.assertRaises(ValueError):
            worker.valid_task(task(device="cuda"), True)

    def test_events_and_exact_rejection(self):
        a = make_inputs("g8", 1, draws=25, stream="test")
        path, events = replay("g8", a, "rwm", 1.0)
        self.assertTrue(worker.audit(task(), a, path, events)["passed"])
        wrong = events.copy()
        wrong[0, 0] = not wrong[0, 0]
        self.assertFalse(worker.audit(task(), a, path, wrong)["passed"])
        i, j = np.argwhere(~events)[0]
        path[i, j, 0] += 1e-11
        r = worker.audit(task(), a, path, events)
        self.assertLess(r["max_normalized_error"], 1.0)
        self.assertFalse(r["passed"])
        self.assertGreater(r["rejection_self_transition_mismatches"], 0)

    def test_signed_zero_rejection_is_not_bitwise_identical(self):
        a = make_inputs("g8", 1, draws=1, stream="test")
        a["initial"][:] = 0.0
        a["noise"][:] = 99.0
        path, events = replay("g8", a, "rwm", 1.0)
        self.assertFalse(events.any())
        path[0, 0, 0] = -0.0
        result = worker.audit(task(), a, path, events)
        self.assertEqual(result["max_normalized_error"], 0.0)
        self.assertEqual(result["rejection_self_transition_mismatches"], 1)
        self.assertFalse(result["passed"])

    def test_posterior_axis_order_and_functions(self):
        q = np.zeros((4, 9, 8))
        q[2, 3, 0] = np.sqrt(7.0)
        vals, names = worker.variables("g8", {}, q)
        self.assertEqual(vals.shape, (9, 4, 11))
        self.assertEqual(vals[3, 2, names.index("q1")], 1.0)
        self.assertAlmostEqual(vals[3, 2, names.index("z")], 4 / np.sqrt(3.0))
        with tempfile.TemporaryDirectory() as root:

            def fake_r(command, **kwargs):
                d = Path(command[-1])
                data = (d / "draws.f64").read_bytes()
                got = np.frombuffer(data, dtype="<f8").reshape(vals.shape, order="F")
                np.testing.assert_array_equal(got, vals)
                (d / "draws.f64.roundtrip").write_bytes(data[:-1])

            with (
                patch.object(worker.subprocess, "run", side_effect=fake_r),
                self.assertRaises(ValueError),
            ):
                worker.deliver(vals, names, Path(root) / "r", "Rscript")

    def test_atomic_marker_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as root:
            marker = Path(root) / "result.json"
            worker.save(marker, {"status": "failed", "residual": np.inf})
            with self.assertRaises(FileExistsError):
                worker.save(marker, {"status": "completed"})
            self.assertEqual(json.loads(marker.read_text()), {"status": "failed", "residual": "inf"})


if __name__ == "__main__":
    unittest.main()
