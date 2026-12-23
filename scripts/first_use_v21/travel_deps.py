"""A missing Pyro can be provided without installing into the previous workstation venv."""

import hashlib
import os
import subprocess
import sys
import tempfile
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

LOCK = Path(__file__).with_name("travel_pyro.txt")


def native():
    try:
        return version("pyro-ppl")
    except PackageNotFoundError:
        return None


def wheels(directory):
    expected = {}
    for line in LOCK.read_text(encoding="ascii").splitlines():
        spec, digest = line.split(" --hash=sha256:")
        expected[spec.replace("==", "-")] = digest
    if directory.is_symlink() or getattr(directory, "is_junction", lambda: False)():
        raise ValueError("Linked dependency directory")
    result = []
    for p in sorted(directory.iterdir()):
        if not p.is_file() or p.is_symlink() or p.suffix != ".whl":
            raise ValueError("Unexpected dependency file")
        key = "-".join(p.name.split("-")[:2])
        if hashlib.sha256(p.read_bytes()).hexdigest() != expected.pop(key, None):
            raise ValueError("Unexpected Pyro dependency or checksum")
        result.append(str(p.resolve()))
    if expected or len(result) != 5:
        raise ValueError("Incomplete Pyro wheel set")
    return result


def prepare(parent, *, allow_download):
    """Only fetch a complete new set prior to the first issue. Fail closed on drift."""
    directory = parent / "travel-pyro-1.9.2"
    installed = native()
    if installed not in (None, "1.9.2"):
        raise ValueError("Unexpected existing Pyro. Preserve the original installation")
    if installed is None:
        if not directory.exists() and allow_download:
            staging = Path(tempfile.mkdtemp(dir=parent, prefix="travel-pyro-new-"))
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "pip",
                    "--isolated",
                    "download",
                    "--disable-pip-version-check",
                    "--retries",
                    "2",
                    "--timeout",
                    "45",
                    "--only-binary=:all:",
                    "--no-deps",
                    "--require-hashes",
                    "--index-url",
                    "https://pypi.org/simple",
                    "--dest",
                    str(staging),
                    "-r",
                    str(LOCK),
                ],
                check=True,
            )
            wheels(staging)
            staging.rename(directory)
        paths = wheels(directory)
        # Scope the import path to the NUTS processes, not RWM, MALA or the OS.
        os.environ["PB21_NUTS_WHEELS"] = str(directory)
    else:
        paths = []
        os.environ.pop("PB21_NUTS_WHEELS", None)
    code = (
        "import sys; sys.path[:0]=sys.argv[1:]; import pyro; from pyro.infer.mcmc import NUTS,MCMC; "
        "print(pyro.__version__)"
    )
    value = subprocess.check_output(
        [sys.executable, "-B", "-c", code, *paths], text=True
    ).strip()
    if value != "1.9.2":
        raise RuntimeError("Pyro import or version mismatch")
    return {
        "version": value,
        "mode": "verified_wheels" if paths else "original",
        "lock_sha256": hashlib.sha256(LOCK.read_bytes()).hexdigest(),
    }


def activate():
    if "PB21_NUTS_WHEELS" in os.environ:
        directory = Path(os.environ["PB21_NUTS_WHEELS"])
        sys.path[:0] = wheels(directory)
