"""Place this file, travel_stop.py and travel_template.py outside the original checkout and run with the original Python, -B."""

import json
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12):
        raise RuntimeError("Original native Windows Python 3.12 required")
    base = Path(r"D:\PB21")
    checkout = base / "v21-travel"
    source = base / "phase2-travel"
    review = base / "phase2-travel-stop-review"
    trees = tuple(
        base / k for k in ("stage1-cuda1", "phase2-priority26", "phase2-middle16")
    )

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=checkout, text=True).strip()

    if git("rev-parse", "HEAD") != "df3973519a434520c0ecb0738bb5218777920d12" or git(
        "status", "--porcelain", "--untracked-files=all"
    ):
        raise ValueError("Use the original clean v21-travel checkout")
    sys.path[1:1] = [
        str(checkout / "scripts/first_use_v21"),
        str(checkout / "scripts/windows"),
    ]
    import travel
    import travel_stop
    import travel_template
    from job_objects import observe_named_job

    if (
        not travel.s.windows_host()
        or observe_named_job(r"Local\ParallelBayes-v21-workstation")["state"]
        != "absent"
    ):
        raise RuntimeError("Native Windows 11 required, controller must be absent")
    if Path(travel.s.read(source / "identity.json")["preflight"]["executable"]) != Path(
        sys.executable
    ):
        raise ValueError("Wrong interpreter")
    historical = travel.checks.sources(*trees)
    prices, paid = travel.checks.prices(*historical)
    assets, proofs, failure, completed = travel_stop.check_source(
        source, review, trees, observe_named_job
    )
    cost = travel.checks.balances(prices, paid + failure["worker_seconds"], completed)
    raw = sum((source / p).stat().st_size for p in assets)
    free = shutil.disk_usage(base).free
    print(
        json.dumps(
            {
                "read_only": True,
                "sha256": proofs,
                "tree_digest": travel.s.digest(assets),
                "raw_bytes": raw,
                "remaining_disk_bytes": free,
                "completed": len(completed),
                "failure": failure,
                "unstarted": 70,
                "budget_if_retried": cost,
                "new_sampler_calls": 0,
                "automatic_release": False,
            }
        )
    )
    travel.check_budget(cost, free, raw)
    print(json.dumps(travel_template.probe(), sort_keys=True))
    print("STOP. No retry, no workers launched, no formal release.")


if __name__ == "__main__":
    main()
