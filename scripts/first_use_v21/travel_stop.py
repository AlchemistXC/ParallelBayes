"""Read-only checks specific to the 27 December 2026 template decoding stop."""

import hashlib
import json
import math
import re
from collections import Counter

import grid_snapshot
import phase1 as s
import travel_store as store

ORIGIN = "df3973519a434520c0ecb0738bb5218777920d12"
STOP = "987803e686642a290d8ade5b414b438d4a6cc9fb267c68660321216d60f0c50a"
TASK = "cold-g128-1024-01-cuda-mala-sequential-inductor"
N = 2214
RESULTS = "phase2-travel"
LOGS = "phase2-travel-logs"
COUNTS = {RESULTS: 42964, LOGS: 14}
ARCHIVE = "stop-original"

PROOFS = (
    "STOP-zh.md",
    "stop-file-manifest.json",
    "stop-evidence.json",
    "processes.json",
)
REVIEW = "review-SHA256.json"


def digests(path):
    data = json.loads(path.read_bytes())
    return Counter(
        re.findall(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])", json.dumps(data).lower())
    )


def proof(review):
    files = grid_snapshot.files(review)
    hashes = {key: s.sha(files[key]) for key in (*PROOFS, REVIEW)}
    if hashes["STOP-zh.md"] != STOP or Counter(hashes[x] for x in PROOFS) - digests(
        files[REVIEW]
    ):
        raise ValueError("Different stop report or review checksums")
    return hashes


