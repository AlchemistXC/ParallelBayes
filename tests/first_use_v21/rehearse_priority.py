"""CPU-only Mac fixtures. Never accepts a production task, seed or input file."""

import argparse
import json
import sys
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/first_use_v21"))
import phase1 as stage
import priority_plan as pp
import recheck
import worker

import models


def exercise(root, rscript, *, middle=False):
    root.mkdir()
    inputs = root / "inputs"
    inputs.mkdir()

    # Full-length CPU fixtures at G16. G64 keeps all 65,536 likelihood rows, but
    # exercises 64 transitions in an isolated test process. No wall-clock inference.
    def group(model, rep):
        file = inputs / f"{model}-{rep}.npz"
        full = models.make_inputs(model, rep, stream="test", priority=True)
        h = 1.4 / int(model[1:]) ** (1 / 3)
        models.replay(model, full, "mala", h)
        arrays = full.copy()
        if model == "g64":
            for n in worker.TAPE:
                arrays[n] = arrays[n][:, :64]
        np.savez(file, **arrays)
        samples = {}
        checks = []
        assignments = pp.tasks()
        if middle:
            import middle_plan

            # Only test-stream CPU workers. A fresh NumPy sequential reference
            # is used even for G64 input 1, whose original baseline is archived.
            path, accept = models.replay(model, arrays, "mala", h)
            samples["sequential"] = root / f"{model}-{rep}-reference.npz"
            np.savez(samples["sequential"], path=path, accept=accept)
            assignments = middle_plan.tasks()
        for base in assignments:
            if (base["model"], base["replicate"], base["device"]) != (model, rep, "cpu"):
                continue
            task = {**base, "input_sha256": stage.sha(file)}
            folder = root / task["id"]
            folder.mkdir()
            stage.commit(folder / "task.json", task)
            target = folder / "work"
            target.mkdir()
            result = {}
            args = SimpleNamespace(
                task=folder / "task.json",
                rehearsal=True,
                inputs=file,
                output=target,
                rscript=rscript,
                started_ns=None,
            )
            worker.execute(args, result)
            worker.save(target / "result.json", result)
            rec = recheck.one(target, inputs, rscript=rscript)
            if not rec["passed"] or not rec["rehearsal"] or not rec["fresh_r"]:
                raise ValueError("Rehearsal replay failed")
            checks.append(rec)
            samples[task["arm"]] = target / "path.npz"
            print(task["id"], rec["audit"]["checked_transitions"], flush=True)
        for name, path in samples.items():
            if name != "sequential" and "sequential" in samples:
                stage.check_pair(samples["sequential"], path)
        return checks

    # Isolated from the Windows launcher. Set torch threading only once per process.
    worker.torch.set_num_threads(1)
    worker.torch.set_num_interop_threads(1)
    from unittest.mock import patch

    with patch.object(worker.torch, "set_num_interop_threads"):
        records = group("g16", 1) + group("g16", 2)
        with (
            patch.object(worker, "DISCARD", 16),
            patch.object(worker, "RETAIN", 48),
            patch.object(worker, "segment_summary", partial(worker.segment_summary, discard=16)),
        ):
            records += group("g64", 1) + group("g64", 2)
    if len(records) != (8 if middle else 13):
        raise ValueError("Wrong fixture denominator")
    report = {
        "fixtures": len(records),
        "production_calls": 0,
        "paired": 8 if middle else 9,
        "full_g16": 4 if middle else 8,
        "short_g64": 4 if middle else 5,
        "records": records,
    }
    stage.commit(root / "rehearsal.json", report)
    print(json.dumps({k: v for k, v in report.items() if k != "records"}))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    p.add_argument("--rscript", required=True, type=Path)
    p.add_argument("--middle", action="store_true")
    a = p.parse_args()
    exercise(a.destination, a.rscript, middle=a.middle)
