"""Portable tests for the fixed Windows task boundary; simulated receipts are never eligible."""

from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/first_use_v21"))
import phase1 as stage
import plan
import pack_return


def synthetic(task):
    idx = plan.CANDIDATES[task["kernel"]].index(task["coefficient"])
    return dict(
        task=task,
        status="completed",
        rehearsal=False,
        esjd=float(8 - abs(idx - 2)),
        audit=dict(
            passed=True,
            checked_transitions=6144,
            acceptance_mismatches=0,
            rejection_self_transition_mismatches=0,
            max_normalized_error=0.001,
        ),
        fallback=False,
        moved_all_chains=True,
        primary_nonconstant=True,
        acceptance_rate=0.5,
        sample_seconds=1.0,
        session_seconds=2.0,
        end_to_end_seconds=3.0,
        audit_seconds=0.1,
        tape_sha256="simulated",
        segments={},
        rounds=200,
        memory={},
        delivery={"undefined": {}},
    )


def mock_runner(folder, task, inputs, rscript):
    work = folder / "work"
    work.mkdir()
    stage.commit(work / "result.json", synthetic(task))
    np.savez(work / "path.npz", path=np.zeros((4, 5, 1)), accept=np.ones((4, 5), bool))
    return dict(worker_seconds=4.0, exit_code=0, sampled_rss_peak=30, peak_job_commit=48)


class Controls(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.rows = {t["id"]: synthetic(t) for t in plan.tuning()}
        t = plan.tuning()[0]
        self.path = self.root / "input.npz"
        self.path.write_bytes(b"fake for controller only")
        self.task = dict(t, input_sha256=stage.sha(self.path))

    def call(self, runner=mock_runner):
        return stage.resume_or_run(self.root, self.task, self.path, "mock", "binding", runner)

    def test_full_simulated_dispatch_finite_and_cached(self):
        manifest = {}
        (self.root / "inputs").mkdir()
        for t in stage.inventory()["tasks"]:
            name = f"{t['model']}-{t['replicate']}.npz"
            (self.root / "inputs" / name).write_bytes(self.path.read_bytes())
            manifest[name] = self.task["input_sha256"]
        calls = []

        def dispatch(*args):
            calls.append(args[1]["id"])
            return mock_runner(*args)

        out = stage.drive(self.root, "mock", "binding", manifest, dispatch)
        self.assertEqual(calls, [t["id"] for t in stage.inventory()["tasks"]])
        self.assertEqual(out["paired_checks"], 16)
        self.assertFalse(out["automatic_release"])
        self.assertEqual(out["calibration"] + out["formal"] + out["ode"], 0)
        self.assertEqual(stage.drive(self.root, "mock", "binding", manifest, dispatch), out)
        self.assertEqual(len(calls), 114)
        self.assertEqual(len(out["forecast"]["cells"]), 24)
        self.assertIn("Stopped for review", stage.review_text(out))
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "simulated.zip"
            assets = {
                p.relative_to(self.root).as_posix(): stage.sha(p)
                for p in self.root.rglob("*")
                if p.is_file()
            }
            stage.commit(self.root / "SHA256.json", assets)
            self.assertEqual(pack_return.pack(self.root, archive), pack_return.verify(archive))
            with self.assertRaises(ValueError):
                pack_return.pack(self.root, archive)
            self.path.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                pack_return.pack(self.root, Path(temp) / "changed.zip")

    def test_selection_rejects_wrong_step_or_missing_row(self):
        first = self.rows.pop(next(iter(self.rows)))
        with self.assertRaises(ValueError):
            plan.select(self.rows)
        self.rows[first["task"]["id"]] = first
        first["task"]["step_size"] = 100.0
        with self.assertRaises(ValueError):
            plan.select(self.rows)

    def test_stalled_grid_and_monotone_boundary_pause(self):
        for r in self.rows.values():
            r["esjd"] = r["task"]["coefficient"]
        locked = plan.select(self.rows)
        self.assertEqual(len(locked["review"]), 4)
        with self.assertRaises(ValueError):
            plan.checks(locked)
        for r in self.rows.values():
            r["moved_all_chains"] = False
        self.assertEqual(len(plan.select(self.rows)["review"]), 4)

    def test_stalled_single_and_ties(self):
        for r in self.rows.values():
            r["esjd"] = 1.0
        root = plan.select(self.rows)
        self.assertEqual(root["selected"]["gaussian"]["rwm"], 1.0)
        self.rows["t-g128-rwm-1-1"]["primary_nonconstant"] = False
        self.assertEqual(plan.select(self.rows)["selected"]["gaussian"]["rwm"], 1.6)

    def test_no_rehearsal_receipts(self):
        r = synthetic(self.task)
        r["rehearsal"] = True
        with self.assertRaises(ValueError):
            stage.require_valid(self.task, r)

    def test_cooperative_pause(self):
        (self.root / "PAUSE").touch()
        with self.assertRaises(InterruptedError):
            self.call()
        self.assertFalse(list(self.root.rglob("attempt-*")))

    def test_partial_preserved_duplicate_reuse_hash_and_task(self):
        attempt = self.root / "runs" / self.task["id"] / "attempt-001"
        attempt.mkdir(parents=True)
        (attempt / "partial").touch()
        self.assertFalse(self.call()[2])
        self.assertTrue((attempt / "partial").exists())
        self.assertTrue(self.call()[2])
        active = attempt.parent / "attempt-002" / "work" / "path.npz"
        active.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            self.call()

    def test_quarantine(self):
        def broken(*a):
            return dict(exit_code=1)

        with self.assertRaises(RuntimeError):
            self.call(broken)
        with self.assertRaises(RuntimeError):
            self.call()
        self.assertEqual(len(list(self.root.rglob("attempt-*"))), 1)

    def test_immutability(self):
        path = self.root / "file.json"
        stage.commit(path, {"x": 1})
        stage.commit(path, {"x": 1})
        with self.assertRaises(ValueError):
            stage.commit(path, {"x": 2})
        self.assertEqual(stage.read(path), {"x": 1})

    def test_different_arrays_or_paths(self):
        a, b = (self.root / f"{x}.npz" for x in "ab")
        np.savez(a, accept=[True], path=[1.0])
        for accept, path in ((False, 1.0), (True, 2.0)):
            np.savez(b, accept=[accept], path=[path])
            with self.assertRaises(ValueError):
                stage.check_pair(a, b)
        self.path.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.call()

    def test_regenerate_costs_and_stress(self):
        out = subprocess.check_output([sys.executable, "-B", str(stage.DOC / "estimate.py")])
        self.assertEqual(
            out.replace(b"\r\n", b"\n"), (stage.DOC / "TIME.md").read_bytes().replace(b"\r\n", b"\n")
        )
        low = {k: 1.0 for k in stage.estimate.MATCH}
        high = {k: 1000.0 for k in low}
        self.assertGreater(
            stage.estimate.forecast(high)["remaining_hours"]["stress"],
            stage.estimate.forecast(low)["remaining_hours"]["stress"],
        )
        low.pop(next(iter(low)))
        with self.assertRaises(ValueError):
            stage.estimate.forecast(low)

    def test_plan_without_execution_and_platform(self):
        out = json.loads(
            subprocess.check_output([sys.executable, "-B", str(stage.CODE / "phase1.py"), "--plan"])
        )
        self.assertEqual(out, stage.inventory())
        if sys.platform != "win32":
            with self.assertRaises(RuntimeError):
                stage.windows_run(self.root / "never", self.path)
            self.assertFalse((self.root / "never").exists())


if __name__ == "__main__":
    unittest.main()
