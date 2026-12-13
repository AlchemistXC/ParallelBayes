"""Check the pinned 99e4361 Windows return offline and replay without launching a sampler."""

import argparse
import json
import math
import shutil
from pathlib import Path
from zipfile import ZipFile

import cuda_resume
import grid_return
import phase1
import stage1_review

COMMIT = "99e4361362caf888be7d8333e32af175f72d5e9b"
ZIP_BYTES = 1477232866
ZIP_MEMBERS = 1761
ZIP_SHA = "6a826687664f3122bfe763a6a85a42a8594a956ac2821b1ed743501cefbf7b2e"
PIN = {
    "REVIEW.md": "40ea2ce3baf4f847dccbc3766555f5021400649bf4fe34bdff4cf28d2ae9a690",
    "summary.json": "5d5e705596b3c52fbbe1738b01d52e712c345ed817e4836b072261ccea6df3e6",
    "SHA256.json": "3fb0a2eb3801ca615e2a9cf50c736995fc9439788870b8757ae8cc9bc767ee5b",
}


def checked_summary(summary):
    if (
        summary["commit"] != COMMIT
        or summary["completed"] != 123
        or summary["recorded_attempts"] != 124
        or summary["paired_checks"] != 16
        or len(summary["failed_attempts"]) != 1
        or summary["previous_incomplete_attempts"]
        or summary["automatic_release"] is not False
        or summary["audit"]["checked_transitions"] != 755712
        or summary["audit"]["acceptance_mismatches"]
        or summary["audit"]["rejection_self_transition_mismatches"]
        or not 0 <= summary["audit"]["max_normalized_error"] <= 1
    ):
        raise ValueError("Published stop and attempt totals differ")
    records = summary["records"]
    raw = {t["id"]: t["worker_seconds"] for t in records}
    if len(raw) != 123 or len(records) != 123:
        raise ValueError("Duplicate or missing tasks")
    measured = {(t["model"], t["device"], t["kernel"], t["arm"]): raw[t["id"]] for t in phase1.checks()}
    if any(abs(measured[k] - v) > 0.005001 for k, v in stage1_review.MEASURED.items()):
        raise ValueError("Recorded prices differ from rounded report")
    seconds = math.fsum(raw.values()) + summary["failed_attempts"][0]["worker_seconds"]
    if abs(seconds - stage1_review.PAID) > 0.025001 or not math.isclose(
        seconds, summary["known_worker_seconds"], rel_tol=1e-12
    ):
        raise ValueError("Failure cost or total time differs")
    return stage1_review.review(measured, seconds)


def receive(archive, destination, rscript):
    if (
        not archive.is_file()
        or archive.is_symlink()
        or archive.stat().st_size != ZIP_BYTES
        or phase1.sha(archive) != ZIP_SHA
    ):
        raise ValueError("Expected the original stage1-cuda1-private.zip matching the Windows SHA-256")
    if destination.exists() or destination.is_symlink() or not rscript.is_file():
        raise ValueError("Use a new output directory and an existing trusted local Rscript")
    status = grid_return.verify(archive)
    if status["files"] != ZIP_MEMBERS or status["sha256"] != ZIP_SHA:
        raise ValueError("Member count or ZIP changed")
    destination.mkdir(mode=0o700)
    root = destination / "evidence"
    root.mkdir()
    with ZipFile(archive) as z:
        # The transport validator has rejected links, name collisions and unsafe paths.
        for name in z.namelist():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with z.open(name) as src, path.open("xb") as dst:
                shutil.copyfileobj(src, dst)
    grid_return.verify(archive, check_root=root)
    if any(phase1.sha(root / name) != h for name, h in PIN.items()):
        raise ValueError("Unexpected Windows review, summary or seal")
    prices = checked_summary(phase1.read(root / "summary.json"))
    replay = cuda_resume.replay(root, rscript.resolve())
    if (
        replay["verified"] != 123
        or replay["new_sampler_calls"] != 0
        or not all(t["fresh_r"] for t in replay["tasks"])
    ):
        raise ValueError("Incomplete numerical or R replay")
    phase1.commit(destination / "full-precision-prices.json", prices)
    phase1.commit(destination / "mac-replay.json", replay)
    return {
        **status,
        "verified": replay["verified"],
        "paired_checks": replay["paired_checks"],
        "replay_sha256": phase1.sha(destination / "mac-replay.json"),
        "automatic_release": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("archive", "destination", "rscript"):
        parser.add_argument("--" + arg, type=Path, required=True)
    opts = parser.parse_args()
    print(json.dumps(receive(opts.archive, opts.destination, opts.rscript)))
