"""Exercise the installed loader without compiling or running a sampler."""

import hashlib
import os
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/first_use_v21"))
import travel_template as template


@pytest.fixture(scope="module")
def raw():
    return (
        Path(find_spec("torch").origin).parent
        / "_inductor/kernel/templates/cutedsl_mm_grouped.py.jinja"
    ).read_bytes()


def test_windows_signature_and_normalized_content(raw):
    lf = raw.replace(b"\r\n", b"\n")
    crlf = lf.replace(b"\n", b"\r\n")
    mac = template._fingerprint(lf, windows=False)
    win = template._fingerprint(crlf, windows=True)
    assert (mac["gbk_offset"], win["gbk_offset"]) == (604, 618)
    assert win["gbk_byte"] == "0x94"
    assert mac["normalized_sha256"] == win["normalized_sha256"]
    assert mac["raw_sha256"] != win["raw_sha256"]
    with pytest.raises(ValueError, match="location"):
        template._fingerprint(lf, windows=True)
    with pytest.raises(ValueError, match="content changed"):
        template._fingerprint(crlf + b" ", windows=True)
    with pytest.raises(ValueError, match="decoding failure"):
        template._fingerprint(b"plain ASCII", windows=True)


def test_real_loader_in_isolated_utf8_child(raw, monkeypatch):
    monkeypatch.setenv("PYTHONUTF8", "0")
    before = dict(os.environ)
    assert template.environment() == {**before, "PYTHONUTF8": "1"}
    report = template.probe()
    assert report["raw_sha256"] == hashlib.sha256(raw).hexdigest()
    assert report["normalized_sha256"] == template.NORMALIZED_SHA256
    assert report["loader_verified"] is True
    assert report["utf8_mode"] == 1 and report["default_encoding"] == "utf-8"
    assert report == template.probe()
    assert dict(os.environ) == before


def test_child_rejects_utf8_disabled_even_with_utf8_stdio():
    result = subprocess.run(
        [sys.executable, "-B", "-X", "utf8=0", template.__file__, "--child"],
        env={**template.environment(), "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        check=False,
    )
    assert result.returncode != 0
    assert b"requires Python UTF-8 mode" in result.stderr
