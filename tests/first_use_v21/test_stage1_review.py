"""Independent planning counts and synthetic transport. No native sampling."""

import hashlib
import json
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/first_use_v21"))
import stage1_receive as receive
import stage1_review as cost


def test_complete_prices_match_original_forecast():
    r = cost.review()
    assert r["rounded_report_only"] and not r["automatic_release"]
    assert (r["n_slow"], r["n_fast"]) == (13, 3)
    assert r["paid_seconds"] == pytest.approx(3506.07)
    full = r["scenarios"]["full"]
    assert full["calls"] == 10456
    assert full["base"] == pytest.approx(214.91135, abs=0.00001)
    assert full["stress"] == pytest.approx(333.89997, abs=0.00001)
    assert full["required_hours"] == pytest.approx(418.59235, abs=0.00001)
    assert r["full_direct_only"]["required_hours"] > cost.HOURS
    assert r["proposed_extra_25pct_capacity_hours"] < cost.HOURS
    assert r["per_call_stress_max"] < cost.LIMIT - cost.PAID / 3600
    for key in ("stress", "base"):
        lo, hi = r["rounding_bounds"]
        assert lo[key] <= full[key] <= hi[key] and hi[key] - lo[key] < 0.02


def test_no_formal_replicate_or_device_selection():
    full = cost.remaining()
    short = cost.candidates(full)["three_fixed_endpoints"]
    assert len(short) == len({r["id"] for r in short}) == 7824
    formal = [r for r in short if r["category"] == "formal"]
    assert Counter(r["kernel"] for r in formal) == {"rwm": 4032, "mala": 2112, "nuts": 64}
    assert Counter(r["budget"] for r in formal) == {256: 512, 1024: 4768, 4096: 928}
    keep = {r["id"] for r in short}
    for r in full:
        if r["id"] not in keep:
            assert r["model"] in cost.inventory.GAUSSIAN and r["kernel"] == "mala"
            assert r["category"] != "technical"
            assert not (r["phase"] == "formal" and r["arm"] == "sequential")
    cells = defaultdict(set)
    for r in formal:
        cells[r["model"], r["budget"], r["kernel"], r["device"], r["arm"]].add(r["replicate"])
    assert all(reps == set(range(1, 33)) for reps in cells.values())
    for m, dev in product(cost.inventory.COSTS, ("cpu", "cuda")):
        key = (f"g32_m{m}", 1024, "rwm", dev)
        assert all(key + (a,) in cells for a in cost.inventory.MAIN)
        ma = {k[-1] for k in cells if k[:4] == (f"g32_m{m}", 1024, "mala", dev)}
        assert ma == ({"sequential", "w4", "w32", "w64"} if m in (256, 65536) else {"sequential"})


def test_no_duplicate_qualification():
    checks = [r for r in cost.remaining() if cost.gate26(r)]
    paid = [
        r
        for r in cost.inventory.tasks()
        if r["phase"] == "early" and r["model"] == "g64" and r["kernel"] == "mala"
    ]
    assert len(checks) == 26 and len(paid) == 6
    actual = Counter((r["model"], r["device"], r["replicate"], r["arm"]) for r in checks + paid)
    assert actual == Counter(
        product(("g16", "g64"), ("cpu", "cuda"), (1, 2), ("sequential", "w4", "w32", "w64"))
    )


def test_incomplete_prices_rejected():
    with pytest.raises(ValueError):
        cost.remaining(dict(list(cost.MEASURED.items())[:-1]))


def test_bad_private_input_leaves_directory_untouched(tmp_path):
    archive = tmp_path / "wrong.zip"
    archive.write_bytes(b"not the pinned return")
    with pytest.raises(ValueError, match="SHA-256"):
        receive.receive(archive, tmp_path / "absent", archive)
    assert not (tmp_path / "absent").exists()


def test_synthetic_receipt_accounting():
    paid = [
        {"id": f"t{i}", "worker_seconds": (cost.PAID - 1.90 - sum(cost.MEASURED.values())) / 99}
        for i in range(99)
    ]
    for task in receive.phase1.checks():
        key = tuple(task[k] for k in ("model", "device", "kernel", "arm"))
        paid.append({"id": task["id"], "worker_seconds": cost.MEASURED[key]})
    report = {
        "commit": receive.COMMIT,
        "completed": 123,
        "recorded_attempts": 124,
        "paired_checks": 16,
        "failed_attempts": [{"worker_seconds": 1.90}],
        "previous_incomplete_attempts": [],
        "automatic_release": False,
        "known_worker_seconds": cost.PAID,
        "records": paid,
        "audit": {
            "checked_transitions": 755712,
            "acceptance_mismatches": 0,
            "rejection_self_transition_mismatches": 0,
            "max_normalized_error": 0.01802,
        },
    }
    assert not receive.checked_summary(report)["rounded_report_only"]
    report["known_worker_seconds"] -= 1.90
    with pytest.raises(ValueError, match="Failure cost"):
        receive.checked_summary(report)


def test_staged_archive_and_replay(tmp_path, monkeypatch):
    archive = tmp_path / "fixture.zip"
    items = {n: b"{}" for n in receive.PIN}
    items["prior/original/.writer"] = b"0"
    with ZipFile(archive, "x") as z:
        for name, data in items.items():
            z.writestr(name, data)
    status = {"sha256": receive.phase1.sha(archive), "files": len(items)}
    monkeypatch.setattr(receive, "ZIP_SHA", status["sha256"])
    monkeypatch.setattr(receive, "ZIP_BYTES", archive.stat().st_size)
    monkeypatch.setattr(receive, "ZIP_MEMBERS", len(items))
    monkeypatch.setattr(receive, "PIN", {k: hashlib.sha256(v).hexdigest() for k, v in items.items()})
    monkeypatch.setattr(receive.grid_return, "verify", lambda *a, **kw: status)
    monkeypatch.setattr(receive, "checked_summary", lambda s: {"synthetic": True})

    def replay(root, rscript):
        assert (root / "prior/original/.writer").read_bytes() == b"0"
        return {
            "new_sampler_calls": 0,
            "verified": 123,
            "paired_checks": 16,
            "tasks": [{"fresh_r": True}] * 123,
        }

    monkeypatch.setattr(receive.cuda_resume, "replay", replay)
    dest = tmp_path / "out"
    assert receive.receive(archive, dest, archive)["verified"] == 123
    assert json.loads((dest / "full-precision-prices.json").read_bytes()) == {"synthetic": True}
    with pytest.raises(ValueError, match="new output"):
        receive.receive(archive, dest, archive)
