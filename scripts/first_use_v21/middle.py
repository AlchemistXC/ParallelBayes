"""W8/W16 only. Both sealed source trees remain read-only."""

import argparse
import json
import os
import shutil
import uuid
from pathlib import Path

import grid_continue
import grid_snapshot
import middle_plan as plan
import phase1 as stage
import priority
import stage1_review as ledger

PRIOR_WORKER = "b95d57ac9435692e5027a84b8a0e01d81262a72324cde59945e7c2e672adf326"
PRIOR_SUMMARY = "f0706238ac2a6dad0b4ad94a9f185e56d8ddf31bccfbc1bcccdbb98f5e4f59c5"


class Middle:
    plan = plan
    price_file = stage.DOC / plan.PRICE_NAME

    @property
    def counts(self):
        return {
            "completed": 16,
            "reused_for_pairing": 8,
            "new_pairs": 16,
            "pairs_including_prior": 40,
            "completed_total": 165,
            "remaining": 10414,
            "pending_qualifications": 312,
            "priority_manifest": plan.PRIOR_SEAL,
        }

    def __init__(self, previous):
        self.previous = previous

    def evidence(self, source):
        grid_snapshot.disjoint(source, self.previous)
        grid_continue.check_stop(self.previous, source)
        first = priority.prior_evidence(source)
        if (
            stage.sha(self.previous / "SHA256.json") != plan.PRIOR_SEAL
            or stage.sha(self.previous / "summary.json") != PRIOR_SUMMARY
        ):
            raise ValueError("Expected the sealed priority26 evidence from 7d13b7b")
        old = priority.verify_tree(self.previous)
        if (
            old["commit"] != plan.PRIOR_COMMIT
            or old["incomplete_attempts"]
            or old != priority.collect(self.previous, source)
            or old["remaining"] != 10430
        ):
            raise ValueError("Previous matrix or task ledger changed")
        return first, old

    def check_environment(self, fresh):
        old = stage.read(self.previous / "identity.json")["preflight"]
        code = "scripts/first_use_v21/worker.py"
        if old["source"][code] != PRIOR_WORKER or fresh["source"][code] != stage.sha(stage.ROOT / code):
            raise ValueError("Unexpected worker version")
        patched = {**old, "source": {**old["source"], code: fresh["source"][code]}}
        grid_snapshot.bind_environment(patched, fresh, expected_commit=plan.PRIOR_COMMIT)

    @staticmethod
    def predictions(evidence):
        first, old = evidence
        measured = {tuple(r["cell"]): r["measured_seconds"] for r in first["forecast"]["cells"]}
        rows = [r for r in ledger.remaining(measured) if not ledger.gate26(r)]
        subset = [
            r
            for r in rows
            if r["phase"] == "check"
            and r["model"] in ("g16", "g64")
            and r["budget"] == 1024
            and r["kernel"] == "mala"
            and r["arm"] in ("w8", "w16")
        ]
        if len(subset) != 16 or {x["id"] for x in subset} != {x["id"] for x in plan.tasks()}:
            raise ValueError("Middle-window IDs differ from full v2.1 ledger")
        quotes = {}
        for r in subset:
            d = r["dimension"]
            quotes[r["id"]] = {
                "base_seconds": round(3600 * r["base"], 6),
                "stress_seconds": round(3600 * r["stress"], 6),
                "attempt_bytes": 4 * 1536 * (8 * d + 1) + 506 + 2 * 4 * 1024 * 8 * (d + 3) + 256 * 1024,
            }
        rest = ledger.totals([r for r in rows if r["id"] not in quotes])
        if rest["calls"] != 10414 or rest["categories"] != {
            "development": 1902,
            "qualification": 312,
            "technical": 72,
            "formal": 8128,
        }:
            raise ValueError("Remaining scope changed")
        return {
            "quotes": quotes,
            "remaining_base_hours": round(rest["base"], 8),
            "remaining_stress_hours": round(rest["stress"], 8),
            "paid_prior_seconds": old["cumulative_known_seconds"],
            "budget_hours": plan.BUDGET_HOURS,
            "prior_summary": PRIOR_SUMMARY,
            "basis": "original full ledger, no W4 discounts",
        }

    def inputs(self, root, source, *, write):
        """Copy all four original NPZ files. Never regenerate a missing input."""
        expected = stage.read(self.previous / "inputs.json")
        if set(expected) != {f"{m}-{i}.npz" for m in ("g16", "g64") for i in (1, 2)}:
            raise ValueError("Expected the four prior inputs")
        target = root / "inputs"
        create = write and not (root / "inputs.json").exists() and not (root / "runs").exists()
        if create:
            target.mkdir(exist_ok=True)
        for name, digest in expected.items():
            src = self.previous / "inputs" / name
            dst = target / name
            if stage.sha(src) != digest:
                raise ValueError("Prior input changed")
            if create and not dst.exists():
                temp = target / (uuid.uuid4().hex + ".tmp")
                with src.open("rb") as srcfile, temp.open("xb") as out:
                    shutil.copyfileobj(srcfile, out)
                    out.flush()
                    os.fsync(out.fileno())
                temp.replace(dst)
            if not dst.is_file() or stage.sha(dst) != digest:
                raise ValueError("Missing or changed middle-window input")
        if set(grid_snapshot.files(target)) != set(expected):
            raise ValueError("Unexpected input tree")
        if write:
            stage.commit(root / "inputs.json", expected)
        if stage.read(root / "inputs.json") != expected:
            raise ValueError("Changed middle-window input manifest")
        return expected

    def references(self, source):
        groups = {
            k: {"sequential": v["sequential"]} for k, v in priority.groups_from_prior(source).items()
        }
        for row in stage.read(self.previous / "summary.json")["records"]:
            if not row["id"].endswith("-sequential"):
                continue
            work = self.previous / "runs" / row["id"] / row["attempt"] / "work"
            result = stage.read(work / "result.json")
            task = result["task"]
            stage.require_valid(task, result)
            if task["id"] != row["id"] or task["arm"] != "sequential" or task["kernel"] != "mala":
                raise ValueError("Invalid archived sequential reference")
            key = (task["model"], task["replicate"], task["device"])
            if key in groups:
                raise ValueError("Duplicate archived baseline")
            groups[key] = {
                "sequential": (
                    task["input_sha256"],
                    result["tape_sha256"],
                    task["step_size"],
                    work / "path.npz",
                )
            }
        if set(groups) != {(t["model"], t["replicate"], t["device"]) for t in plan.tasks()}:
            raise ValueError("Expected eight sequential references")
        return groups

    @staticmethod
    def compare(group, arm):
        seq = group["sequential"]
        candidate = group[arm]
        if arm not in plan.WINDOWS or candidate[:3] != seq[:3]:
            raise ValueError("Input, tape or step differs from sequential reference")
        stage.check_pair(seq[3], candidate[3])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    for action in ("plan", "run", "recheck"):
        mode.add_argument("--" + action, action="store_true")
    mode.add_argument("--verify-zip", type=Path)
    for name in ("source", "previous", "output", "rscript", "report"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    if args.plan:
        q = stage.read(Middle.price_file)
        if set(q["quotes"]) != {t["id"] for t in plan.tasks()} or q["prior_summary"] != PRIOR_SUMMARY:
            parser.error("Invalid middle-window quotes")
        print(json.dumps({**plan.inventory(), "predictions": q}, indent=2, allow_nan=False))
        return
    if args.verify_zip:
        print(json.dumps(priority.verify_zip(args.verify_zip, args.output, plan=plan)))
        return
    if not all((args.source, args.previous, args.output, args.rscript)) or not args.rscript.is_file():
        parser.error("Need both source trees, output and a trusted Rscript")
    campaign = Middle(args.previous)
    if args.recheck:
        if not args.report:
            parser.error("Provide an external report path")
        grid_snapshot.disjoint(args.source, args.previous, args.output, args.report)
        result = priority.replay(args.output, args.source, args.rscript.resolve(), campaign=campaign)
        stage.commit(args.report, result)
        print(json.dumps({k: v for k, v in result.items() if k != "tasks"}))
        return
    try:
        priority.native(args.output, args.source, args.rscript.resolve(), campaign=campaign)
    except InterruptedError as exc:
        print(f"PAUSED: {exc}")
        raise SystemExit(3) from None


if __name__ == "__main__":
    main()