def _unique(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("Duplicate manifest field or path")
    return row


def _records(node, parent="", scope=""):
    """Read JSON rows or path-keyed maps. Manifest strings are never opened."""
    if isinstance(node, list):
        if (
            len(node) in (2, 3)
            and isinstance(node[0], str)
            and isinstance(node[-1], str)
            and re.fullmatch("[0-9a-fA-F]{64}", node[-1])
        ):
            yield scope, node[0], node[-1], node[1] if len(node) == 3 else None
        else:
            for child in node:
                yield from _records(child, parent, scope)
    elif isinstance(node, dict):
        data = {
            k.lower().replace("_", "").replace("-", ""): v
            for k, v in node.items()
            if isinstance(v, (str, int))
        }

        def field(*names):
            return next((data[k] for k in names if k in data), None)

        scope = field("root", "rootname", "tree", "base") or scope
        path = field(
            "path",
            "fullpath",
            "absolutepath",
            "relativepath",
            "relativetopb21",
            "pathrelativetopb21",
            "pathfrompb21",
            "relativeposix",
            "relativefile",
            "relfile",
            "relpath",
            "relative",
            "rel",
            "file",
            "filename",
            "name",
        )
        digest = field("sha256", "hash", "digest", "filesha256")
        if (
            digest
            and (path or parent)
            and not any(isinstance(v, list) for v in node.values())
        ):
            yield (
                scope,
                path or parent,
                digest,
                field("bytes", "size", "sizebytes", "length", "filebytes"),
            )
            return
        for key, value in node.items():
            if isinstance(value, str) and re.fullmatch("[0-9a-fA-F]{64}", value):
                if key not in ("sha256", "digest", "hash"):
                    yield scope, key, value, None
            elif isinstance(value, (dict, list)):
                yield from _records(value, key, key if key in COUNTS else scope)


def _key(path, scope, aliases):
    name = path.replace("\\", "/").removeprefix("./").casefold()
    name = name.removeprefix("d:/pb21/")
    if ".." in name.split("/") or ":" in name or name.startswith("/"):
        raise ValueError("Invalid evidence path")
    root = str(scope).replace("\\", "/").rstrip("/").split("/")[-1].casefold()
    if root in ("logs", "log", "supervisor"):
        root = LOGS
    if root in ("results", "result", "output"):
        root = RESULTS
    if name.split("/")[0] not in COUNTS and root in COUNTS:
        name = root + "/" + name
    key = aliases.get(name)
    if not key or (root in COUNTS and root != key[0]):
        raise ValueError("Unknown or ambiguous original path: " + name)
    return key


def check_inventory(hashes, review, paths):
    counts = {root: len(entries) for root, entries in hashes.items()}
    if counts != COUNTS:
        raise ValueError(f"Expected original evidence {COUNTS}, found {counts}")
    if hashes[RESULTS].get(".writer") != hashlib.sha256(b"0").hexdigest():
        raise ValueError("Unexpected original writer marker")
    expected = {}
    aliases = {}
    for root, entries in hashes.items():
        for rel, digest in entries.items():
            key = (root, rel)
            full = (root + "/" + rel).casefold()
            if full in aliases:
                raise ValueError("Colliding original paths")
            aliases[full] = key
            short = rel.casefold()
            aliases[short] = key if short not in aliases else None
            expected[key] = digest
    manifest = json.loads(
        (review / "stop-file-manifest.json").read_bytes(), object_pairs_hook=_unique
    )
    for scope, name, digest, size in _records(manifest):
        key = _key(name, scope, aliases)
        if expected.pop(key, None) != str(digest).lower():
            raise ValueError(f"Duplicate or modified file: {key}")
        if size is not None and str(paths[key].stat().st_size) != str(size):
            raise ValueError(f"Changed file length: {key}")
    if expected:
        raise ValueError(
            f"Missing {len(expected)} file records, including {next(iter(expected))}"
        )


def inventory(source, review):
    """Bind both original directories. A live recovery session has its own log tree."""
    evidence = proof(review)
    paths = {}
    hashes = {}
    for key, folder in ((RESULTS, source), (LOGS, source.parent / LOGS)):
        files = grid_snapshot.files(folder)
        if "PAUSE" in files:
            raise InterruptedError("PAUSE in original evidence")
        if len(files) != COUNTS[key]:
            raise ValueError(f"{key}: expected {COUNTS[key]} files, found {len(files)}")
        hashes[key] = {name: s.sha(path) for name, path in files.items()}
        paths.update({(key, name): path for name, path in files.items()})
    check_inventory(hashes, review, paths)
    return hashes, evidence


def original_bytes(parent, assets):
    return sum(
        (parent / tree / name).stat().st_size
        for tree, files in assets.items()
        for name in files
    )


def failed(root, task, binding):
    """Validate the recorded failure and its actual random array digest."""
    a = root / "runs" / TASK / "attempt-001"
    row = s.read(a / "receipt.json")
    result = s.read(a / "work/result.json")
    message = "'gbk' codec can't decode byte 0x94 in position 618"
    trace = (a / "work/failed.log").read_text(encoding="utf-8").lower()
    # These intervals overlap. Only the inner Job timer enters the ledger.
    # The original receipt is bound by its per-path SHA-256, never a rounded report.
    worker = row.get("worker_seconds")
    elapsed = row.get("elapsed_seconds")
    if (
        type(worker) not in (int, float)
        or type(elapsed) not in (int, float)
        or not 0 < worker <= elapsed < math.inf
    ):
        raise ValueError(
            "Expected 0 < worker_seconds <= elapsed_seconds on the failed attempt"
        )
    if (
        task["id"] != TASK
        or task["backend"] != "inductor"
        or row["task"] != task
        or s.read(a / "task.json") != task
        or row["binding"] != binding
        or s.read(a / "binding.json") != binding
        or row["status"] != "failed"
        or row["exit_code"] != 1
        or row["script"] != "travel_tech.py"
        or row["prior"] != []
        or row["files"] != s.hashes(a)
        or result["task"] != task
        or result["rehearsal"] is not False
        or result["status"] != "failed"
        or set(result["phases"]) - {"cold"}
        or message not in result["error"].lower()
        or message not in trace
        or "unicodedecodeerror" not in trace
        or "cutedsl_mm_grouped" not in trace
        or "load_template" not in trace
        or any((a / "work").rglob("*.npz"))
        or any(k in result["phases"].get("cold", {}) for k in ("audit", "delivery"))
    ):
        raise ValueError("Not the reported pre-trajectory template failure")
    return {
        "id": TASK,
        "attempt": a.name,
        "receipt_sha256": s.sha(a / "receipt.json"),
        "worker_seconds": worker,
        "elapsed_seconds": elapsed,
        "input_sha256": task["input_sha256"],
        "binding": binding,
        "exit_code": 1,
        "reason": "gbk-0x94-618",
    }


def prefix(source, tasks, boundaries, observe):
    ids = [t["id"] for t in tasks]
    store.prefix(source, ids, boundaries)
    if (
        ids[N - 1] != TASK
        or len(ids) != 2238
        or {x.name for x in (source / "runs").iterdir()} != set(ids[:N])
        or {x.name for x in source.glob("batch-*.json")}
        != {f"batch-{n:04d}.json" for n in boundaries[:85]}
        or any(
            (source / x).exists()
            for x in ("summary.json", "SHA256.json", "REVIEW.json")
        )
    ):
        raise ValueError(
            "Expected exactly 85 batches, 2213 complete workers and the stopped job"
        )
    costs = {}
    for i, name in enumerate(ids[:N], 1):
        folder = source / "runs" / name
        if len(store.state(folder)) != 1:
            raise ValueError("Unreported extra attempt")
        a = folder / "attempt-001"
        row = s.read(a / "receipt.json")
        job = s.read(a / "launch.json")["job"]
        if (
            row["task"]["id"] != name
            or row["status"] != ("failed" if i == N else "completed")
            or row["exit_code"] != int(i == N)
            or row["job"] != job
            or not re.fullmatch(r"Local\\ParallelBayes-v21-[a-f0-9]{32}", job)
            or observe(job)["state"] != "absent"
        ):
            raise ValueError("Wrong receipt or live original worker")
        seconds = row["worker_seconds"]
        if type(seconds) not in (int, float) or not 0 < seconds < math.inf:
            raise ValueError("Invalid worker_seconds for " + name)
        costs[name] = seconds
    return costs


def check_source(source, review, trees, observe, *, prices, paid):
    """Reconcile the complete stopped prefix without writing to it or launching a sampler."""
    import travel

    grid_snapshot.disjoint(source, source.parent / LOGS, review, *trees)
    travel.paused(source.parent, source, *trees)
    tasks = travel.queue()
    identity = s.read(source / "identity.json")
    if (
        identity["commit"] != ORIGIN
        or identity["preflight"]["commit"] != ORIGIN
        or identity["daytime"] is not False
        or identity["version"] != travel.plan.VERSION
        or identity["catalog"] != s.digest(tasks)
        or s.read(source / "schedule.json") != tasks
        or identity["sources"] != [s.sha(p / "SHA256.json") for p in trees]
        or s.read(source / "storage.json")["initial_free_bytes"]
        < travel.checks.MIN_GIB * s.GIB
    ):
        raise ValueError("Unexpected travel identity, storage, history or schedule")
    costs = prefix(source, tasks, travel.BOUNDARIES, observe)
    assets, proofs = inventory(source, review)
    binding = s.digest(identity)
    task, inp, _ = travel.extra(tasks[N - 1], source, trees, False)
    failure = failed(source, task, binding)
    if s.sha(inp) != failure["input_sha256"]:
        raise ValueError("Technical arrays have changed")
    completed = {}
    previous = 0
    for n in travel.BOUNDARIES[:85]:
        batch = s.read(source / f"batch-{n:04d}.json")
        if (
            batch["binding"] != binding
            or batch["through"] != n
            or batch["planned_labels_accounted"] != n
            or [r["id"] for r in batch["records"]]
            != [x["id"] for x in tasks[previous:n]]
        ):
            raise ValueError("Batch schedule mismatch")
        for row in batch["records"]:
            key = f"runs/{row['id']}/attempt-001/receipt.json"
            if (
                row["receipt_sha256"] != assets[RESULTS][key]
                or row["status"] != "completed"
                or costs[row["id"]] != row["worker_seconds"]
            ):
                raise ValueError("Invalid accepted batch receipt")
            completed[row["id"]] = {"worker_seconds": row["worker_seconds"]}
        previous = n
    # Recompute the exact batch-85 budget with the same paid history and
    # quotes as run_queue. Neither technical attempt belongs to that batch.
    if batch["pairs"] != 1512 or batch["budget"] != travel.checks.balances(
        prices, paid, completed
    ):
        raise ValueError("Different last accepted batch")
    eager, other, _ = travel.extra(tasks[N - 2], source, trees, False)
    a, r, _ = store.one(source, eager, other, None, binding, "travel_tech.py")
    result = s.read(a / "work/result.json")
    travel.require_result(eager, result, r)
    if (
        eager["input_sha256"] != task["input_sha256"]
        or result["status"] != "completed"
        or set(result["phases"]) != {"cold", "warm", "profile"}
    ):
        raise ValueError("Eager input or outcome mismatch")
    for j, label in enumerate(travel.labels(tasks[N - 2])):
        completed[label] = {"worker_seconds": 0.0 if j else r["worker_seconds"]}
    charged = {
        key: row["worker_seconds"]
        for key, row in completed.items()
        if row["worker_seconds"]
    }
    charged[failure["id"]] = failure["worker_seconds"]
    if (
        len(completed) != 2215
        or charged != costs
        or failure["receipt_sha256"]
        != assets[RESULTS][f"runs/{TASK}/attempt-001/receipt.json"]
    ):
        raise ValueError("Incorrect successful and failed cost reconciliation")
    return assets, proofs, failure, completed
