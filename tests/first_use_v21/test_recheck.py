"""Test receipt validation with an explicitly synthetic, in-memory R fixture."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/first_use_v21"))
import models
import plan
import recheck
import worker


class Inventory(unittest.TestCase):
    def test_campaign_stop_and_archive_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            worker.save(folder / "selection.json", {"selected": {}})
            worker.save(
                folder / "summary.json",
                dict(
                    identity=plan.VERSION,
                    status="stopped_for_review",
                    completed=114,
                    automatic_release=False,
                    formal=0,
                    calibration=0,
                    ode=0,
                    selection_sha256=recheck.sha(folder / "selection.json"),
                ),
            )
            worker.save(folder / "SHA256.json", {p.name: recheck.sha(p) for p in folder.iterdir()})
            self.assertEqual(recheck.verify_manifest(folder)["completed"], 114)
            (folder / "summary.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "SHA256"):
                recheck.verify_manifest(folder)

    def test_exact_114_and_step_transfer(self):
        results = {}
        for t in plan.tuning():
            score = 1.0 / (1 + abs(t["coefficient"] - plan.CANDIDATES[t["kernel"]][2]))
            results[t["id"]] = dict(
                task=t,
                status="completed",
                esjd=score,
                audit=dict(passed=True),
                moved_all_chains=True,
                primary_nonconstant=True,
            )
        locked = plan.select(results)
        for task in plan.checks(locked):
            results[task["id"]] = dict(task=task)
        self.assertEqual(recheck.confirm_plan(results), locked["selected"])
        task["step_size"] *= 1.1
        with self.assertRaisesRegex(ValueError, "step_size"):
            recheck.confirm_plan(results)
        del results[task["id"]]
        with self.assertRaisesRegex(ValueError, "114"):
            recheck.confirm_plan(results)


class Recheck(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / "runs" / "fake-mac-test"
        self.attempt = self.folder / "attempt-001"
        self.work = self.attempt / "work"
        self.rdir = self.work / "r-diagnostics"
        self.rdir.mkdir(parents=True)
        self.inputs = self.root / "inputs" / "g8-1.npz"
        self.inputs.parent.mkdir()
        arrays = models.make_inputs("g8", 1, stream="test")
        np.savez(self.inputs, **arrays)
        task = dict(
            id=self.folder.name,
            model="g8",
            replicate=1,
            device="cpu",
            arm="sequential",
            kernel="rwm",
            step_size=0.75,
            input_sha256=recheck.sha(self.inputs),
        )
        path, events = models.replay("g8", arrays, "rwm", task["step_size"])
        np.savez(self.work / "path.npz", path=path, accept=events)
        diag = dict(
            status=0,
            confirmed=events.size,
            rounds=[],
            iterations=1536,
            tensor_device="cpu",
            tensor_dtype="torch.float64",
        )
        worker.save(self.work / "diagnostics.json", diag)
        values, names = worker.variables("g8", arrays, path[:, 512:])
        for name in ("draws.f64", "draws.f64.roundtrip"):
            (self.rdir / name).write_bytes(values.astype("<f8").tobytes(order="F"))
        worker.save(
            self.rdir / "transport.json",
            dict(fits=[dict(id="joint", input="draws.f64", shape=list(values.shape), names=names)]),
        )
        rows = [
            dict(
                variable=key,
                mean=values[..., j].mean(),
                sd=values[..., j].std(ddof=1),
                rhat=None,
                ess_bulk=None,
                ess_tail=None,
                mcse_mean=None,
            )
            for j, key in enumerate(names)
        ]
        fields = ("mean", "sd", "rhat", "ess_bulk", "ess_tail", "mcse_mean")
        undefined = {k: [r["variable"] for r in rows if r[k] is None] for k in fields}
        worker.save(
            self.rdir / "posterior.json",
            dict(R="fixture", posterior="fixture", results=dict(joint=rows)),
        )
        result = dict(
            task=task,
            status="completed",
            rehearsal=True,
            fallback=False,
            stopping_reason="output_standard_met",
            audit=worker.audit(task, arrays, path, events),
            executor="sequential",
            window=1,
            rounds=1536,
            moved_all_chains=True,
            esjd=float(np.mean(np.diff(path[:, 511:], axis=1) ** 2)),
            primary_nonconstant=True,
            acceptance_rate=events[:, 512:].mean(),
            segments=worker.segment_summary(events, diag, "sequential", 1),
            tape_sha256=worker.tape_hash({k: arrays[k] for k in worker.TAPE}),
            delivery=dict(
                variables=len(names),
                R="fixture",
                posterior="fixture",
                undefined=undefined,
                roundtrip_sha256=recheck.sha(self.rdir / "draws.f64"),
            ),
        )
        worker.save(self.work / "result.json", result)
        files = {
            p.relative_to(self.attempt).as_posix(): recheck.sha(p)
            for p in self.work.rglob("*")
            if p.is_file()
        }
        worker.save(self.attempt / "receipt.json", dict(status="completed", task=task, files=files))

    def test_rehearsal_scope_and_byte_tamper(self):
        report = recheck.verify(self.root, True)
        self.assertTrue(report["passed"], report["errors"])
        self.assertEqual(report["tasks"][0]["audit"]["checked_transitions"], 6144)
        self.assertFalse(recheck.verify(self.root)["passed"])
        (self.rdir / "draws.f64.roundtrip").write_bytes(b"wrong")
        self.assertFalse(recheck.verify(self.root, True)["passed"])
        with self.assertRaisesRegex(ValueError, "R transport"):
            recheck.one(self.work, self.inputs)

    def test_corrupted_random_array_identity(self):
        with self.inputs.open("ab") as out:
            out.write(b"changed")
        with self.assertRaisesRegex(ValueError, "Input SHA-256"):
            recheck.one(self.work, self.inputs)
        result = recheck.read(self.work / "result.json")
        result["task"]["input_sha256"] = recheck.sha(self.inputs)
        result["tape_sha256"] = "invalid"
        (self.work / "result.json").write_text(json.dumps(result))
        with self.assertRaisesRegex(ValueError, "random tape"):
            recheck.one(self.work, self.inputs)

    def test_no_pickle(self):
        np.savez(self.work / "path.npz", path=np.array([None]), accept=np.ones(5, dtype=bool))
        with self.assertRaisesRegex(ValueError, "allow_pickle=False"):
            recheck.one(self.work, self.inputs)

    def test_earlier_interruption_and_duplicate_completion(self):
        self.attempt.rename(self.folder / "attempt-003")
        self.attempt.mkdir()
        second = self.folder / "attempt-002"
        second.mkdir()
        worker.save(second / "receipt.json", dict(status="failed", error="probe"))
        report = recheck.verify(self.root, True)
        self.assertTrue(report["passed"])
        self.assertEqual([e["status"] for e in report["earlier_attempts"]], ["incomplete", "failed"])
        fourth = self.folder / "attempt-004"
        fourth.mkdir()
        worker.save(fourth / "receipt.json", dict(status="completed"))
        report = recheck.verify(self.root, True)
        self.assertFalse(report["passed"])
        self.assertIn("found 2", report["errors"][0]["error"])

    def test_incomplete_no_success(self):
        (self.attempt / "receipt.json").unlink()
        report = recheck.verify(self.root, True)
        self.assertFalse(report["passed"])
        self.assertEqual(report["verified"], 0)

    def test_missing_receipt_asset(self):
        (self.work / "path.npz").unlink()
        result = recheck.verify(self.root, True)
        self.assertFalse(result["passed"])
        self.assertIn("checksum", result["errors"][0]["error"])

    def test_only_explicit_technical_rehearsal_bypasses_windows_outer_receipt(self):
        (self.attempt / "receipt.json").unlink()
        worker.save(self.root / "synthetic-only.json", dict(technical_only=True))
        worker.save(self.root / "summary.json", dict(completed=1))
        task = recheck.read(self.work / "result.json")["task"]
        worker.save(self.attempt / "task.json", task)
        self.assertTrue(recheck.verify(self.root, True)["passed"])
        self.assertFalse(recheck.verify(self.root)["passed"])

    def test_changed_trace_summary_and_esjd(self):
        for key in ("segments", "esjd"):
            result = recheck.read(self.work / "result.json")
            backup = result[key]
            result[key] = 0
            (self.work / "result.json").write_text(json.dumps(result))
            with self.assertRaises(ValueError):
                recheck.one(self.work, self.inputs)
            result[key] = backup
            (self.work / "result.json").write_text(json.dumps(result))


if __name__ == "__main__":
    unittest.main()
