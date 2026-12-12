"""Native Windows phase 1. Two finite blocks, no calibration or formal dispatcher."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import uuid

from plan import VERSION, tuning, checks, select

CODE = Path(__file__).resolve().parent
ROOT = CODE.parents[1]
DOC = ROOT / "docs/prospective-first-use-v2.1"
sys.path.insert(0, str(DOC))
import estimate

GIB = 1 << 30


def sha(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for data in iter(lambda: f.read(1 << 20), b""):
            h.update(data)
    return h.hexdigest()


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def commit(path, data):
    """Either verify an existing, immutable record or publish a flushed marker."""
    if path.exists():
        if read(path) != data:
            raise ValueError(f"Identity or receipt mismatch: {path.name}")
        return
    tmp = path.with_suffix("." + uuid.uuid4().hex + ".tmp")
    with tmp.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def inventory():
    tasks = tuning() + checks()
    if len(tasks) != 114 or len({t["id"] for t in tasks}) != 114:
        raise ValueError("Inventory must contain 90+24 unique tasks")
    return dict(
        identity=VERSION,
        tuning=90,
        early_qualification=24,
        total=114,
        tasks=tasks,
        calibration=0,
        formal=0,
        ode=0,
        automatic_release=False,
    )


def windows_host():
    return (
        sys.platform == "win32"
        and sys.maxsize > 2**32
        and platform.machine().upper() in ("AMD64", "X86_64")
        and sys.getwindowsversion().build >= 22000
    )


def capture(*args):
    return subprocess.check_output(args, cwd=ROOT, encoding="utf-8", errors="replace").strip()


def preflight(rscript):
    if not windows_host() or sys.version_info[:2] != (3, 12):
        raise RuntimeError("Use native Windows 11 x64 Python 3.12")
    if not rscript.is_file():
        raise FileNotFoundError(rscript)
    if capture("git", "status", "--porcelain", "--untracked-files=all"):
        raise RuntimeError("Start from the clean v2.1 checkout")
    import winreg
    import psutil

    with winreg.OpenKey(
        winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
    ) as key:
        cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    if "9800X3D" not in cpu.upper():
        raise RuntimeError(f"Unexpected CPU: {cpu}")
    # No live CUDA context while wall-clock tasks run. Check on a distinct process.
    probe = """
import torch, numpy, scipy, psutil, json
assert torch.cuda.is_available() and torch.cuda.device_count() == 1
gpu=torch.cuda.get_device_properties(0)
x=torch.tensor([2.,3.],device='cuda',dtype=torch.float64)
if float(x@x)!=13.: raise ValueError("CUDA arithmetic")
torch.cuda.synchronize()
print(json.dumps(dict(torch=torch.__version__,numpy=numpy.__version__,scipy=scipy.__version__,
 psutil=psutil.__version__, cuda=torch.version.cuda,gpu=gpu.name,vram=gpu.total_memory)))
