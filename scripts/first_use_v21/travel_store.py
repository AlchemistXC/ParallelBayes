"""Native single-job execution, immutable attempts and independently checked ZIP parts."""

import hashlib
import shutil
import sys
import time
import uuid
from zipfile import ZIP_STORED, ZipFile

import grid_return
import grid_snapshot
import phase1 as s


def launch(attempt, inputs, rscript, script):
    return _launch(attempt, inputs, rscript, script, None)


def launch_utf8(attempt, inputs, rscript, script):
    """Apply UTF-8 only to the child running the bound Inductor triplet."""
    import travel_tech
    import travel_template

    task = s.read(attempt / "task.json")
    if script != "travel_tech.py" or task.get("backend") != "inductor":
        raise ValueError("UTF-8 launch requires an Inductor technical worker")
    travel_tech.validate(task, inputs)
    return _launch(attempt, inputs, rscript, script, travel_template.environment())


def _launch(attempt, inputs, rscript, script, environment):
    # Keep the original per-process timing boundary and Job protections.
    import psutil
    from job_objects import Job

    name = "Local\\ParallelBayes-v21-" + uuid.uuid4().hex
    limit = min(16 * s.GIB, int(psutil.virtual_memory().total * 0.6))
    cmd = [
        sys.executable,
        "-B",
        str(s.CODE / script),
        "--task",
        str(attempt / "task.json"),
        "--inputs",
        str(inputs),
        "--rscript",
        str(rscript),
        "--output",
        str(attempt / "work"),
    ]
    record = {"job": name, "command": cmd, "commit_limit_bytes": limit}
    if environment is not None:
        if environment.get("PYTHONUTF8") != "1":
            raise ValueError("Expected PYTHONUTF8=1 for Inductor")
        # Never serialize any other variables inherited from the controller.
        record["environment"] = {"PYTHONUTF8": "1"}
    s.commit(attempt / "launch.json", record)
    with (
        Job(name, commit_limit_bytes=limit) as job,
        (attempt / "stdout.log").open("xb") as out,
        (attempt / "stderr.log").open("xb") as err,
    ):
        start = time.perf_counter_ns()
        pid = job.launch_suspended(
            cmd + ["--started-ns", str(start)],
            s.ROOT,
            out,
            err,
            environment=environment,
        )
        job.resume()
        peak = 0
        while job.poll() is None:
            peak = max(peak, job.observe()["sampled_rss_bytes"])
            if (
                psutil.virtual_memory().available < 2 * s.GIB
                or shutil.disk_usage(attempt).free < 2 * s.GIB
            ):
                job.terminate()
                raise MemoryError("Job stopped by the physical RAM / disk guard")
            time.sleep(0.2)
        elapsed = (time.perf_counter_ns() - start) / 1e9
        stats = job.observe()
        return {
            "exit_code": job.poll(),
            "worker_seconds": elapsed,
            "job": name,
            "pid": pid,
            "started_ns": start,
            "sampled_rss_peak": peak,
            "peak_job_commit": stats["kernel_peak_job_commit_bytes"],
        }


def read_or_commit(file, value, write):
    if write:
        s.commit(file, value)
    elif s.read(file) != value:
        raise ValueError(f"Changed frozen record: {file}")


def state(folder):
    paths = sorted(folder.iterdir()) if folder.exists() else []
    for n, p in enumerate(paths, 1):
        if not p.is_dir() or grid_snapshot.linked(p) or p.name != f"attempt-{n:03d}":
            raise ValueError("Missing or foreign attempt")
    return paths


def unsealed(a, task, binding, observe):
    if (a / "task.json").exists() and s.read(a / "task.json") != task:
        raise ValueError("Interrupted task changed")
    if (a / "binding.json").exists() and s.read(a / "binding.json") != binding:
        raise ValueError("Interrupted binding changed")
    if (a / "work").exists() and any((a / "work").iterdir()):
        raise ValueError("Unreceipted worker evidence, preserve for review")
    if (a / "stderr.log").exists() and (a / "stderr.log").stat().st_size:
        raise ValueError("Unreceipted worker diagnostic, preserve for review")
    if (
        (a / "launch.json").exists()
        and observe is not None
        and observe(s.read(a / "launch.json")["job"])["state"] != "absent"
    ):
        raise RuntimeError("An interrupted worker is still active")
    return {
        "attempt": a.name,
        "files": s.hashes(a),
        "elapsed_unknown": (a / "launch.json").exists(),
    }


