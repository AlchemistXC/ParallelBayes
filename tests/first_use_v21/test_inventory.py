"""Denominator, pairing and embargo checks for the planning-only Windows grid."""

from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.first_use_v21 import inventory, plan


class Inventory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = inventory.inventory()
        cls.rows = cls.manifest["tasks"]
        cls.formal = [t for t in cls.rows if t["category"] == "formal"]

    def test_full_plan_and_first_stage(self):
        self.assertIs(self.manifest["execution_authorized"], False)
        self.assertEqual(len(self.rows), 10570)
        self.assertEqual(len({t["id"] for t in self.rows}), 10570)
        self.assertEqual(self.manifest["four_chain_calls"], 10354)
        self.assertEqual(
            Counter(t["phase"] for t in self.rows),
            {
                "tune": 90,
                "early": 24,
                "fit": 144,
                "calibrate": 1512,
                "fit_side": 216,
                "tune_wells": 30,
                "check": 352,
                "nuts_check": 2,
                "cold": 24,
                "warm": 24,
                "profile": 24,
                "formal": 8128,
            },
        )
        expected = plan.tuning() + plan.checks()
        self.assertEqual(len(expected), 114)
        for t, a in zip(expected, self.rows[:114]):
            self.assertEqual(t, {k: a[k] for k in t})
        self.assertTrue(all(t["phase"] not in {"tune", "early"} for t in self.rows[114:]))

    def test_qualification_counts_and_shared_inputs(self):
        checks = [t for t in self.rows if t["category"] == "qualification"]
        self.assertEqual(len(checks), 378)
        self.assertEqual(sum(t["model"] == "wells_check" for t in checks), 64)
        self.assertEqual(sum(t["phase"] == "check" and t["model"] != "wells_check" for t in checks), 288)
        for model, device, kernel in product(plan.CHECKS, inventory.DEVICES, inventory.KERNELS):
            block = [
                t
                for t in checks
                if (t["model"], t["replicate"], t["device"], t["kernel"], t["budget"])
                == (model, 1, device, kernel, 1024)
            ]
            self.assertCountEqual([t["arm"] for t in block], inventory.MAIN)
            self.assertEqual(len({t["mh_tape"] for t in block}), 1)
            self.assertEqual(sum(t["phase"] == "early" for t in block), 3)

    def test_calibration_has_all_five_counterfactuals(self):
        groups = defaultdict(list)
        for t in self.rows:
            if t["phase"] == "calibrate":
                groups[t["model"], t["device"], t["kernel"], t["replicate"]].append(t)
            else:
                self.assertFalse(t["forced_preprobe"])
        self.assertEqual(len(groups), 216)
        for block in groups.values():
            self.assertCountEqual(
                [t["arm"] for t in block], ("probe_only", "sequential", *inventory.WINDOWS)
            )
            self.assertEqual(sum(t["forced_preprobe"] for t in block), 5)
            self.assertEqual(len({t["probe_tape"] for t in block if t["probe_tape"]}), 1)
            self.assertIsNone(next(t["mh_tape"] for t in block if t["arm"] == "probe_only"))

    def test_formal_blocks_and_budget_prefixes(self):
        self.assertEqual(sum(t["arm"] == "first_use" for t in self.formal), 1408)
        self.assertEqual(sum(t["model"] == "w1" for t in self.formal), 1024)
        self.assertEqual(sum(t["kernel"] == "nuts" for t in self.formal), 64)
        self.assertEqual(len({t["initial_group"] for t in self.formal}), 3 * 32)
        early = self.formal[:193]
        self.assertEqual({(t["budget"], t["replicate"]) for t in early}, {(1024, 1)})
        self.assertEqual(self.formal[193]["replicate"], 2)
        cells = defaultdict(list)
        for t in self.formal:
            if t["kernel"] == "nuts":
                self.assertIsNone(t["mh_tape"])
                self.assertTrue(t["nuts_stream"])
            else:
                self.assertEqual(t["mh_prefix"], t["budget"] + 512)
                cells[t["model"], t["budget"], t["device"], t["kernel"]].append(t)
        self.assertEqual(len(cells), 44)
        for (_, n, _, _), block in cells.items():
            arms = inventory.MAIN if n == 1024 else inventory.SIDE
            self.assertCountEqual(
                [(t["replicate"], t["arm"]) for t in block], product(range(1, 33), arms)
            )
        for i in range(1, 33):
            shared = [t for t in self.formal if t["model"].startswith("g32_") and t["replicate"] == i]
            self.assertEqual(len({t["mh_tape"] for t in shared}), 1)
            self.assertEqual(len({t["probe_tape"] for t in shared if t["probe_tape"]}), 1)
            self.assertEqual({t["size"] for t in shared}, {256, 2048, 16384, 65536})

    def test_role_separation_and_technical_pairs(self):
        groups = defaultdict(set)
        for t in self.rows:
            groups[t["initial_group"]].add(t["category"])
        self.assertTrue(all(len(v) == 1 for v in groups.values()))
        technical = [t for t in self.rows if t["category"] == "technical"]
        self.assertEqual(len({t["mh_tape"] for t in technical}), 6)
        self.assertEqual(Counter(t["backend"] for t in technical), {"eager": 36, "inductor": 36})

    def test_repeatable_bytes_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            first, second = Path(folder) / "first", Path(folder) / "second"
            one, two = inventory.write(first), inventory.write(second)
            self.assertEqual(one, two)
            self.assertEqual(sha256(first.read_bytes()).hexdigest(), two["sha256"])
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with self.assertRaises(FileExistsError):
                inventory.write(first)


if __name__ == "__main__":
    unittest.main()