"""
    dep = json.loads(capture(sys.executable, "-B", "-c", probe))
    if "RTX 5080" not in dep["gpu"] or not dep["cuda"]:
        raise RuntimeError("Native RTX 5080 CUDA required")
    driver = capture("nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader")
    r = capture(
        rscript,
        "--vanilla",
        "-e",
        "cat(R.version.string,as.character(packageVersion('posterior')),as.character(packageVersion('jsonlite')))",
    )
    files = [CODE / f for f in ("plan.py", "models.py", "phase1.py", "worker.py")]
    files.extend(
        [
            DOC / "DECISIONS.md",
            DOC / "estimate.py",
            ROOT / "scripts/windows/job_objects.py",
            ROOT / "scripts/completion/posterior_diagnostics.R",
            ROOT / "docs/prospective-first-use-v2/estimate.py",
            estimate.WELLS,
        ]
    )
    files.extend(sorted((ROOT / "r-package/inst/python/parallelbayes").rglob("*.py")))
    return dict(
        commit=capture("git", "rev-parse", "HEAD"),
        identity=VERSION,
        python=sys.version,
        platform=platform.platform(),
        executable=sys.executable,
        cpu=cpu,
        driver=driver,
        packages=dep,
        rscript=str(rscript),
        r=r,
        ram=psutil.virtual_memory().total,
        source={f.relative_to(ROOT).as_posix(): sha(f) for f in files},
        plan_sha256=digest(inventory()),
    )


@contextmanager
def exclusive(root):
    """Kernel unlocks the byte on interruption. A stale marker never grants access."""
    import msvcrt

    root.mkdir(exist_ok=True, parents=True)
    with (root / ".writer").open("a+b") as f:
        if not f.tell():
            f.write(b"0")
            f.flush()
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def prepare_inputs(root):
    import numpy as np
    from models import make_inputs

    folder = root / "inputs"
    folder.mkdir(exist_ok=True)
    manifest = {}
    for model, rep in sorted({(t["model"], t["replicate"]) for t in inventory()["tasks"]}):
        path = folder / f"{model}-{rep}.npz"
        arrays = make_inputs(model, rep)
        if not path.exists():
            if (root / "inputs.json").exists() or (root / "runs").exists():
                raise ValueError("Missing sealed input: " + path.name)
            temp = folder / (uuid.uuid4().hex + ".tmp")
            with temp.open("xb") as f:
                np.savez(f, **arrays)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, path)
        with np.load(path, allow_pickle=False) as saved:
            if set(saved.files) != set(arrays) or any(
                (saved[k].shape, saved[k].dtype, saved[k].tobytes()) != (v.shape, v.dtype, v.tobytes())
                for k, v in arrays.items()
            ):
                raise ValueError("Stored input array differs: " + path.name)
        manifest[path.name] = sha(path)
    commit(root / "inputs.json", manifest)
    return manifest


def hashes(attempt):
    return {
        p.relative_to(attempt).as_posix(): sha(p)
        for p in sorted(attempt.rglob("*"))
        if p.is_file() and p != attempt / "receipt.json"
    }


def require_valid(task, result):
    if (
        result["task"] != task
        or result["status"] != "completed"
        or result["rehearsal"] is not False
        or result["fallback"]
        or result["audit"]["passed"] is not True
        or result["audit"]["checked_transitions"] != 6144
        or result["audit"]["acceptance_mismatches"]
        or result["audit"]["rejection_self_transition_mismatches"]
        or not 0 <= result["audit"]["max_normalized_error"] <= 1
        or not 0 < result["sample_seconds"] <= result["session_seconds"] <= result["end_to_end_seconds"]
        or not math.isfinite(result["end_to_end_seconds"])
    ):
        raise ValueError("Invalid worker result " + task["id"])


def launch(attempt, task, inputs, rscript):
    """Launch a suspended member of a new kill-on-close job, then wait without a time limit."""
    sys.path.insert(0, str(ROOT / "scripts/windows"))
    from job_objects import Job
    import psutil

    name = "Local\\ParallelBayes-v21-" + uuid.uuid4().hex
    limit = min(16 * GIB, int(psutil.virtual_memory().total * 0.6))
    command = [
        sys.executable,
        "-B",
        str(CODE / "worker.py"),
        "--task",
        str(attempt / "task.json"),
        "--inputs",
        str(inputs),
        "--rscript",
        str(rscript),
        "--output",
        str(attempt / "work"),
    ]
    commit(attempt / "launch.json", dict(job=name, command=command, commit_limit_bytes=limit))
    with (
        Job(name, commit_limit_bytes=limit) as job,
        (attempt / "stdout.log").open("xb") as out,
        (attempt / "stderr.log").open("xb") as err,
    ):
        t = time.perf_counter_ns()
        pid = job.launch_suspended(command + ["--started-ns", str(t)], ROOT, out, err)
        job.resume()
        peak = 0
        while job.poll() is None:
            stats = job.observe()
            peak = max(peak, stats["sampled_rss_bytes"])
            if psutil.virtual_memory().available < 2 * GIB or shutil.disk_usage(attempt).free < 2 * GIB:
                job.terminate()
                raise MemoryError("Low host memory or working disk guard")
            time.sleep(0.2)
        seconds = (time.perf_counter_ns() - t) / 1e9
        stats = job.observe()
        return dict(
            exit_code=job.poll(),
            worker_seconds=seconds,
            job=name,
            pid=pid,
            started_ns=t,
            sampled_rss_peak=peak,
            peak_job_commit=stats["kernel_peak_job_commit_bytes"],
        )


def resume_or_run(root, task, inputs, rscript, binding, runner=launch):
    folder = root / "runs" / task["id"]
    folder.mkdir(parents=True, exist_ok=True)
    previous = sorted(folder.glob("attempt-*"))
    if any(p.name != f"attempt-{i:03d}" for i, p in enumerate(previous, 1)):
        raise ValueError("Attempt numbering or retained history is incomplete")
    for i, path in enumerate(previous):
        receipt = path / "receipt.json"
        if not receipt.exists():
            # Kill-on-close ensures no live descendants. Unsealed partial files are never reused.
            if (path / "task.json").exists() and read(path / "task.json") != task:
                raise ValueError("Interrupted task identity changed")
            if (path / "launch.json").exists():
                sys.path.insert(0, str(ROOT / "scripts/windows"))
                from job_objects import observe_named_job

                if observe_named_job(read(path / "launch.json")["job"])["state"] != "absent":
                    raise RuntimeError("An interrupted worker is still active")
            continue
        row = read(receipt)
        if row["task"] != task or row["binding"] != binding or row["files"] != hashes(path):
            raise ValueError("Attempt checksum or identity mismatch: " + task["id"])
        if row["status"] != "completed":
            raise RuntimeError("Quarantined attempt needs review: " + str(path))
        if i != len(previous) - 1:
            raise ValueError("Duplicate attempt after successful delivery")
        result = read(path / "work/result.json")
        require_valid(task, result)
        return row, result, True
    if (root / "summary.json").exists():
        raise ValueError("Incomplete evidence after a completed stage")
    if (root / "PAUSE").exists():
        raise InterruptedError("PAUSE marker found before " + task["id"])
    if sha(inputs) != task["input_sha256"]:
        raise ValueError("Input changed before launch")
    attempt = folder / f"attempt-{len(previous) + 1:03d}"
    attempt.mkdir()
    commit(attempt / "task.json", task)
    row = dict(task=task, binding=binding, status="failed")
    start = time.perf_counter()
    try:
        row.update(runner(attempt, task, inputs, rscript))
        if row["exit_code"] != 0:
            raise RuntimeError("Worker failed. See " + str(attempt))
        result = read(attempt / "work/result.json")
        require_valid(task, result)
        if sha(inputs) != task["input_sha256"]:
            raise ValueError("Input changed during task")
        row["status"] = "completed"
    except Exception as err:
        row["error"] = str(err)
        raise
    finally:
        if sys.exc_info()[0] not in (KeyboardInterrupt, SystemExit):
            row.update(files=hashes(attempt), elapsed_seconds=time.perf_counter() - start)
            commit(attempt / "receipt.json", row)
    return row, result, False


def check_pair(reference, candidate):
    import numpy as np

    with np.load(reference, allow_pickle=False) as a, np.load(candidate, allow_pickle=False) as b:
        if not np.array_equal(a["accept"], b["accept"]):
            raise ValueError("Paired acceptance events differ")
        sequential, window = a["path"], b["path"]
        if (
            sequential.shape != window.shape
            or not np.isfinite(window).all()
            or not np.allclose(sequential, window, atol=1e-8, rtol=1e-8)
        ):
            raise ValueError("Paired paths differ")


def drive(root, rscript, binding, manifest, runner=launch):
    """Only two stages exist. A resume verifies completed evidence before advancing."""
    results, costs, paired, records = {}, {}, {}, []
    known = {t["id"] for t in inventory()["tasks"]}
    if (root / "runs").exists() and any(p.name not in known for p in (root / "runs").iterdir()):
        raise ValueError("Unexpected tasks in stage-one output")

    def run(task):
        name = f"{task['model']}-{task['replicate']}.npz"
        task = dict(task, input_sha256=manifest[name])
        folder = root / "runs" / task["id"]
        row, r, cached = resume_or_run(root, task, root / "inputs" / name, rscript, binding, runner)
        attempt = sorted(folder.glob("attempt-*"))[-1]
        result_id = task["id"]
        print(
            f"{len(records) + 1:03}/114 {result_id} " + ("verified" if cached else "completed"),
            flush=True,
        )
        record = dict(
            id=result_id,
            attempt=attempt.name,
            receipt_sha256=sha(attempt / "receipt.json"),
            worker_seconds=row["worker_seconds"],
            end_to_end_seconds=r["end_to_end_seconds"],
            session_seconds=r["session_seconds"],
            sample_seconds=r["sample_seconds"],
            audit_seconds=r["audit_seconds"],
            sampled_rss_peak=row["sampled_rss_peak"],
            peak_job_commit=row["peak_job_commit"],
            memory=r["memory"],
            segments=r["segments"],
            rounds=r["rounds"],
            esjd=r["esjd"],
            acceptance=r["acceptance_rate"],
            moved_all_chains=r["moved_all_chains"],
            primary_nonconstant=r["primary_nonconstant"],
            undefined=r["delivery"]["undefined"],
            attempt_bytes=sum(p.stat().st_size for p in attempt.rglob("*") if p.is_file()),
        )
        records.append(record)
        if result_id.startswith("q-"):
            key = tuple(task[k] for k in ("model", "device", "kernel", "arm"))
            costs[key] = row["worker_seconds"]
            paired.setdefault(key[:3], {})[task["arm"]] = (r["tape_sha256"], attempt / "work/path.npz")
        return r

    if (root / "summary.json").exists() and not (root / "selection.json").is_file():
        raise ValueError("Missing step-size selection after closure")
    if (root / "selection.json").exists() and any(
        not list((root / "runs" / t["id"]).glob("attempt-*/receipt.json")) for t in tuning()
    ):
        raise ValueError("Missing tuning evidence after step-size selection")
    if not (root / "selection.json").exists() and any(
        (root / "runs" / t["id"]).exists() for t in checks()
    ):
        raise ValueError("Missing selection before cost checks")
    for task in tuning():
        results[task["id"]] = run(task)
    locked = select(results)
    locked.update(binding=binding, tuning_records_sha256=digest(records))
    commit(root / "selection.json", locked)
    if locked["review"]:
        raise RuntimeError("Tuning paused for review: " + ", ".join(locked["review"]))
    for task in checks(locked):
        run(task)
        for group in paired.values():
            if len(group) == 3 and "verified" not in group:
                ref, seq = group["sequential"]
                for arm in ("w32", "w64"):
                    tape, path = group[arm]
                    if ref != tape:
                        raise ValueError("Paired random tape mismatch")
                    check_pair(seq, path)
                group["verified"] = True
    if len(paired) != 8 or not all(g.get("verified") for g in paired.values()):
        raise RuntimeError("Incomplete precheck pairs")
    forecast = estimate.forecast(costs)
    prior = [
        str(p.relative_to(root).as_posix())
        for p in sorted((root / "runs").glob("*/attempt-*"))
        if not (p / "receipt.json").exists()
    ]
    paid = sum(r["worker_seconds"] for r in records)
    hours = forecast["remaining_hours"]["stress"] + paid / 3600
    summary = dict(
        identity=VERSION,
        binding=binding,
        status="stopped_for_review",
        completed=114,
        early_qualification=24,
        tuning=90,
        formal=0,
        calibration=0,
        ode=0,
        selection_sha256=sha(root / "selection.json"),
        selected=locked["selected"],
        previous_incomplete_attempts=prior,
        known_worker_seconds=paid,
        unknown_interruption_cost=bool(prior),
        proposed_capacity_hours=158,
        within_proposal=None if prior else hours <= 158 * 0.8,
        paired_checks=16,
        forecast=forecast,
        stress_including_completed_hours=hours,
        required_capacity_hours=hours / 0.8,
        observed_run_tree_bytes=sum(p.stat().st_size for p in (root / "runs").rglob("*") if p.is_file()),
        input_bytes=sum(p.stat().st_size for p in (root / "inputs").glob("*.npz")),
        storage_review="pending staging, transfer and archive peaks",
        stalled_price_checks=[
            r["id"] for r in records[90:] if not (r["moved_all_chains"] and r["primary_nonconstant"])
        ],
        records=records,
        automatic_release=False,
    )
    commit(root / "summary.json", summary)
    return summary


def review_text(report):
    forecast = report["forecast"]
    out = [
        "# Native Windows stage 1",
        "",
        "Stopped for review after 90 tuning and 24 qualification calls. No formal or calibration calls.",
        "",
        f"Known worker time was {report['known_worker_seconds'] / 3600:.3f} hours. "
        f"{len(report['previous_incomplete_attempts'])} partial attempts have unknown total time.",
        f"Remaining base and stress estimates are {forecast['remaining_hours']['base']:.2f} and "
        f"{forecast['remaining_hours']['stress']:.2f} hours. "
        f"Allow at least {report['required_capacity_hours']:.2f} hours including known completed work at 80% utilization.",
        f"Review {forecast['review_count']} time deviations and {len(report['stalled_price_checks'])} stalled price checks.",
        "",
        "Storage use still requires staging and archive estimates. No automatic release.",
        "",
        "| Model | Device | Kernel | Arm | Actual s | Forecast s | Ratio | Review |",
        "|---|---|---|---|---:|---:|---:|---|",
    ]
    for c in forecast["cells"]:
        out.append(
            "| " + " | ".join(c["cell"]) + f" | {c['measured_seconds']:.3f} | "
            f"{c['expected_seconds']:.3f} | {c['ratio']:.3f} | {c['review']} |"
        )
    return "\n".join(out) + "\n"


def windows_run(root, rscript):
    if not windows_host():
        raise RuntimeError("Sampling is restricted to the native Windows 11 workstation")
    if root == ROOT or not root.is_absolute() or str(root).startswith("\\\\"):
        raise ValueError("Use a dedicated local evidence directory")
    if root.exists() and (root.is_symlink() or any(f.is_symlink() for f in root.rglob("*"))):
        raise ValueError("Evidence must be self-contained")
    if (
        root.exists()
        and not (root / "identity.json").exists()
        and any(p.name not in (".writer", "PAUSE") for p in root.iterdir())
    ):
        raise ValueError("Use a new evidence directory")
    estimate.sources()
    sys.path.insert(0, str(ROOT / "scripts/windows"))
    from job_objects import Job

    # Refuse a second concurrent v2.1 campaign, including one pointed at another directory.
    with exclusive(root), Job("Local\\ParallelBayes-v21-workstation"):
        if shutil.disk_usage(root).free < 8 * GIB:
            raise RuntimeError("Provide at least 8 GiB free scratch space for phase 1")
        identity = preflight(rscript)
        if (root / "runs").exists() and any(
            not (root / name).is_file() for name in ("identity.json", "plan.json", "inputs.json")
        ):
            raise RuntimeError("Missing original campaign records. Preserve the incomplete run.")
        if (root / "SHA256.json").exists():
            from recheck import verify_manifest

            verify_manifest(root)
        commit(root / "identity.json", identity)
        commit(root / "plan.json", inventory())
        manifest = prepare_inputs(root)
        binding = digest(dict(environment=identity, files=manifest))
        report = drive(root, rscript, binding, manifest)
        if capture("git", "rev-parse", "HEAD") != identity["commit"] or capture(
            "git", "status", "--porcelain"
        ):
            raise ValueError("Source changed during campaign, withhold receipt")
        review = root / "REVIEW.md"
        body = review_text(report).encode()
        if review.exists() and review.read_bytes() != body:
            raise ValueError("Existing review differs")
        if not review.exists():
            temp = root / (uuid.uuid4().hex + ".tmp")
            temp.write_bytes(body)
            os.replace(temp, review)
        assets = {
            p.relative_to(root).as_posix(): sha(p)
            for p in sorted(root.rglob("*"))
            if p.is_file() and p.name not in (".writer", "PAUSE", "SHA256.json")
        }
        commit(root / "SHA256.json", assets)
        print(f"STOP: review {root / 'summary.json'}; no further run is authorized by this controller.")
        print(
            json.dumps(
                dict(
                    remaining=report["forecast"]["remaining_hours"],
                    review_count=report["forecast"]["review_count"],
                    sha256=sha(root / "SHA256.json"),
                )
            )
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--run", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--rscript", type=Path)
    a = parser.parse_args()
    if a.plan:
        estimate.sources()
        print(json.dumps(inventory(), indent=2, allow_nan=False))
        return
    if not a.rscript or not a.output:
        parser.error("--run requires --output and --rscript")
    try:
        windows_run(a.output.resolve(), a.rscript.resolve())
    except InterruptedError as e:
        print(f"PAUSED. {e}. To resume, remove only the PAUSE marker and rerun the same command.")
        return


if __name__ == "__main__":
    main()