def _check_failure(root, task, inputs, binding, script, failure):
    import travel_stop
    import travel_tech

    if (
        not isinstance(failure, dict)
        or not failure.get("binding")
        or not binding
        or binding == failure["binding"]
        or script != "travel_tech.py"
        or task["id"] != travel_stop.TASK
        or failure != travel_stop.failed(root, task, failure["binding"])
    ):
        raise ValueError("Expected the original template failure and a new binding")
    travel_tech.validate(task, inputs)


def one(
    root,
    task,
    inputs,
    rscript,
    binding,
    script,
    *,
    runner=None,
    observe=None,
    guard=None,
    failure=None,
):
    """A second attempt covers one clean interruption or the pinned GBK failure."""
    folder = root / "runs" / task["id"]
    paths = state(folder)
    history = []
    if len(paths) > 2:
        raise ValueError("Attempt limit")
    if failure is not None:
        if (
            not paths
            or not (paths[0] / "receipt.json").is_file()
            or (runner is not None and runner is not launch_utf8)
        ):
            raise ValueError("Expected a sealed failure and UTF-8 recovery")
        _check_failure(root, task, inputs, binding, script, failure)
    for n, a in enumerate(paths):
        if n == 0 and failure is not None:
            # The failed attempt stays sealed under the original binding.
            continue
        marker = a / "receipt.json"
        if not marker.exists():
            history.append(unsealed(a, task, binding, observe))
            continue
        row = s.read(marker)
        if (
            n != len(paths) - 1
            or row["task"] != task
            or row["binding"] != binding
            or row["files"] != s.hashes(a)
            or row["prior"] != history
            or row.get("previous_failure") != failure
            or s.read(a / "binding.json") != binding
            or s.read(a / "task.json") != task
            or row["status"] != "completed"
            or row["exit_code"] != 0
            or row["script"] != script
        ):
            raise ValueError("Quarantined or modified attempt: " + task["id"])
        return a, row, True
    if not runner or len(paths) >= 2:
        raise ValueError("No committed result or repeated interruption: " + task["id"])
    guard()
    folder.mkdir(exist_ok=True, parents=True)
    a = folder / f"attempt-{len(paths) + 1:03d}"
    a.mkdir()
    s.commit(a / "binding.json", binding)
    s.commit(a / "task.json", task)
    row = {
        "binding": binding,
        "task": task,
        "script": script,
        "prior": history,
        "status": "failed",
    }
    if failure is not None:
        row["previous_failure"] = failure
    t = time.perf_counter()
    try:
        row.update(runner(a, inputs, rscript, script))
        if row["exit_code"] != 0:
            raise RuntimeError(f"Worker failed. See {a}")
        result = s.read(a / "work/result.json")
        if (
            result["task"] != task
            or result["rehearsal"] is not False
            or (
                result["status"] != "completed"
                and not (
                    script == "travel_tech.py"
                    and task["backend"] == "inductor"
                    and result["status"] == "unsupported"
                )
            )
        ):
            raise ValueError("Invalid task or worker status")
        if s.sha(inputs) != task["input_sha256"]:
            raise ValueError("Changed main input during worker")
        if failure is not None:
            _check_failure(root, task, inputs, binding, script, failure)
        row["status"] = "completed"
    except Exception as exc:
        row.update(error=repr(exc))
        raise
    finally:
        if sys.exc_info()[0] not in (KeyboardInterrupt, SystemExit):
            row.update(elapsed_seconds=time.perf_counter() - t, files=s.hashes(a))
            s.commit(a / "receipt.json", row)
    return a, row, False


