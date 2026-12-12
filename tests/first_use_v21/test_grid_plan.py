"""Artificial scores only. No generated main inputs, sampler calls or qualification files."""

import json
import math
import sys
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/first_use_v21"))
import grid_plan as gp
import plan


def fixture(task):
    c = task["coefficient"]
    family = "gaussian" if task["model"] in ("g8", "g128") else "logistic"
    target = {"gaussian": {"rwm": 2.4, "mala": 1.4}, "logistic": {"rwm": 4.0, "mala": 1.4}}
    pair = f"{task['model']}-{task['replicate']}"
    return {
        "task": {**task, "input_sha256": "input-" + pair},
        "tape_sha256": "tape-" + pair,
        "status": "completed",
        "fallback": False,
        "rehearsal": False,
        "audit": {"passed": True},
        "moved_all_chains": True,
        "primary_nonconstant": True,
        "esjd": 6 - abs(c - target[family][task["kernel"]]),
    }


class GridCheck(unittest.TestCase):
    def setUp(self):
        self.old = {t["id"]: fixture(t) for t in plan.tuning()}
        self.added = {t["id"]: fixture(t) for t in gp.extra()}

    def score(self, c, value):
        for r in self.added.values():
            if r["task"]["coefficient"] == c:
                r["esjd"] = value

    def decide(self):
        return gp.select(self.old, self.added)

    def test_scope_and_rotation(self):
        p = gp.inventory()
        self.assertEqual(p["identity"], "prospective-first-use-v2.1/logistic-rwm-grid-01")
        self.assertEqual(
            (p["original_tuning"], p["additional_tuning"], p["early_qualification"]), (90, 9, 24)
        )
        self.assertEqual((p["total_new"], p["total"]), (33, 123))
        self.assertEqual(p["formal"] + p["ode"] + p["calibration"], 0)
        self.assertIs(p["automatic_release"], False)
        self.assertEqual(p["tasks"], gp.extra() + plan.checks())
        self.assertEqual(len(set(self.old) | {t["id"] for t in p["tasks"]}), 123)
        self.assertEqual(len(p["tasks"]), 33)
        for i, expected in enumerate(((3.6, 4.4, 4.8), (4.4, 4.8, 3.6), (4.8, 3.6, 4.4)), 1):
            block = [t for t in gp.extra() if t["replicate"] == i]
            self.assertEqual(tuple(t["coefficient"] for t in block), expected)
            for t in block:
                self.assertTrue(t["id"].startswith("x-"))
                self.assertEqual(
                    (t["model"], t["kernel"], t["device"], t["arm"]),
                    ("logistic", "rwm", "cpu", "sequential"),
                )
                self.assertAlmostEqual(t["step_size"], t["coefficient"] / math.sqrt(130))
        self.assertTrue(all("step_size" not in t for t in p["tasks"][9:]))

    def test_original_boundary_reproduced_and_unmodified(self):
        before = deepcopy((self.old, self.added))
        original = plan.select(self.old)
        lock = self.decide()
        self.assertEqual(before, (self.old, self.added))
        self.assertEqual(original["review"], ["logistic/rwm: examine grid boundary"])
        self.assertEqual(lock["version"], gp.VERSION)
        self.assertEqual(lock["review"], [])
        self.assertEqual(lock["selected"], original["selected"])
        self.assertEqual(lock["grid"]["gaussian"], original["grid"]["gaussian"])
        self.assertEqual(lock["grid"]["logistic"]["mala"], original["grid"]["logistic"]["mala"])
        self.assertEqual(
            [r["coefficient"] for r in lock["grid"]["logistic"]["rwm"]],
            [1.0, 1.6, 2.4, 3.2, 3.6, 4.0, 4.4, 4.8],
        )
        self.assertEqual(gp.checks(lock), plan.checks({**original, "review": []}))
        with self.assertRaises(ValueError):
            gp.checks(original)

    def test_mean_tie_and_qualification_transfer(self):
        # New scores 3, 7 and 8 give the old maximum 6. Prefer the smaller coefficient.
        for r in self.added.values():
            r["sample_seconds"] = 10**6
            r["acceptance_rate"] = 0.01
            if r["task"]["coefficient"] == 3.6:
                r["esjd"] = [3.0, 7.0, 8.0][r["task"]["replicate"] - 1]
        lock = self.decide()
        self.assertEqual(lock["selected"]["logistic"]["rwm"], 3.6)
        self.score(4.4, 7.0)
        lock = self.decide()
        self.assertEqual(lock["selected"]["logistic"]["rwm"], 4.4)
        checks = gp.checks(json.loads(json.dumps(lock)))
        self.assertEqual([r["id"] for r in checks], [r["id"] for r in plan.checks()])
        self.assertEqual(sum(r["coefficient"] == 4.4 for r in checks), 6)
        for r in checks:
            expected = (
                {"rwm": 2.4, "mala": 1.4} if r["model"] == "g64" else {"rwm": 4.4, "mala": 1.4}
            )[r["kernel"]]
            self.assertEqual(r["coefficient"], expected)
            self.assertEqual(r["step_size"], plan.step(r["model"], r["kernel"], expected))

    def test_unbracketed_even_when_nonmonotone(self):
        self.score(4.4, 0.1)
        self.score(4.8, 7.0)
        lock = self.decide()
        self.assertEqual(lock["selected"]["logistic"]["rwm"], 4.8)
        self.assertTrue(lock["review"])
        with self.assertRaises(ValueError):
            gp.checks(lock)
        lock["review"].clear()
        with self.assertRaises(ValueError):
            gp.checks(lock)

    def test_stalled_arms_block_only_when_no_bracket_remains(self):
        self.score(4.4, 8.0)
        self.added["x-logistic-rwm-2-2"]["moved_all_chains"] = False
        lock = self.decide()
        self.assertEqual(lock["selected"]["logistic"]["rwm"], 4.0)
        self.assertEqual(lock["review"], [])
        self.assertEqual(lock["grid"]["logistic"]["rwm"][-2]["stalled"], ["x-logistic-rwm-2-2"])
        self.added["x-logistic-rwm-3-3"]["primary_nonconstant"] = False
        lock = self.decide()
        self.assertTrue(lock["review"])
        with self.assertRaises(ValueError):
            gp.checks(lock)

    def test_tampering_cannot_release_qualification(self):
        for field, value in (("gaussian", 2.5), ("logistic", 3.6)):
            lock = self.decide()
            lock["selected"][field]["rwm"] = value
            with self.assertRaises(ValueError):
                gp.checks(lock)
        lock = self.decide()
        lock["grid"]["logistic"]["rwm"][0]["score"] = 100.0
        with self.assertRaises(ValueError):
            gp.checks(lock)

    def test_original_review_must_match_report(self):
        for name in ["t-g8-rwm-1-1", "t-logistic-rwm-1-1", "t-logistic-mala-1-1"]:
            old = deepcopy(self.old)
            old[name]["esjd"] = 100.0
            with self.assertRaises(ValueError):
                gp.select(old, self.added)
        self.old.pop("t-g8-rwm-1-1")
        with self.assertRaises(ValueError):
            self.decide()

    def test_guards(self):
        for field, value in [
            ("esjd", float("inf")),
            ("esjd", -1.0),
            ("status", "failed"),
            ("audit", {"passed": False}),
            ("fallback", True),
            ("rehearsal", True),
            ("tape_sha256", "bad"),
        ]:
            added = deepcopy(self.added)
            added["x-logistic-rwm-1-1"][field] = value
            with self.assertRaises(ValueError, msg=field):
                gp.select(self.old, added)
        for field, value in [
            ("input_sha256", "bad"),
            ("arm", "w32"),
            ("step_size", 0.01),
            ("replicate", 2),
            ("device", "cuda"),
            ("coefficient", 4.0),
        ]:
            added = deepcopy(self.added)
            added["x-logistic-rwm-1-1"]["task"][field] = value
            with self.assertRaises(ValueError, msg=field):
                gp.select(self.old, added)
        self.added.pop("x-logistic-rwm-2-2")
        with self.assertRaises(ValueError):
            self.decide()

    def test_replication_cannot_pool_inputs(self):
        for r in [*self.old.values(), *self.added.values()]:
            r["tape_sha256"] = "same"
        with self.assertRaises(ValueError):
            self.decide()

    def test_cross_host_step_tolerance(self):
        task = self.old["t-g128-mala-1-1"]["task"]
        old_step = task["step_size"]
        task["step_size"] = math.nextafter(old_step, 0.0)
        self.assertEqual(self.decide()["review"], [])
        self.assertNotEqual(task["step_size"], old_step)
        task["step_size"] = old_step * 1.0001
        with self.assertRaises(ValueError):
            self.decide()


if __name__ == "__main__":
    unittest.main()
