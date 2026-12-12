"""Synthetic 90 + 9 + 24 transport fixtures. No sampler or experiment inputs."""

import hashlib
import json
import stat
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile, ZipInfo

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/first_use_v21"))
import grid_plan as gp
import grid_return as transport
import plan


def put(path, value):
    path.parent.mkdir(exist_ok=True, parents=True)
    data = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True).encode()
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def tree(tmp_path):
    root = tmp_path / "mock"
    stage = gp.inventory()
    selected = gp.ORIGINAL_WINNERS
    policy = []
    for c in sorted(plan.CANDIDATES["rwm"] + gp.ADDED):
        score = 10 - abs(c - 4)
        policy.append(
            {
                "coefficient": c,
                "model_esjd": {"logistic": score},
                "score": score,
                "eligible": True,
                "stalled": [],
            }
        )
    selection = {
        "version": gp.VERSION,
        "review": [],
        "binding": "test",
        "selected": selected,
        "grid": {"logistic": {"rwm": policy}},
    }
    put(root / "identity.json", {"identity": gp.VERSION, "commit": "fixture"})
    put(root / "original/identity.json", {"identity": plan.VERSION, "commit": gp.BASE_COMMIT})
    put(root / "plan.json", stage)
    put(root / "original/plan.json", {"identity": plan.VERSION})
    put(
        root / "original/selection.json",
        {
            "version": plan.VERSION,
            "review": gp.ORIGINAL_REVIEW,
            "selected": gp.ORIGINAL_WINNERS,
            "binding": "old",
        },
    )
    put(root / "original/inputs.json", {})
    for name in (
        ".writer",
        "original/.writer",
        "boundary/report-zh.md",
        "boundary/tuning.csv",
        "boundary/partial-files.json",
        "REVIEW.md",
    ):
        put(root / name, b"fixture")
    records = []
    for i, task in enumerate(plan.tuning() + stage["tasks"]):
        npz = put(root / "original/inputs" / f"{task['model']}-{task['replicate']}.npz", b"simulated")
        prefix = root / "original" if i < 90 else root
        attempt = prefix / "runs" / task["id"] / "attempt-001"
        files = {
            name: put(attempt / name, b"synthetic")
            for name in ("task.json", "work/path.npz", "work/result.json")
        }
        receipt = {
            "task": {**task, "input_sha256": npz},
            "binding": "old" if i < 90 else "test",
            "status": "completed",
            "exit_code": 0,
            "files": files,
        }
        records.append(
            {
                "id": task["id"],
                "attempt": "attempt-001",
                "receipt_sha256": put(attempt / "receipt.json", receipt),
            }
        )
    summary = {
        "commit": "fixture",
        "original_commit": gp.BASE_COMMIT,
        "original_binding": "old",
        "identity": gp.VERSION,
        "status": "stopped_for_review",
        "original_tuning": 90,
        "additional_tuning": 9,
        "tuning": 99,
        "early_qualification": 24,
        "completed": 123,
        "new_completed": 33,
        "paired_checks": 16,
        "automatic_release": False,
        "calibration": 0,
        "formal": 0,
        "ode": 0,
        "binding": "test",
        "selected": selected,
        "selection_sha256": put(root / "selection.json", selection),
        "records": records,
    }
    put(root / "summary.json", summary)
    put(root / "SHA256.json", transport.assets(root))
    return root


def test_standalone_pack_verify_and_compare(tree, tmp_path):
    out = tmp_path / "mock.zip"
    command = [sys.executable, "-B", transport.__file__, str(out)]
    packed = json.loads(subprocess.check_output(command + ["--root", str(tree)]))
    assert packed == json.loads(subprocess.check_output(command))
    assert packed == json.loads(subprocess.check_output(command + ["--check-root", str(tree)]))
    with ZipFile(out) as z:
        assert (packed["files"], packed["bytes"], packed["sha256"]) == (
            len(z.namelist()),
            out.stat().st_size,
            hashlib.sha256(out.read_bytes()).hexdigest(),
        )
        assert "original/.writer" in z.namelist() and ".writer" not in z.namelist()
        assert z.read("SHA256.json") == (tree / "SHA256.json").read_bytes()
    with pytest.raises(ValueError):
        transport.pack(tree, out)
    with pytest.raises(ValueError):
        transport.pack(tree, tree / "inside.zip")
    put(tree / "REVIEW.md", b"new")
    with pytest.raises(ValueError):
        transport.verify(out, check_root=tree)
    put(tree / "SHA256.json", transport.assets(tree))
    with pytest.raises(ValueError, match="different"):
        transport.verify(out, check_root=tree)


def test_incomplete_control_and_stale_partial(tree, tmp_path):
    put(tree / "PAUSE", b"")
    out = tmp_path / "mock.zip"
    with pytest.raises(ValueError, match="unpaused"):
        transport.pack(tree, out)
    (tree / "PAUSE").unlink()
    partial = tmp_path / "mock.zip.partial"
    put(partial, b"retained")
    with pytest.raises(FileExistsError):
        transport.pack(tree, out)
    assert not out.exists() and partial.read_bytes() == b"retained"
    put(tree / "boundary/tuning.csv", b"corrupted")
    with pytest.raises(ValueError):
        transport.pack(tree, out)


