"""Acquire a verified, read-only copy of the paused native campaign.

Never invoke the historical dispatcher and never use paths from partial-files.json.
The latter is an externally pinned file. Its original schema can be a mapping or
a list of per-file records, so compare the complete multiset of file digests.
"""

import json
import os
import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path

import grid_plan as gp
import phase1 as old

PROOFS = {
    "report-zh.md": "0e627e067925d045ef37391084e18f471ce362fa3af2200a7e76aff96d9e468e",
    "partial-files.json": "5fc73aacb9a77f4fef39a46432546fa75e3ac50f159d1fe49f6e427d921012ad",
}
PROOF_NAMES = (*PROOFS, "tuning.csv")


def linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def files(root):
    if not root.is_dir() or linked(root):
        raise ValueError(f"Expected an ordinary directory: {root}")
    paths = {}
    for p in root.rglob("*"):
        if linked(p) or not (p.is_file() or p.is_dir()):
            raise ValueError(f"Linked or non-regular evidence: {p}")
        if p.is_file():
            paths[p.relative_to(root).as_posix()] = p
    return paths


def proof_hashes(boundary):
    if not boundary.is_dir() or linked(boundary):
        raise ValueError("Missing or linked boundary review directory")
    hashes = {}
    for name in PROOF_NAMES:
        p = boundary / name
        if linked(p) or not p.is_file() or not p.stat().st_size:
            raise ValueError("Missing or linked boundary file: " + name)
        hashes[name] = old.sha(p)
    if any(hashes[k] != v for k, v in PROOFS.items()):
        raise ValueError("Windows boundary report or partial inventory SHA-256 differs")
    return hashes


def checked_hashes(source, boundary):
    proof = proof_hashes(boundary)
    raw = files(source)
    if "PAUSE" in raw:
        raise InterruptedError("PAUSE in the original directory")
    manifest = json.loads((boundary / "partial-files.json").read_bytes())
    digests = Counter(
        re.findall(r"(?<![a-f0-9])[a-f0-9]{64}(?![a-f0-9])", json.dumps(manifest).lower())
    )
    # The zero-length logs have repeated digests. Count every occurrence.
    assets = {name: old.sha(p) for name, p in raw.items()}
    if len(assets) != 1276 or Counter(assets.values()) - digests:
        raise ValueError("The paused tree does not match all 1,276 reported file hashes")
    return {"original": assets, "boundary": proof}


def copy_tree(root, name, source, expected):
    """Resume only copies staged before a first launch. Never repair a sealed copy."""
    target = root / name
    if target.exists():
        actual = {n: old.sha(p) for n, p in files(target).items()}
        if expected != actual:
            raise ValueError("Saved evidence changed: " + name)
        return
    if (root / "runs").exists() or (root / "selection.json").exists():
        raise ValueError("Missing evidence after execution started")
    # Staging is outside the result tree so an interruption cannot seal a partial copy.
    with tempfile.TemporaryDirectory(dir=root.parent, prefix="pb21-staging-") as tmp:
        stage = Path(tmp) / name
        stage.mkdir()
        for path, h in expected.items():
            dst = stage / path
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / path, dst)
            if old.sha(dst) != h:
                raise ValueError("Source changed during snapshot: " + path)
        if target.exists():
            raise FileExistsError(target)
        stage.rename(target)


def disjoint(*paths):
    for i, a in enumerate(paths):
        if linked(a):
            raise ValueError("Use ordinary local directories without links")
        for b in paths[:i]:
            x, y = a.resolve(), b.resolve()
            if x == y or x in y.parents or y in x.parents:
                raise ValueError("Keep original, boundary review and new results separate")


def bind_environment(paused, fresh, *, expected_commit=gp.BASE_COMMIT):
    if paused.get("commit") != expected_commit or fresh.get("commit") == expected_commit:
        raise ValueError("Unexpected original or continuation commit")
    # phase1.preflight() still hashes the original worker, models, kernel, R script,
    # decision file and first-stage plan. New code is bound separately below.
    keys = (set(paused) | set(fresh)) - {"commit"}
    changed = []
    for key in keys:
        a, b = paused.get(key), fresh.get(key)
        if key in ("executable", "rscript"):
            a, b = os.path.normcase(a), os.path.normcase(b)
        if a != b or key not in paused or key not in fresh:
            changed.append(key)
    if changed:
        raise ValueError(
            "Restore original environment or execution source: " + ", ".join(sorted(changed))
        )


def identity(fresh, proof):
    return {
        "identity": gp.VERSION,
        "commit": fresh["commit"],
        "preflight": fresh,
        "original_commit": gp.BASE_COMMIT,
        "evidence_sha256": old.digest(proof),
        "plan_sha256": old.digest(gp.inventory()),
        "continuation_source": {p.name: old.sha(p) for p in sorted(old.CODE.glob("grid_*.py"))},
    }


def capture(root, source, boundary, fresh):
    disjoint(root, source, boundary)
    expected = checked_hashes(source, boundary)
    bind_environment(old.read(source / "identity.json"), fresh)
    linked_run = identity(fresh, expected)
    old.commit(root / "identity.json", linked_run)
    old.commit(root / "plan.json", gp.inventory())
    copy_tree(root, "original", source, expected["original"])
    copy_tree(root, "boundary", boundary, expected["boundary"])
    return linked_run


def audit_snapshot(root, *, expected_sources=None):
    if expected_sources is None:
        expected_sources = {p.name: old.sha(p) for p in sorted(old.CODE.glob("grid_*.py"))}
    saved = old.read(root / "identity.json")
    expected = checked_hashes(root / "original", root / "boundary")
    bind_environment(old.read(root / "original/identity.json"), saved["preflight"])
    plan = old.read(root / "plan.json")
    if (
        saved.get("identity") != gp.VERSION
        or saved.get("original_commit") != gp.BASE_COMMIT
        or saved.get("commit") != saved["preflight"]["commit"]
        or saved["plan_sha256"] != old.digest(plan)
        or saved["evidence_sha256"] != old.digest(expected)
        or saved["continuation_source"] != expected_sources
    ):
        raise ValueError("Snapshot or continuation source mismatch")
    return saved
