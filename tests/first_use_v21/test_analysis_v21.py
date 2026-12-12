"""Only generated timing examples. No real task outputs or random arrays."""

from collections import Counter
from hashlib import sha256
import math
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.first_use_v21.analysis import co_primary, condition_index
from scripts.analysis.prospective_first_use_summary import bca_mean


class Analysis(unittest.TestCase):
    def setUp(self):
        self.ids = [sha256(str(i).encode()).hexdigest() for i in range(32)]
        self.rows = [
            dict(
                input_sha256=k,
                complete=True,
                sequential=1.25 + i / 1000,
                first_use=1.0,
                high_w4=3 + i / 200,
                high_w32=2.0,
                low_w4=1.0,
                low_w32=2.0,
            )
            for i, k in enumerate(self.ids)
        ]

    def calc(self, **options):
        flags = dict(validated=True, missing_explained=True, robust=True)
        return co_primary(self.ids, self.rows, **{**flags, **options})

    def test_condition_index(self):
        cells = condition_index()
        self.assertEqual(Counter(r["budget"] for r in cells), {1024: 24, 256: 8, 4096: 12})
        self.assertEqual(sum(r["primary_speed"] for r in cells), 1)
        self.assertEqual(sum(r["interaction_input"] for r in cells), 2)
        self.assertEqual(sum(r["model"] == "w1" for r in cells), 4)

    def test_paired_bca_and_shuffle(self):
        report = self.calc()
        s, d = report["speed"], report["interaction"]
        self.assertTrue(s["recommended"])
        self.assertEqual(d["label"], "positive")
        self.assertAlmostEqual(s["mean_seconds_saved"], 0.2655)
        for rec, fn, transform in ((s, "sequential", np.exp), (d, "high_w4", lambda x: x)):
            logs = np.log([r[fn] for r in self.rows])
            self.assertAlmostEqual(rec["estimate"], transform(logs.mean()))
            for key, level in (("adjusted", 0.975), ("pointwise", 0.95)):
                np.testing.assert_allclose(rec[key], transform(bca_mean(logs, level, 20261213)))
        self.rows.reverse()
        self.assertEqual(report, self.calc())

    def test_distinct_pair_denominators_and_robustness(self):
        self.rows[0]["complete"] = False
        self.rows[1]["low_w4"] = None
        self.rows[2]["high_w32"] = None
        report = self.calc()
        self.assertEqual((report["speed"]["complete"], report["speed"]["pairs"]), (31, 31))
        self.assertTrue(report["speed"]["recommended"])
        self.assertEqual(report["interaction"]["pairs"], 30)
        self.assertEqual(report["interaction"]["label"], "insufficient_evidence")
        for key in ("validated", "missing_explained", "robust"):
            self.assertFalse(self.calc(**{key: False})["speed"]["recommended"])
        self.rows[3]["sequential"] = None
        self.assertFalse(self.calc()["speed"]["recommended"])

    def test_unidentified_and_no_valid_pairs(self):
        for row in self.rows:
            row.update(sequential=2.0, low_w4=None)
        report = self.calc()
        self.assertFalse(report["speed"]["recommended"])
        self.assertIsNone(report["speed"]["adjusted"])
        self.assertIsNone(report["interaction"]["estimate"])
        for row in self.rows:
            row["complete"] = False
        self.assertEqual(self.calc()["speed"]["completeness_lower"], 0.0)

    def test_direction_and_threshold(self):
        for row in self.rows:
            row["sequential"] -= 0.2
            row["low_w4"] = 5.0
        r = self.calc()
        self.assertEqual(r["speed"]["label"], "benefit_not_established")
        self.assertEqual(r["interaction"]["label"], "negative")

    def test_reject_bad_denominators_and_nonfinite_values(self):
        for x in (0, -1.0, True, math.nan, math.inf):
            self.rows[0]["first_use"] = x
            with self.assertRaises(ValueError):
                self.calc()
        self.rows[0] = self.rows[1]
        with self.assertRaises(ValueError):
            self.calc()
        self.rows.pop(0)
        with self.assertRaises(ValueError):
            self.calc()


if __name__ == "__main__":
    unittest.main()