def prefix(root, ids, boundaries):
    if not root.exists():
        return
    grid_snapshot.files(root)
    runs = root / "runs"
    names = {x.name for x in runs.iterdir()} if runs.exists() else set()
    if names != set(ids[: len(names)]):
        raise ValueError("Out-of-order or unknown task")
    if names and not (root / "identity.json").exists():
        raise ValueError("Missing campaign identity")
    sealed = (root / "SHA256.json").exists() or (root / "summary.json").exists()
    if sealed and len(names) != len(ids):
        raise ValueError("Truncated output tree")
    for n in boundaries:
        exists = (root / f"batch-{n:04d}.json").exists()
        if (exists and len(names) < n) or (not exists and len(names) > n):
            raise ValueError("Changed batch marker")
    for i, name in enumerate(ids[: len(names)], 1):
        attempts = state(runs / name)
        locked = sealed or i < len(names) or (root / f"batch-{i:04d}.json").exists()
        if locked and (not attempts or not (attempts[-1] / "receipt.json").is_file()):
            raise ValueError("Missing completed receipt")


def verify_part(path, expected):
    if grid_snapshot.linked(path):
        raise ValueError("Archive link")
    with ZipFile(path) as archive:
        names = archive.namelist()
        grid_return._check_names(names)
        if set(expected) != set(names):
            raise ValueError("Wrong archive members")
        for info in archive.infolist():
            if (
                info.is_dir()
                or info.orig_filename != info.filename
                or info.compress_type != ZIP_STORED
                or info.external_attr & 0x410
                or ((info.external_attr >> 16) & 0o170000) not in (0, 0o100000)
            ):
                raise ValueError("Unexpected ZIP member type")
            with archive.open(info) as f:
                if (
                    hashlib.file_digest(f, "sha256").hexdigest()
                    != expected[info.filename]
                ):
                    raise ValueError("Archive content differs")
    return {"bytes": path.stat().st_size, "members": len(names), "sha256": s.sha(path)}


def pack(root, *, write=True, limit=15 * s.GIB, guard=lambda: None):
    """The sealed result tree is authoritative. Only incomplete private staging can be retried."""
    out = root.with_name(root.name + "-private")
    grid_snapshot.disjoint(root, out)
    manifest = s.read(root / "SHA256.json")
    if grid_return.assets(root) != manifest:
        raise ValueError("Source changed after seal")
    files = {**manifest, "SHA256.json": s.sha(root / "SHA256.json")}
    parts = [{}]
    size = 0
    for name in sorted(files):
        n = (root / name).stat().st_size
        if n > limit:
            raise ValueError("Oversize member")
        if size + n > limit:
            parts.append({})
            size = 0
        parts[-1][name] = files[name]
        size += n
    if write:
        out.mkdir(exist_ok=True)
    index = {"seal": files["SHA256.json"], "files": len(files), "parts": {}}
    published = (out / "index.json").exists()
    expected_names = {f"part-{i:03d}.zip" for i in range(1, len(parts) + 1)}
    if {p.name for p in out.iterdir()} - expected_names - {"index.json", "staging"}:
        raise ValueError("Foreign file in archive directory")
    for i, expected in enumerate(parts, 1):
        guard()
        dst = out / f"part-{i:03d}.zip"
        if not dst.exists() and write and not published:
            staging = out / "staging"
            if grid_snapshot.linked(staging):
                raise ValueError("Unsafe staging path")
            staging.mkdir(exist_ok=True)
            if len(list(staging.glob(dst.name + ".*"))) >= 2:
                raise ValueError("Repeated archive interruption")
            tmp = staging / (dst.name + "." + uuid.uuid4().hex)
            with ZipFile(tmp, "x", compression=ZIP_STORED, allowZip64=True) as z:
                for name in expected:
                    z.write(root / name, name)
            verify_part(tmp, expected)
            guard()
            if dst.exists():
                raise ValueError("Publication conflict")
            tmp.rename(dst)
        index["parts"][dst.name] = verify_part(dst, expected)
    read_or_commit(out / "index.json", index, write)
    return index
