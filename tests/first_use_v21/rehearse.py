"""Mac CPU integration on independent synthetic test tapes. No Windows timing output."""

import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CODE = ROOT / "scripts/first_use_v21"
sys.path.insert(0, str(CODE))
from models import make_inputs
from plan import tuning, select, checks


def write(path, x):
    with path.open("x", encoding="utf8") as f:
        json.dump(x, f, indent=2, allow_nan=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--rscript", required=True, type=Path)
    p.add_argument("--jobs", type=int, default=2, choices=(1, 2, 3))
    a = p.parse_args()
    root = a.root.resolve()
    root.mkdir()
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    tasks = tuning()
    (root / "inputs").mkdir()
    (root / "runs").mkdir()
    for m, r in sorted({(t["model"], t["replicate"]) for t in tasks + checks()} | {("wells_proxy", 1)}):
        with (root / "inputs" / f"{m}-{r}.npz").open("xb") as f:
            np.savez(f, **make_inputs(m, r, stream="test"))

    def run(task):
        inputs = root / "inputs" / f"{task['model']}-{task['replicate']}.npz"
        task = dict(task, input_sha256=hashlib.sha256(inputs.read_bytes()).hexdigest())
        folder = root / "runs" / task["id"] / "attempt-001"
        folder.mkdir(parents=True)
        write(folder / "task.json", task)
        args = [
            sys.executable,
            "-B",
            str(CODE / "worker.py"),
            "--task",
            str(folder / "task.json"),
            "--inputs",
            str(inputs),
            "--output",
            str(folder / "work"),
            "--rehearsal",
            "--rscript",
            str(a.rscript),
        ]
        with (folder / "worker.log").open("xb") as stream:
            code = subprocess.call(
                args + ["--started-ns", str(time.perf_counter_ns())],
                stdout=stream,
                stderr=subprocess.STDOUT,
            )
        out = folder / "work/result.json"
        r = json.loads(out.read_text()) if out.exists() else {"status": "crash"}
        print(task["id"], r["status"], code, flush=True)
        return task["id"], r

    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        results = dict(pool.map(run, tasks))
        locked = select(results)
        write(root / "synthetic-only.json", locked)
        extra = [
            dict(
                id=f"test-wells-{k}-{arm}",
                kernel=k,
                arm=arm,
                model="wells_proxy",
                replicate=1,
                step_size=0.5 if k == "rwm" else 0.2,
                device="cpu",
            )
            for k in ("rwm", "mala")
            for arm in ("sequential", "w32", "w64")
        ]
        if not locked["review"]:
            extra += [t for t in checks(locked) if t["device"] == "cpu"]
        results.update(dict(pool.map(run, extra)))
    if any(
        r["status"] != "completed" or not r["rehearsal"] or not r["audit"]["passed"]
        for r in results.values()
    ):
        raise ValueError("Review retained synthetic failures")
    audits = [r["audit"] for r in results.values()]
    summary = dict(
        technical_only=True,
        windows_calls=0,
        formal_calls=0,
        completed=len(audits),
        transitions=sum(x["checked_transitions"] for x in audits),
        max_normalized_error=max(x["max_normalized_error"] for x in audits),
        acceptance_mismatches=sum(x["acceptance_mismatches"] for x in audits),
        self_transition_mismatches=sum(x["rejection_self_transition_mismatches"] for x in audits),
        grid_review=locked["review"],
    )
    write(root / "summary.json", summary)
    print(summary)


if __name__ == "__main__":
    main()