def test_mixed_or_invalid_receipts(tree):
    manifest = transport.assets(tree)
    clean = json.loads((tree / "summary.json").read_bytes())
    for change in (
        {"identity": plan.VERSION},
        {"status": "paused"},
        {"completed": 114},
        {"formal": True},
        {"paired_checks": 14},
        {"automatic_release": True},
        {"selected": {}},
        {"records": clean["records"][::-1]},
        {"binding": "fake"},
    ):
        summary = {**clean, **change}

        def read(name, summary=summary):
            if name == "summary.json":
                return json.dumps(summary).encode()
            return (tree / name).read_bytes()

        with pytest.raises(ValueError):
            transport._closeout(manifest, read)
    receipt = next((tree / "original/runs").rglob("receipt.json"))
    put(receipt, b"different")
    put(tree / "SHA256.json", transport.assets(tree))
    with pytest.raises(ValueError, match="receipt"):
        transport.verify_manifest(tree)


def test_tampered_archive(tree, tmp_path):
    good = tmp_path / "good.zip"
    bad = tmp_path / "bad.zip"
    transport.pack(tree, good)
    with ZipFile(good) as z, ZipFile(bad, "x") as target:
        for name in z.namelist():
            target.writestr(name, b"tampered" if name == "original/.writer" else z.read(name))
    with pytest.raises(ValueError, match="digest"):
        transport.verify(bad)


@pytest.mark.parametrize(
    "bad",
    [
        "../x",
        "x/../y",
        "C:/x",
        "/a",
        "./a",
        "x:f",
        "x\\y",
        "sub/nul.txt",
        "a./b",
        "a /b",
        "q?",
        "a//b",
        "a/",
        "con",
        "sub/AUX",
    ],
)
def test_reject_unportable_names(tmp_path, bad):
    out = tmp_path / "unsafe.zip"
    with ZipFile(out, "x") as target:
        target.writestr(bad, b"unsafe")
    with pytest.raises(ValueError, match="Unsafe"):
        transport.verify(out)


def test_aliases_links_and_duplicate_manifest(tmp_path):
    with pytest.raises(ValueError):
        transport._check_names(["sub/x", "sub/X"])
    with pytest.raises(ValueError):
        transport._check_names(["sub/x", "SUB"])
    with pytest.raises(ValueError):
        transport._mapping(b'{"field":0,"field":1}')
    out = tmp_path / "link.zip"
    with ZipFile(out, "x") as target:
        item = ZipInfo("link")
        item.create_system = 3
        item.external_attr = (stat.S_IFLNK | 0o777) << 16
        target.writestr(item, b"elsewhere")
    with pytest.raises(ValueError, match="regular"):
        transport.verify(out)
    link = tmp_path / "alias"
    try:
        link.symlink_to(out)
    except (OSError, NotImplementedError):
        return
    with pytest.raises(ValueError, match="Links"):
        transport.assets(tmp_path)


def test_resealed_missing_trajectory_and_duplicate_receipt(tree):
    example = next((tree / "runs").rglob("receipt.json"))
    extra = example.parent.parent / "attempt-002" / "receipt.json"
    put(extra, example.read_bytes())
    put(tree / "SHA256.json", transport.assets(tree))
    with pytest.raises(ValueError, match="Unaccounted"):
        transport.verify_manifest(tree)
    extra.unlink()
    (example.parent / "work/path.npz").unlink()
    put(tree / "SHA256.json", transport.assets(tree))
    with pytest.raises(ValueError, match="Unverified"):
        transport.verify_manifest(tree)


def test_original_writer_optional_and_rounding(tree):
    import math

    (tree / "original/.writer").unlink()
    stage = gp.inventory()
    task = stage["tasks"][0]
    task["step_size"] = math.nextafter(task["step_size"], 0.0)
    put(tree / "plan.json", stage)
    put(tree / "SHA256.json", transport.assets(tree))
    assert transport.verify_manifest(tree)["completed"] == 123
    task["step_size"] *= 1.01
    put(tree / "plan.json", stage)
    put(tree / "SHA256.json", transport.assets(tree))
    with pytest.raises(ValueError, match="complete"):
        transport.verify_manifest(tree)


def test_reject_resealed_cross_campaign_receipt(tree):
    summary = json.loads((tree / "summary.json").read_bytes())
    row = summary["records"][90]
    marker = tree / "runs" / row["id"] / row["attempt"] / "receipt.json"
    receipt = json.loads(marker.read_bytes())
    row["receipt_sha256"] = put(marker, {**receipt, "binding": "old"})
    put(tree / "summary.json", summary)
    put(tree / "SHA256.json", transport.assets(tree))
    with pytest.raises(ValueError, match="Unverified"):
        transport.verify_manifest(tree)
