"""Create or verify a private stage-one return after the controller has stopped.

This module never uploads, removes, extracts or executes an archive.
"""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path, PureWindowsPath
from zipfile import ZipFile, ZIP_STORED

from plan import VERSION, tuning, checks


def digest(f):
    h = sha256()
    for part in iter(lambda: f.read(1 << 20), b""):
        h.update(part)
    return h.hexdigest()


def closeout(summary):
    expected = [t["id"] for t in tuning() + checks()]
    if (
        summary["identity"] != VERSION
        or summary["completed"] != 114
        or summary["status"] != "stopped_for_review"
        or summary["automatic_release"] is not False
        or any(summary[k] != 0 for k in ("calibration", "formal", "ode"))
        or [r["id"] for r in summary["records"]] != expected
    ):
        raise ValueError("No complete native phase-one receipt")


def verify(filename):
    with ZipFile(filename) as z:
        names = z.namelist()
        if len(names) != len(set(n.casefold() for n in names)):
            raise ValueError("Duplicate archive members")
        for name in names:
            path = PureWindowsPath(name)
            if path.drive or path.root or ".." in path.parts or path.as_posix() != name or ":" in name:
                raise ValueError("Unsafe relative name")
        manifest = json.loads(z.read("SHA256.json"))
        if set(names) != set(manifest) | {"SHA256.json"}:
            raise ValueError("Archive members differ from manifest")
        closeout(json.loads(z.read("summary.json")))
        for name, value in manifest.items():
            with z.open(name) as f:
                if digest(f) != value:
                    raise ValueError(f"Invalid archive digest: {name}")
    with filename.open("rb") as f:
        return {"bytes": filename.stat().st_size, "sha256": digest(f), "files": len(names)}


def pack(root, destination):
    if root.is_symlink() or root.resolve() in destination.resolve().parents or destination.exists():
        raise ValueError("Provide a new archive outside the return tree")
    if any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("Linked evidence is not portable")
    names = {
        p.relative_to(root).as_posix(): p
        for p in root.rglob("*")
        if p.is_file() and p.name not in (".writer", "PAUSE")
    }
    manifest = json.loads(names["SHA256.json"].read_bytes())
    if set(names) != set(manifest) | {"SHA256.json"}:
        raise ValueError("Tree changed after the stage closed")
    closeout(json.loads(names["summary.json"].read_bytes()))
    tmp = destination.with_name(destination.name + ".partial")
    with ZipFile(tmp, "x", compression=ZIP_STORED, allowZip64=True) as z:
        for name, path in sorted(names.items()):
            z.write(path, name)
    status = verify(tmp)
    if destination.exists():
        raise FileExistsError(destination)
    os.rename(tmp, destination)
    return status


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("--root", type=Path, help="omit to only check an existing ZIP")
    a = p.parse_args()
    print(json.dumps(pack(a.root, a.archive) if a.root is not None else verify(a.archive)))
