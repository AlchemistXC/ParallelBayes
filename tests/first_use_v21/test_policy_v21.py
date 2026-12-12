"""Synthetic arithmetic checks only. Neither calibration observations nor timings."""

import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/first_use_v21"))
from policy import CORNERS, WINDOWS, Costs, calibrate, first_use, fit_costs, predict, short_race


def vectors(keys):
    rows = {}
    for i, k in enumerate(keys):
        rows[k] = [
            (f"{100 + 9 * i + j:064x}", dict.fromkeys(WINDOWS, 1.2), dict.fromkeys(WINDOWS, 1.5))
            for j in range(9)
        ]
    return rows, [f"{i:064x}" for i in range(3 * len(keys))]


class Decision(unittest.TestCase):
    def setUp(self):
        self.costs = Costs(1024, 1.0, 0.25, 0.01)
        self.probe = dict(
            paid_seconds=2.0,
            sequential_64_seconds=0.5,
            rounds={"w8": 32, "w32": 8},
            round_seconds=dict.fromkeys(WINDOWS, 0.005),
        )

    def test_medians_raw_bilinear_and_domain(self):
        pairs = [(1.0, 2.0, 0.2, 0.01), (4.0, 1.0, 0.3, 0.02), (9.0, 30.0, 0.1, 0.01)]
        g = dict.fromkeys(CORNERS, pairs)
        g["g128_high"] = [(14.0, 2.0, 0.2, 0.01)] * 3
        self.assertAlmostEqual(
            fit_costs("g32_m16384", 1024, g).shared_seconds,
            6 + 10 * (32 - 8) / 120 * (16384 - 256) / 65280,
        )
        self.assertEqual(fit_costs("w1", 1024, {"wells_proxy": pairs}), Costs(1024, 6.0, 0.2, 0.01))
        self.assertIsNone(fit_costs("w1", 4096, {"wells_proxy": pairs}))
        self.assertEqual(first_use(fit_costs("ode", 1024, {}), 0.0)["reason"], "out_of_domain")
        with self.assertRaises(ValueError):
            fit_costs("logistic_formal", 1024, {"wells_proxy": pairs})

    def test_four_corner_ninth_rank_and_clipping(self):
        cells, fit = vectors(CORNERS)
        self.assertEqual(calibrate("g32_m256", cells, fit_input_sha256s=fit), 0.0)
        cells["g8"][5][1]["w64"] = 3.0
        cells["g128_high"][0][2]["w4"] = 0.3
        self.assertAlmostEqual(calibrate("g64", cells, fit_input_sha256s=fit), math.log(4.0))
        cells["g8"][3][2]["w8"] = None
        penalty = calibrate("g64", cells, fit_input_sha256s=fit)
        self.assertEqual(penalty, math.inf)
        result = first_use(self.costs, penalty, **self.probe)
        self.assertEqual(result["choice"], "sequential")
        self.assertTrue(all(row["score"] == 0 for row in result["windows"].values()))

    def test_incomplete_vector_overlap_and_wrong_proxy_rejected(self):
        cells, fit = vectors(["wells_proxy"])
        self.assertEqual(calibrate("w1", cells, fit_input_sha256s=fit), 0.0)
        rows = cells["wells_proxy"]
        for model, records, ids in (
            ("logistic_formal", rows, fit),
            ("w1", rows[:-1], fit),
            ("w1", [rows[0], *rows[:-1]], fit),
            ("w1", rows, [rows[0][0], *fit[1:]]),
        ):
            with self.assertRaises(ValueError):
                calibrate(model, {"wells_proxy": records}, fit_input_sha256s=ids)
        del rows[0][2]["w8"]
        with self.assertRaises(ValueError):
            calibrate("w1", cells, fit_input_sha256s=fit)

    def test_progress_interpolation_and_single_charge(self):
        seq, rows = predict(self.costs, **self.probe)
        self.assertEqual(seq, 13.0)
        for w, p in zip(WINDOWS, (1.0, 2.0, 4.0, 8.0, 16.0)):
            self.assertAlmostEqual(rows[w]["progress"], p)
            self.assertAlmostEqual(rows[w]["seconds"], 3.25 + 1536 * 0.005 / p)
        chosen = first_use(self.costs, 0.0, **self.probe)
        self.assertEqual(chosen["choice"], "w64")
        self.assertAlmostEqual(chosen["strategy_seconds"], 3.73)
        self.assertEqual(first_use(self.costs, math.log(4.0), **self.probe)["strategy_seconds"], 15.0)

    def test_skip_forced_calibration_and_paid_fallback(self):
        slow = Costs(1024, 100.0, 0.25, 0.001)
        self.assertEqual(first_use(slow, 0.0)["paid_seconds"], 0.0)
        self.assertEqual(first_use(slow, 0.0)["choice"], "sequential")
        self.assertEqual(len(predict(slow, **self.probe)[1]), 5)
        self.assertIsNone(first_use(self.costs, 0.0)["choice"])
        for invalid in (
            {},
            {"rounds": {"w8": 0, "w32": 2}},
            {"round_seconds": {"w8": 0.01}},
            {"sequential_64_seconds": math.nan},
        ):
            args = {**self.probe, **invalid} if invalid else {"paid_seconds": 2.0}
            result = first_use(self.costs, 0.0, **args)
            self.assertEqual(result["reason"], "failed_probe")
            self.assertEqual(result["strategy_seconds"], self.costs.baseline + 2.0)
        with self.assertRaises(ValueError):
            first_use(self.costs, 0.0, rounds={})

    def test_exact_threshold_and_ties(self):
        costs = Costs(256, 0.0, 0.0, 0.01)
        args = dict(
            paid_seconds=1.0,
            sequential_64_seconds=2.2 / 12,
            rounds={"w8": 64, "w32": 64},
            round_seconds=dict.fromkeys(WINDOWS, 1 / 768),
        )
        r = first_use(costs, 0.0, **args)
        self.assertEqual(r["windows"]["w4"]["score"], 1.1)
        self.assertEqual(r["choice"], "sequential")
        args["sequential_64_seconds"] = 0.25
        self.assertEqual(first_use(costs, 0.0, **args)["choice"], "w4")

    def test_race_tie_order_and_failure(self):
        samples = dict(sequential=0.5, w8=0.5, w32=0.5)
        self.assertEqual(short_race(samples, paid_seconds=2.0)["choice"], "sequential")
        samples["sequential"] = 0.6
        self.assertEqual(short_race(samples, paid_seconds=2.0)["choice"], "w8")
        samples["w32"] = None
        self.assertEqual(
            short_race(samples, paid_seconds=2.0),
            dict(choice="sequential", reason="failed_probe", paid_seconds=2.0),
        )


if __name__ == "__main__":
    unittest.main()
