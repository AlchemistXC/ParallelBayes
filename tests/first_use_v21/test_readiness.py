"""The public reference projection is auditable without the private Mac input archive."""

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.first_use_v21.mac_readiness import WELLS_REFERENCE, save, verify_intervals


class Readiness(unittest.TestCase):
    def test_all_seven_references(self):
        report = verify_intervals()
        self.assertEqual(
            report["functions"],
            [
                "alpha",
                "beta",
                "alpha_squared",
                "beta_squared",
                "p_switch_0m",
                "p_switch_100m",
                "beta_positive",
            ],
        )
        self.assertEqual(
            report["target_id"], "1fbe37b8e300f91afb72f1e22faeced36ad153ea5fdf88c008f78ced541ee0cc"
        )

    def test_tampering_detected(self):
        with tempfile.TemporaryDirectory() as name:
            fresh = Path(name) / "reference"
            for path in ("report/reference-intervals.csv", "audit/audit.json", "source/SUMMARY.json"):
                changed = fresh / path
                with self.subTest(path=path):
                    changed.parent.mkdir(parents=True, exist_ok=True)
                    for part in ("source", "audit", "report"):
                        shutil.copytree(WELLS_REFERENCE / part, fresh / part, dirs_exist_ok=True)
                    changed.write_bytes(changed.read_bytes() + b" ")
                    with self.assertRaisesRegex(ValueError, "Digest mismatch"):
                        verify_intervals(fresh)

    def test_report_never_overwrites(self):
        with tempfile.TemporaryDirectory() as name:
            target = Path(name) / "receipt.json"
            save(target, {"original": True})
            with self.assertRaises(FileExistsError):
                save(target, {})
            self.assertEqual(json.loads(target.read_text()), {"original": True})


if __name__ == "__main__":
    unittest.main()
