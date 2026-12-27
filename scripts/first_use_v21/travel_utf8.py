"""Single authorized retry of the pre-trajectory GBK failure. No general retry path."""

import shutil
import tempfile
from pathlib import Path

import grid_snapshot
import phase1 as s
import travel_checks as checks
import travel_deps
import travel_stop as stop
import travel_template

VERSION = "prospective-first-use-v2.1/phase2-travel-utf8"
OUTPUT = Path(r"D:\PB21\phase2-travel-utf8")
OLD_CODE = "d7546d1ea3c443772be349ebcbbbf8df91e2be22f9e5040258b6e5840833a0b6"


def originals(root):
    return (
        root.parent / stop.RESULTS,
        root.parent / "phase2-travel-stop-review",
        root.parent / stop.LOGS,
    )


def describe(tasks):
    tail = tasks[stop.N - 1 :]
    if (
        tail[0]["id"] != stop.TASK
        or len(tail) != 25
        or any(t["phase"] != "cold" or t["category"] != "technical" for t in tail[:23])
        or sum(t["backend"] == "inductor" for t in tail[:23]) != 12
        or any(
            t["phase"] != "nuts_check" or t["category"] != "qualification"
            for t in tail[23:]
        )
    ):
        raise ValueError("Changed recovery schedule")
    return {
        "identity": VERSION,
        "original_commit": stop.ORIGIN,
        "through_completed_batches": 85,
        "original_file_counts": stop.COUNTS,
        "original_writer_included": True,
        "completed_labels_to_verify": 2215,
        "authorized_attempt_002": stop.TASK,
        "previously_unstarted": 70,
        "maximum_remaining_labels": 71,
        "technical_triples": 23,
        "nuts_qualification": 2,
        "remaining_workers": 25,
        "formal": 0,
        "formal_locked": 8128,
        "automatic_formal_release": False,
        "budget_hours": checks.HOURS,
        "minimum_gib": checks.MIN_GIB,
    }


def capacity(free, balance, evidence_bytes, *, copy):
    import travel

    # The existing tree already occupies disk. Charge the independent copy first,
    # then reserve the full uncompressed archive and all future work.
    reserve = evidence_bytes if copy else 0
    if free < (checks.MIN_GIB if copy else 700) * s.GIB:
        raise RuntimeError("Insufficient D: space for the protected continuation")
    travel.check_budget(balance, free - reserve, evidence_bytes)


def publish_copy(root, source, review, assets, proofs, recovery):
    """Expose the independent copy only after hashing every copied file."""
    if root.exists():
        raise FileExistsError(root)
    with tempfile.TemporaryDirectory(prefix="pb21-utf8-", dir=root.parent) as tmp:
        staging = Path(tmp)
        grid_snapshot.copy_tree(staging, "tree", source, assets[stop.RESULTS])
        target = staging / "tree"
        # Preserve the exact historical writer byte inside the archive. The live
        # controller must acquire its own top-level lock only after publication.
        original = target / stop.ARCHIVE
        (original / stop.RESULTS).mkdir(parents=True)
        (target / ".writer").rename(original / stop.RESULTS / ".writer")
        grid_snapshot.copy_tree(
            original, stop.LOGS, source.parent / stop.LOGS, assets[stop.LOGS]
        )
        grid_snapshot.copy_tree(staging, "review", review, proofs)
        (staging / "review").rename(target / "stop-review")
        s.commit(target / "stop-files.json", assets)
        s.commit(target / "recovery.json", recovery)
        if root.exists():
            raise FileExistsError(root)
        target.rename(root)


def verify_snapshot(root, assets):
    """Verify both original roots independently of the live lock and live logs."""
    files = grid_snapshot.files(root)
    paths = {}
    preserved = set()
    for tree, entries in assets.items():
        for name, digest in entries.items():
            if tree == stop.RESULTS and name != ".writer":
                rel = name
            else:
                rel = f"{stop.ARCHIVE}/{tree}/{name}"
                preserved.add(rel)
            if rel not in files or s.sha(files[rel]) != digest:
                raise ValueError("Changed original evidence in copy: " + rel)
            paths[tree, name] = files[rel]
    if preserved != {key for key in files if key.startswith(stop.ARCHIVE + "/")}:
        raise ValueError("Extra file in archived supervisor logs or writer snapshot")
    stop.check_inventory(assets, root / "stop-review", paths)


