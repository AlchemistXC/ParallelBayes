"""Pack or verify the private v2.1 grid continuation, including the paused source.

Only a controller-closed 90 + 9 + 24 tree is eligible. Verification reads ZIP
members in place and never extracts, executes or uploads their contents.
"""

import argparse
import hashlib
import json
import math
import os
import re
import stat
import unicodedata
from pathlib import Path, PureWindowsPath
from zipfile import ZIP_STORED, ZipFile

if __package__:
    from . import grid_plan as gp
    from . import plan
else:
    import grid_plan as gp
    import plan

SEAL = "SHA256.json"
EXCLUDED = {".writer", "PAUSE", SEAL}
TOTALS = {
    "original_tuning": 90,
    "additional_tuning": 9,
    "tuning": 99,
    "early_qualification": 24,
    "completed": 123,
    "new_completed": 33,
    "paired_checks": 16,
    "formal": 0,
    "calibration": 0,
    "ode": 0,
}


def _sha(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def _check_names(names):
    """Reject ambiguous or nonportable names, including Windows drive and device names."""
    seen = set()
    for name in names:
        path = PureWindowsPath(name)
        key = unicodedata.normalize("NFC", name).casefold()
        if (
            not path.parts
            or path.anchor
            or path.as_posix() != name
            or re.search(r'[\x00-\x1f<>:"|?*\\]', name)
            or any(
                s == ".." or s.endswith((" ", ".")) or PureWindowsPath(s).is_reserved()
                for s in path.parts
            )
            or key in seen
        ):
            raise ValueError(f"Unsafe or duplicate return path: {name!r}")
        seen.add(key)
    for name in seen:
        if any(p.as_posix() in seen for p in PureWindowsPath(name).parents):
            raise ValueError("An archive member also names a directory")


def _linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def _files(root):
    if _linked(root) or not root.is_dir():
        raise ValueError("Expected a regular return directory")
    paths = {}

    def walk(parent):
        for path in parent.iterdir():
            if _linked(path):
                raise ValueError("Links are not portable evidence")
            if path.is_dir():
                walk(path)
            elif path.is_file():
                paths[path.relative_to(root).as_posix()] = path
            else:
                raise ValueError("Unexpected filesystem entry")

    walk(root)
    _check_names(paths)
    # Only the top-level transient controls and seal are excluded.
    return {name: paths[name] for name in sorted(paths) if name not in EXCLUDED}


def assets(root):
    """Return the hash map used by the controller, including original/.writer if present."""
    result = {}
    for name, path in _files(root).items():
        with path.open("rb") as stream:
            result[name] = _sha(stream)
    return result


def _mapping(data):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Duplicate JSON field")
        return obj

    obj = json.loads(data, object_pairs_hook=unique)
    if not isinstance(obj, dict):
        raise TypeError("Expected a JSON object")
    return obj


def _closeout(manifest, read):
    """Use the same checks for an on-disk return and its portable copy."""
    if "repair.json" in manifest:
        from cuda_resume import portable

        return portable(manifest, read)
    required = {
        "identity.json",
        "plan.json",
        "selection.json",
        "summary.json",
        "REVIEW.md",
        "original/identity.json",
        "original/plan.json",
        "original/selection.json",
        "original/inputs.json",
        "boundary/report-zh.md",
        "boundary/partial-files.json",
        "boundary/tuning.csv",
    }
    old = plan.tuning()
    inventory = gp.inventory()
    new = inventory["tasks"]
    required.update(f"original/inputs/{t['model']}-{t['replicate']}.npz" for t in old + new)
    if not required.issubset(manifest) or EXCLUDED.intersection(manifest):
        raise ValueError("Missing or invalid return assets")

    # Metadata can differ in the final bit of the coefficient scaling across libm implementations.
    saved_plan = _mapping(read("plan.json"))
    for expected, actual in zip(new, saved_plan["tasks"], strict=True):
        if "step_size" in expected and math.isclose(
            actual["step_size"], expected["step_size"], rel_tol=1e-15
        ):
            expected["step_size"] = actual["step_size"]
    summary = _mapping(read("summary.json"))
    original = _mapping(read("original/identity.json"))
    identity = _mapping(read("identity.json"))
    paused = _mapping(read("original/selection.json"))
    lock = _mapping(read("selection.json"))
    if (
        original.get("identity") != plan.VERSION
        or original.get("commit") != gp.BASE_COMMIT
        or paused.get("version") != plan.VERSION
        or paused.get("review") != gp.ORIGINAL_REVIEW
        or paused.get("selected") != gp.ORIGINAL_WINNERS
        or not paused.get("binding")
        or not lock.get("binding")
        or lock["binding"] == paused["binding"]
        or identity.get("identity") != gp.VERSION
        or not identity.get("commit")
        or summary.get("commit") != identity["commit"]
        or summary.get("original_commit") != gp.BASE_COMMIT
        or summary.get("original_binding") != paused["binding"]
        or saved_plan != inventory
        or summary.get("identity") != gp.VERSION
        or summary.get("status") != "stopped_for_review"
        or summary.get("automatic_release") is not False
        or any(type(summary.get(k)) is not int or summary[k] != v for k, v in TOTALS.items())
        or summary.get("selection_sha256") != manifest["selection.json"]
        or summary.get("selected") != lock.get("selected")
        or summary.get("binding") != lock.get("binding")
    ):
        raise ValueError("Expected a complete continuation from the paused Windows stage")
    gp.checks(lock)
    rows = summary.get("records")
    if not isinstance(rows, list) or len(rows) != TOTALS["completed"]:
        raise ValueError("Invalid continuation record count")
    receipts = {
        k for k in manifest if k.startswith(("runs/", "original/runs/")) and k.endswith("/receipt.json")
    }
    for i, (task, row) in enumerate(zip(old + new, rows, strict=True)):
        if row["id"] != task["id"] or not re.fullmatch(r"attempt-\d{3,}", row["attempt"]):
            raise ValueError("Unexpected task or attempt in summary")
        prefix = "original/" if i < len(old) else ""
        attempt = f"{prefix}runs/{task['id']}/{row['attempt']}/"
        marker = attempt + "receipt.json"
        if marker not in receipts or manifest[marker] != row.get("receipt_sha256"):
            raise ValueError(f"Missing or inconsistent task receipt: {marker}")
        receipts.remove(marker)
        receipt = _mapping(read(marker))
        files = receipt["files"]
        input_name = f"original/inputs/{task['model']}-{task['replicate']}.npz"
        if (
            receipt["status"] != "completed"
            or receipt["binding"] != (paused["binding"] if i < len(old) else lock["binding"])
            or receipt["exit_code"] != 0
            or receipt["task"]["id"] != task["id"]
            or receipt["task"]["input_sha256"] != manifest[input_name]
            or not {"task.json", "work/path.npz", "work/result.json"}.issubset(files)
            or any(
                manifest.get(attempt + name) != digest or digest is None
                for name, digest in files.items()
            )
        ):
            raise ValueError(f"Unverified task evidence: {marker}")
    if receipts:
        raise ValueError("Unaccounted attempt receipts")
    return summary


def verify_manifest(root):
    actual = assets(root)
    if not (root / SEAL).is_file() or _mapping((root / SEAL).read_bytes()) != actual:
        raise ValueError("The return tree differs from its SHA256.json")
    return _closeout(actual, lambda name: (root / name).read_bytes())


def verify(filename, *, check_root=None):
    """Optionally check the existing ZIP against a freshly verified source tree."""
    if _linked(filename) or not filename.is_file():
        raise ValueError("Expected a regular archive file")
    with ZipFile(filename) as z:
        names = z.namelist()
        _check_names(names)
        for entry in z.infolist():
            kind = stat.S_IFMT(entry.external_attr >> 16)
            if (
                entry.orig_filename != entry.filename
                or entry.is_dir()
                or kind not in (0, stat.S_IFREG)
                or entry.external_attr
                & (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_DIRECTORY)
                or entry.compress_type != ZIP_STORED
            ):
                raise ValueError("Expected only regular, stored ZIP members")
        if SEAL not in names:
            raise ValueError("No SHA256.json")
        raw = z.read(SEAL)
        manifest = _mapping(raw)
        if set(names) != set(manifest) | {SEAL} or SEAL in manifest:
            raise ValueError("Archive members differ from manifest")
        for name, value in manifest.items():
            with z.open(name) as stream:
                if _sha(stream) != value:
                    raise ValueError(f"Invalid archive digest: {name}")
        _closeout(manifest, z.read)
        if check_root is not None:
            verify_manifest(check_root)
            if raw != (check_root / SEAL).read_bytes():
                raise ValueError("The archive belongs to a different return tree")
    with filename.open("rb") as stream:
        return {"bytes": filename.stat().st_size, "sha256": _sha(stream), "files": len(names)}


def pack(root, destination):
    if (
        destination.resolve().is_relative_to(root.resolve())
        or os.path.lexists(destination)
        or (root / "PAUSE").exists()
    ):
        raise ValueError("Supply a new ZIP outside a completed, unpaused return tree")
    verify_manifest(root)
    paths = _files(root)
    paths[SEAL] = root / SEAL
    tmp = destination.with_name(destination.name + ".partial")
    with ZipFile(tmp, "x", compression=ZIP_STORED, allowZip64=True) as z:
        for name, path in sorted(paths.items()):
            z.write(path, name)
    status = verify(tmp, check_root=root)
    if (root / "PAUSE").exists():
        raise ValueError("Paused before archive publication")
    # Never replace an existing destination, even if another process just created it.
    if os.name == "nt":
        os.rename(tmp, destination)
    else:
        os.link(tmp, destination)
        tmp.unlink()
    return status


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--root", type=Path, help="Create a new ZIP from this closed return")
    mode.add_argument("--check-root", type=Path, help="Compare an existing ZIP with this return")
    a = p.parse_args()
    result = pack(a.root, a.archive) if a.root else verify(a.archive, check_root=a.check_root)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
