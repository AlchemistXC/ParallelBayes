"""Read the pinned Inductor template in a separate UTF-8 Python process."""

import codecs
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

NAME = "cutedsl_mm_grouped"
NORMALIZED_SHA256 = "b571f8613228bcfbdd605daac861cf66059fbc289613b251befb63d88d1fbeea"


def environment():
    """Use this copy for the probe and Inductor workers only."""
    return {**os.environ, "PYTHONUTF8": "1"}


def _fingerprint(raw, *, windows):
    # The Windows wheel uses CRLF. Check the actual bytes at the reported
    # failure before normalizing line endings for comparison across wheels.
    try:
        raw.decode("gbk")
    except UnicodeDecodeError as exc:
        offset = exc.start
    else:
        raise ValueError("Expected a GBK decoding failure")
    expected_offsets = (618,) if windows else (604, 618)
    if offset not in expected_offsets or raw[offset] != 0x94:
        raise ValueError("Unexpected GBK failure location or byte")
    normalized = raw.replace(b"\r\n", b"\n")
    digest = hashlib.sha256(normalized).hexdigest()
    if digest != NORMALIZED_SHA256:
        raise ValueError("Inductor template content changed")
    return {
        "template": NAME,
        "gbk_offset": offset,
        "gbk_byte": "0x94",
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "normalized_sha256": digest,
    }


def _inspect():
    if sys.flags.utf8_mode != 1:
        raise RuntimeError("Inductor child requires Python UTF-8 mode")
    import torch

    path = (
        Path(torch.__file__).parent
        / "_inductor"
        / "kernel"
        / "templates"
        / f"{NAME}.py.jinja"
    )
    raw = path.read_bytes()
    report = _fingerprint(raw, windows=sys.platform == "win32")
    expected = raw.decode("utf-8").replace("\r\n", "\n")
    with open(path) as stream:
        encoding = codecs.lookup(stream.encoding).name
        if encoding != "utf-8" or stream.read() != expected:
            raise ValueError("Default template decoding differs from UTF-8")

    from torch._inductor.kernel.mm_common import load_kernel_template

    if load_kernel_template(NAME) != expected:
        raise ValueError("Inductor loaded different template text")
    return dict(
        report,
        torch=str(torch.__version__),
        utf8_mode=sys.flags.utf8_mode,
        default_encoding=encoding,
        loader_verified=True,
    )


def probe():
    """Keep torch imports, template loading and UTF-8 mode out of the controller."""
    return json.loads(
        subprocess.check_output(
            [sys.executable, "-B", str(Path(__file__).resolve()), "--child"],
            env=environment(),
        )
    )


if __name__ == "__main__":
    result = _inspect() if sys.argv[1:] == ["--child"] else probe()
    print(json.dumps(result, sort_keys=True))