def validate(root, identity):
    """Verify the old byte tree even on a portable, read-only replay."""
    import travel

    name = root / "recovery.json"
    link = s.read(name)
    assets = s.read(root / "stop-files.json")
    proof = stop.proof(root / "stop-review")
    if (
        link["plan"] != describe(travel.queue())
        or link["original_binding"] != s.digest(identity)
        or identity["commit"] != stop.ORIGIN
        or s.digest(identity["code"]) != OLD_CODE
        or link["original_digest"] != s.digest(assets)
        or link["review"] != proof
        or link["commit"] != link["preflight"]["commit"]
        or link["template"]["normalized_sha256"] != travel_template.NORMALIZED_SHA256
        or link["template"]["gbk_offset"] != 618
        or link["template"]["gbk_byte"] != "0x94"
        or link["template"]["utf8_mode"] != 1
        or link["template"]["loader_verified"] is not True
        or link["template"]["torch"] != identity["preflight"]["packages"]["torch"]
    ):
        raise ValueError("Different recovery identity or template proof")
    grid_snapshot.bind_environment(
        identity["preflight"], link["preflight"], expected_commit=stop.ORIGIN
    )
    verify_snapshot(root, assets)
    task = s.read(root / "runs" / stop.TASK / "attempt-001/task.json")
    if link["failure"] != stop.failed(root, task, s.digest(identity)):
        raise ValueError("Prior failure has changed")
    return link


def prepare(root, trees, fresh, historical, resume, observe):
    """Called only under the exclusive, named Windows workstation Job."""
    import travel

    source, review, logs = originals(root)
    grid_snapshot.disjoint(
        root,
        s.ROOT,
        *trees,
        source,
        review,
        logs,
        root.with_name(root.name + "-private"),
    )
    travel.paused(root.parent, root, *trees, source, review, logs)
    prices, paid = checks.prices(*historical)
    assets, proofs, failure, completed = stop.check_source(
        source, review, trees, observe, prices=prices, paid=paid
    )
    identity = s.read(source / "identity.json")
    grid_snapshot.bind_environment(
        identity["preflight"], fresh, expected_commit=stop.ORIGIN
    )
    if (
        s.digest(identity["code"]) != OLD_CODE
        or travel.dependencies() != identity["extensions"]
        or travel_deps.prepare(root.parent, allow_download=False) != identity["pyro"]
    ):
        raise ValueError("Original code manifest, extensions or Pyro changed")
    balance = checks.balances(prices, paid + failure["worker_seconds"], completed)
    # Include review, new manifests and a conservative 64 MiB metadata allowance.
    size = (
        stop.original_bytes(source.parent, assets)
        + sum((review / p).stat().st_size for p in proofs)
        + 64 * 1024**2
    )
    capacity(shutil.disk_usage(root.parent).free, balance, size, copy=not resume)
    print(
        f"Verified {stop.COUNTS} including original .writer, 2215 labels and original failure. Required {balance['required_h']:.4f} h, "
        f"prior tree and metadata {size / s.GIB:.3f} GiB. "
        f"Failed attempt worker_seconds={failure['worker_seconds']} (charged once), "
        f"elapsed_seconds={failure['elapsed_seconds']} (inclusive, informational).",
        flush=True,
    )
    template = travel_template.probe()
    if (
        template["gbk_offset"] != 618
        or template["torch"] != fresh["packages"]["torch"]
        or template["default_encoding"] != "utf-8"
        or not template["loader_verified"]
    ):
        raise ValueError("Native template probe failed")
    print("Verified Inductor template in isolated UTF-8 process", template, flush=True)
    recovery = {
        "plan": describe(travel.queue()),
        "commit": fresh["commit"],
        "preflight": fresh,
        "code": {f.name: s.sha(f) for f in sorted(s.CODE.glob("*.py"))},
        "original_binding": s.digest(identity),
        "original_digest": s.digest(assets),
        "review": proofs,
        "failure": failure,
        "template": template,
        "prior_bytes": size,
    }
    if not resume:
        travel.paused(root.parent, root, *trees, source, review, logs)
        publish_copy(root, source, review, assets, proofs, recovery)
    if (
        s.read(root / "recovery.json") != recovery
        or validate(root, identity) != recovery
    ):
        raise ValueError("Use the same resume identity")
    capacity(shutil.disk_usage(root).free, balance, size, copy=False)
    return identity, recovery


def dispatch(n, task, recovery, original, write):
    """Prefix is strictly read-only. The only exceptional edge is 2214/attempt-002."""
    import travel_store as store

    if n < stop.N:
        return original, None, None
    if n > 2238 or task["phase"] not in ("cold", "nuts_check"):
        raise ValueError("Recovery is limited to the technical and NUTS tail")
    special = n == stop.N
    if special != (task["id"] == stop.TASK):
        raise ValueError("Misplaced retry")
    failure = recovery["failure"] if special else None
    if special and (
        task["input_sha256"] != failure["input_sha256"] or task["backend"] != "inductor"
    ):
        raise ValueError("Changed retry input or backend")
    runner = store.launch_utf8 if task.get("backend") == "inductor" else store.launch
    return s.digest(recovery), failure, runner if write else None


def check_launch(attempt, task, previous):
    meta = s.read(attempt / "launch.json")
    if task.get("backend") == "inductor":
        if meta.get("environment") != {"PYTHONUTF8": "1"}:
            raise ValueError("Inductor launch encoding was not registered")
    elif "environment" in meta:
        raise ValueError("Unexpected environment override")
    if previous and attempt.name != "attempt-002":
        raise ValueError("Unauthorized retry number")
