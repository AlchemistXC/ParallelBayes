"""Native, finite phase-two qualifications. Historical inputs are read-only."""

import argparse
import csv
import io
import json
import math
import os
import shutil
import sys
import uuid
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

import cuda_resume
import grid_continue
import grid_return
import grid_snapshot
import phase1 as stage
import priority_plan as PRIORITY
import stage1_receive as prior
import stage1_review as ledger

OLD_INPUT = "905f6c2be222f158544302383e3e51c0b19255e8b98fecba81845f737fad794f"
EXTENSIONS = {
    "scripts/first_use_v21/models.py": "4e7bc1092e08898a26f57c0d1d88848841eff3e5dee5e48daa5f63b89d83293c",
    "scripts/first_use_v21/worker.py": "925e22cd59669c9e77bbd590cc3206363affa66cfa84739a920999d6dfebab4c",
}
PRICE_FILE = stage.DOC / "PRIORITY26.json"
BATCHES = PRIORITY.BATCH_ENDS


def check_space(free):
    if free < PRIORITY.MIN_GIB * stage.GIB:
        raise RuntimeError(
            f"D: {free / stage.GIB:.2f} GiB available. Need {PRIORITY.MIN_GIB} GiB. Stop before sampling."
        )
    return free


def prior_evidence(source):
    for name, digest in prior.PIN.items():
        if stage.sha(source / name) != digest:
            raise ValueError("Stage-one seal differs: " + name)
    summary = grid_return.verify_manifest(source)
    if (
        summary["commit"] != prior.COMMIT
        or summary["selected"] != cuda_resume.SELECTED
        or summary["completed"] != 123
        or summary["paired_checks"] != 16
        or summary["recorded_attempts"] != 124
        or summary["automatic_release"] is not False
    ):
        raise ValueError("Invalid stage-one return")
    return summary


def predictions(summary):
    """Quote exact first-stage rates against the full ledger before any new call."""
    measured = {tuple(r["cell"]): r["measured_seconds"] for r in summary["forecast"]["cells"]}
    rows = ledger.remaining(measured)
    subset = [r for r in rows if ledger.gate26(r)]
    quotes = {}
    for r in subset:
        d = r["dimension"]
        quotes[r["id"]] = {
            "base_seconds": round(r["base"] * 3600, 6),
            "stress_seconds": round(r["stress"] * 3600, 6),
            "attempt_bytes": 4 * 1536 * (8 * d + 1) + 506 + 2 * 4 * 1024 * 8 * (d + 3) + 256 * 1024,
        }
    if set(quotes) != {t["id"] for t in PRIORITY.tasks()} or len(subset) != 26:
        raise ValueError("The 26 IDs differ from the v2.1 ledger")
    rest = ledger.totals([r for r in rows if r["id"] not in quotes])
    if rest["calls"] != 10430 or rest["categories"]["formal"] != 8128:
        raise ValueError("Scope changed")
    return {
        "quotes": quotes,
        "remaining_base_hours": round(rest["base"], 8),
        "remaining_stress_hours": round(rest["stress"], 8),
        "paid_stage1_seconds": summary["known_worker_seconds"],
        "source": prior.PIN["summary.json"],
        "planned_full_remaining": 10456,
        "formal_remaining": 8128,
        "budget_hours": PRIORITY.BUDGET_HOURS,
    }


def check_environment(source, fresh):
    old = stage.read(source / "repair.json")["preflight"]
    if old["commit"] != prior.COMMIT or fresh["commit"] == old["commit"]:
        raise ValueError("Wrong baseline or no new commit")
    patched = old["source"].copy()
    for code, digest in EXTENSIONS.items():
        if patched[code] != digest or fresh["source"][code] != stage.sha(stage.ROOT / code):
            raise ValueError("Unexpected worker or target implementation")
        patched[code] = fresh["source"][code]
    grid_snapshot.bind_environment({**old, "source": patched}, fresh, expected_commit=prior.COMMIT)


def assignments():
    return sorted({(t["model"], t["replicate"]) for t in PRIORITY.tasks()})


def prepare_inputs(root, source, *, write):
    """Reuse the original G64-1 bytes; distinct blocks get distinct random tapes."""
    import numpy as np

    import models

    folder = root / "inputs"
    locked = (root / "inputs.json").exists() or (root / "runs").exists()
    if write and not locked:
        folder.mkdir(exist_ok=True)
    expected = {}
    for model, rep in assignments():
        name = f"{model}-{rep}.npz"
        file = folder / name
        original = source / "prior/original/inputs/g64-1.npz"
        reuse = (model, rep) == ("g64", 1)
        arrays = None if reuse or not write else models.make_inputs(model, rep, priority=True)
        if arrays is not None and model == "g64":
            # CPU math libraries can differ in the final bit. Both G64 inputs must
            # use the original target bytes. Never replace the second random tape.
            with np.load(original, allow_pickle=False) as prior_data:
                for field in ("design", "response"):
                    if not np.allclose(arrays[field], prior_data[field], rtol=1e-13, atol=1e-14):
                        raise ValueError("G64 target differs from the archived design")
                    arrays[field] = prior_data[field]
        if not file.exists():
            if not write or locked:
                raise ValueError("Missing sealed input: " + name)
            temp = folder / (uuid.uuid4().hex + ".tmp")
            with temp.open("xb") as stream:
                if reuse:
                    with original.open("rb") as saved:
                        shutil.copyfileobj(saved, stream)
                else:
                    np.savez(stream, **arrays)
                stream.flush()
                os.fsync(stream.fileno())
            temp.replace(file)
        digest = stage.sha(file)
        if reuse and (digest != OLD_INPUT or stage.sha(original) != OLD_INPUT):
            raise ValueError("G64-1 must reuse the exact prior NPZ")
        if arrays is not None:
            with np.load(file, allow_pickle=False) as saved:
                if set(saved.files) != set(arrays) or any(
                    saved[k].shape != a.shape
                    or saved[k].dtype != a.dtype
                    or saved[k].tobytes() != a.tobytes()
                    for k, a in arrays.items()
                ):
                    raise ValueError("Stored arrays differ from assigned stream")
        expected[name] = digest
    if {p.name for p in folder.iterdir()} != set(expected):
        raise ValueError("Unexpected input files")
    for model in ("g16", "g64"):
        with (
            np.load(folder / f"{model}-1.npz", allow_pickle=False) as a,
            np.load(folder / f"{model}-2.npz", allow_pickle=False) as b,
        ):
            if any(not np.array_equal(a[k], b[k]) for k in ("design", "response")) or any(
                np.array_equal(a[k], b[k]) for k in ("initial", "noise", "log_uniform", "directions")
            ):
                raise ValueError("Expected same target and distinct inputs")
    if write:
        stage.commit(root / "inputs.json", expected)
    if expected != stage.read(root / "inputs.json"):
        raise ValueError("Input checksum changed")
    return expected


def portable_plan(saved, plan=PRIORITY):
    expected = plan.inventory()
    for a, b in zip(expected["tasks"], saved["tasks"], strict=True):
        if math.isclose(a["step_size"], b["step_size"], rel_tol=1e-15):
            a["step_size"] = b["step_size"]
    if expected != saved:
        raise ValueError("Changed priority plan")


def prepare(root, source, fresh, free, *, campaign=None):
    check_space(free)
    plan = campaign.plan if campaign else PRIORITY
    prices = campaign.price_file if campaign else PRICE_FILE
    if campaign:
        old = campaign.evidence(source)
        campaign.check_environment(fresh)
    else:
        old = prior_evidence(source)
        check_environment(source, fresh)
    price = stage.read(prices)
    if price != (campaign.predictions(old) if campaign else predictions(old)):
        raise ValueError("Price table does not match sealed stage-one evidence")
    identity = {
        "identity": plan.VERSION,
        "commit": fresh["commit"],
        "preflight": fresh,
        "prior_manifest": prior.PIN["SHA256.json"],
        "plan_sha256": stage.digest(plan.inventory()),
        "prices_sha256": stage.sha(prices),
    }
    if campaign:
        identity["priority_manifest"] = plan.PRIOR_SEAL
    if (root / "runs").exists() and any(
        not (root / name).exists()
        for name in (
            "identity.json",
            "storage.json",
            "inputs.json",
            "plan.json",
            "predictions.json",
            "inputs",
        )
    ):
        raise ValueError("Missing frozen records after launch")
    stage.commit(root / "identity.json", identity)
    if not (root / "storage.json").exists():
        stage.commit(
            root / "storage.json",
            {"initial_free_bytes": free, "drive": "D:", "minimum_gib": plan.MIN_GIB},
        )
    stage.commit(root / "plan.json", plan.inventory())
    stage.commit(root / "predictions.json", price)
    (campaign.inputs if campaign else prepare_inputs)(root, source, write=True)


def read_controls(root, plan=PRIORITY):
    prices = PRICE_FILE if plan is PRIORITY else stage.DOC / plan.PRICE_NAME
    identity = stage.read(root / "identity.json")
    price = stage.read(root / "predictions.json")
    space = stage.read(root / "storage.json")
    check_space(space["initial_free_bytes"])
    schedule = stage.read(root / "plan.json")
    portable_plan(schedule, plan)
    if (
        identity["identity"] != plan.VERSION
        or identity["commit"] != identity["preflight"]["commit"]
        or identity["prior_manifest"] != prior.PIN["SHA256.json"]
        or identity["plan_sha256"] != stage.digest(schedule)
        or (plan is not PRIORITY and identity.get("priority_manifest") != plan.PRIOR_SEAL)
        or price != stage.read(prices)
        or identity["prices_sha256"] != stage.sha(prices)
        or space["drive"] != "D:"
        or space["minimum_gib"] != plan.MIN_GIB
    ):
        raise ValueError("Invalid controls")
    return identity, price, schedule, stage.digest([identity, space, stage.read(root / "inputs.json")])


def prefix(root, tasks, batches=BATCHES):
    runs = root / "runs"
    names = {p.name for p in runs.iterdir()} if runs.exists() else set()
    if names != {t["id"] for t in tasks[: len(names)]}:
        raise ValueError("Gap or foreign task in priority evidence")
    for n in batches:
        logged = (root / f"batch-{n}.json").exists()
        if (logged and len(names) < n) or (not logged and len(names) > n):
            raise ValueError("Inconsistent batch boundary")
    if (root / "summary.json").exists() and len(names) != len(tasks):
        raise ValueError("Incomplete sealed run")
    for i, t in enumerate(tasks[: len(names)], 1):
        attempts = sorted((runs / t["id"]).iterdir())
        sealed = (
            (root / "summary.json").exists() or i < len(names) or (root / f"batch-{i}.json").exists()
        )
        if sealed and (not attempts or not (attempts[-1] / "receipt.json").is_file()):
            raise ValueError("Missing receipt for completed task")
        for j, a in enumerate(attempts, 1):
            if a.name != f"attempt-{j:03d}" or not a.is_dir():
                raise ValueError("Unexpected attempt")
            if not (a / "receipt.json").exists() and (a / "work/result.json").exists():
                raise ValueError("Unsealed worker output needs review")


def groups_from_prior(source):
    groups = {}
    for device in ("cpu", "cuda"):
        group = groups["g64", 1, device] = {}
        for arm in ("sequential", "w32", "w64"):
            name = f"q-g64-{device}-mala-{arm}"
            work = (
                (source / "prior" if device == "cpu" else source) / "runs" / name / "attempt-001/work"
            )
            result = stage.read(work / "result.json")
            task = result["task"]
            stage.require_valid(task, result)
            if (
                task["id"] != name
                or task["input_sha256"] != OLD_INPUT
                or task["coefficient"] != 1.4
                or task["replicate"] != 1
                or task["arm"] != arm
                or task["device"] != device
            ):
                raise ValueError("Mismatched stage-one comparison")
            group[arm] = (
                task["input_sha256"],
                result["tape_sha256"],
                task["step_size"],
                work / "path.npz",
            )
    return groups


def compare_group(group):
    if set(group) != set(PRIORITY.ARMS):
        raise ValueError("Incomplete comparison")
    reference = group["sequential"]
    for arm in PRIORITY.ARMS[1:]:
        other = group[arm]
        if reference[:3] != other[:3]:
            raise ValueError("Input, tape or kernel differs")
        stage.check_pair(reference[-1], other[-1])


def collect(root, source, *, launch=None, campaign=None):
    plan = campaign.plan if campaign else PRIORITY
    identity, price, schedule, binding = read_controls(root, plan)
    inputs = (campaign.inputs if campaign else prepare_inputs)(root, source, write=False)
    prefix(root, schedule["tasks"], plan.BATCH_ENDS)
    groups = campaign.references(source) if campaign else groups_from_prior(source)
    records, history, verified = [], [], set()
    for n, t in enumerate(schedule["tasks"], 1):
        filename = f"{t['model']}-{t['replicate']}.npz"
        if launch is not None:
            launch({**t, "input_sha256": inputs[filename]}, root / "inputs" / filename, binding)
        work, r, row = cuda_resume.delivered(root, t, inputs, binding, history)
        diag = stage.read(work / "diagnostics.json")
        if (
            diag["tensor_device"].split(":")[0] != t["device"]
            or diag["tensor_dtype"] != "torch.float64"
            or r["window"] != plan.WINDOWS[t["arm"]]
            or r["executor"] != ("sequential" if t["arm"] == "sequential" else "quasi_deer")
            or not r["moved_all_chains"]
            or not r["primary_nonconstant"]
        ):
            raise ValueError("Device, precision, window, executor or movement differs")
        key = t["model"], t["replicate"], t["device"]
        group = groups.setdefault(key, {})
        group[t["arm"]] = (
            inputs[filename],
            r["tape_sha256"],
            r["task"]["step_size"],
            work / "path.npz",
        )
        if campaign:
            campaign.compare(group, t["arm"])
            if len(group) == 3:
                verified.add(key)
        elif len(group) == 4:
            compare_group(group)
            verified.add(key)
        q = price["quotes"][t["id"]]
        ratio = row["worker_seconds"] / q["base_seconds"]
        size = row["attempt_bytes"] / q["attempt_bytes"]
        row.update(
            quote=q,
            time_ratio=ratio,
            byte_ratio=size,
            time_review=max(ratio, 1 / ratio) > 1.25,
            storage_review=size > 1.10,
            audit=r["audit"],
            batch=t["batch"],
        )
        records.append(row)
        if n in plan.BATCH_ENDS:
            if len(verified) != (n // 2 if campaign else {16: 4, 18: 6, 26: 8}[n]):
                raise ValueError("Expected complete CPU and CUDA groups before advancing")
            for model, rep, device in verified:
                if (
                    device == "cpu"
                    and groups[model, rep, "cpu"]["sequential"][:3]
                    != groups[model, rep, "cuda"]["sequential"][:3]
                ):
                    raise ValueError("Device blocks used different inputs")
            checkpoint = {
                "through": n,
                "binding": binding,
                "records_sha256": stage.digest(records),
                "groups": len(verified),
                "time_flags": sum(r["time_review"] for r in records),
                "byte_flags": sum(r["storage_review"] for r in records),
            }
            file = root / f"batch-{n}.json"
            if launch is not None:
                stage.commit(file, checkpoint)
                print(f"Checked through {n}: {checkpoint}", flush=True)
            if stage.read(file) != checkpoint:
                raise ValueError("Changed batch receipt")
    paid = sum(r["worker_seconds"] for r in records)
    cumulative = price["paid_prior_seconds" if campaign else "paid_stage1_seconds"] + paid
    required = (cumulative / 3600 + price["remaining_stress_hours"]) / 0.8
    return {
        "identity": plan.VERSION,
        "status": "stopped_for_review",
        "automatic_release": False,
        "commit": identity["commit"],
        "binding": binding,
        "stage1_manifest": prior.PIN["SHA256.json"],
        **(
            campaign.counts
            if campaign
            else {
                "completed": 26,
                "reused_for_pairing": 6,
                "new_pairs": 20,
                "pairs_including_prior": 24,
                "completed_total": 149,
                "remaining": 10430,
                "pending_qualifications": 328,
            }
        ),
        "formal": 0,
        "calibration": 0,
        "ode": 0,
        "nuts": 0,
        "w1": 0,
        "reference": 0,
        "worker_seconds": paid,
        "cumulative_known_seconds": cumulative,
        "incomplete_attempts": history,
        "budget_hours": plan.BUDGET_HOURS,
        "required_hours_unchanged_future_rates": required,
        "remaining_base_hours": price["remaining_base_hours"],
        "remaining_stress_hours": price["remaining_stress_hours"],
        "time_flags": [r["id"] for r in records if r["time_review"]],
        "storage_flags": [r["id"] for r in records if r["storage_review"]],
        "transitions": sum(r["audit"]["checked_transitions"] for r in records),
        "max_error": max(r["audit"]["max_normalized_error"] for r in records),
        "records": records,
    }


def review_text(report):
    rows = report["records"]
    projected = report["required_hours_unchanged_future_rates"]
    lines = [
        "# Windows phase 2 · Priority qualifications",
        "",
        "Stopped for review after 26 new calls. Six prior calls reused for pairing. No automatic release.",
        "20 new pairs passed, 24 including four prior pairs. No calibration, formal, ODE or reference calls.",
        (
            f"Measured {report['worker_seconds']:.3f} s for the new workers, including audit. "
            f"Remaining {report['remaining']} calls on hold."
        ),
        (
            f"Timing flags {len(report['time_flags'])}, storage flags {len(report['storage_flags'])}. "
            f"Unsealed earlier attempts {len(report['incomplete_attempts'])}."
        ),
        (
            f"If future rates remain unchanged, estimated capacity is {projected:.4f} h "
            f"against {PRIORITY.BUDGET_HOURS} h. Reprice before deciding on further runs."
        ),
        "",
        "| Task | Sample s | Session s | Delivery s | Worker s | Predicted s | Ratio | Rounds | Bytes | Byte ratio |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['id']} | {r['sample_seconds']:.4f} | {r['session_seconds']:.4f} | "
            f"{r['end_to_end_seconds']:.4f} | {r['worker_seconds']:.4f} | "
            f"{r['quote']['base_seconds']:.4f} | {r['time_ratio']:.3f} | {r['rounds']} | "
            f"{r['attempt_bytes']} | {r['byte_ratio']:.3f} |"
        )
    if report["identity"] != PRIORITY.VERSION:
        lines[0] = "# Windows phase 2 · Intermediate windows"
        lines[2] = (
            "Stopped after 16 new W8/W16 calls. Eight sequential baselines reused. No automatic release."
        )
        lines[3] = (
            "16 new pairs passed, 40 including 24 earlier pairs. No calibration, formal, ODE or reference calls."
        )
    return ("\n".join(lines) + "\n").encode()


def table(report):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    fields = (
        "batch",
        "id",
        "attempt",
        "acceptance",
        "esjd",
        "rounds",
        "sample_seconds",
        "session_seconds",
        "end_to_end_seconds",
        "audit_seconds",
        "worker_seconds",
        "time_ratio",
        "time_review",
        "attempt_bytes",
        "byte_ratio",
        "storage_review",
        "sampled_rss_peak",
        "peak_job_commit",
    )
    writer.writerow(
        [
            *fields,
            "predicted_seconds",
            "stress_seconds",
            "predicted_bytes",
            "discard_progress",
            "retained_progress",
            "max_error",
            "cuda_allocated_bytes",
            "cuda_reserved_bytes",
        ]
    )
    for r in report["records"]:
        q = r["quote"]
        writer.writerow(
            [
                *(r[f] for f in fields),
                q["base_seconds"],
                q["stress_seconds"],
                q["attempt_bytes"],
                *(r["segments"][part]["progress_per_round"] for part in ("discard", "retained")),
                r["audit"]["max_normalized_error"],
                r["memory"].get("peak_allocated_bytes"),
                r["memory"].get("peak_reserved_bytes"),
            ]
        )
    return buffer.getvalue().encode()


def verify_tree(root, plan=PRIORITY):
    manifest = stage.read(root / grid_return.SEAL)
    if not manifest or manifest != grid_return.assets(root):
        raise ValueError("Evidence differs from sealed manifest")
    summary = stage.read(root / "summary.json")
    identity, _, schedule, binding = read_controls(root, plan)
    expected = plan.inventory()
    if (
        summary["binding"] != binding
        or summary["commit"] != identity["commit"]
        or summary["identity"] != plan.VERSION
        or summary["automatic_release"] is not False
        or summary["status"] != "stopped_for_review"
        or summary["completed"] != len(plan.tasks())
        or summary["transitions"] != expected["new_transitions"]
        or summary["new_pairs"] != expected["new_pairs"]
        or summary["remaining"] != expected["remaining_after"]
        or summary["pairs_including_prior"] != expected.get("pairs_including_prior", 24)
        or summary["reused_for_pairing"] != expected["reused_for_pairing"]
        or summary["pending_qualifications"] != expected["remaining_qualifications"]
        or summary["completed_total"] != expected.get("completed_after", 149)
        or (plan is not PRIORITY and summary.get("priority_manifest") != plan.PRIOR_SEAL)
        or any(summary[k] for k in ("formal", "calibration", "ode", "nuts", "w1", "reference"))
        or (root / "REVIEW.md").read_bytes() != review_text(summary)
        or (root / "qualification.csv").read_bytes() != table(summary)
    ):
        raise ValueError("Incomplete qualification return")
    receipts = {k for k in manifest if k.endswith("/receipt.json")}
    for task, row in zip(schedule["tasks"], summary["records"], strict=True):
        name = task["id"]
        receipt = f"runs/{name}/{row['attempt']}/receipt.json"
        if row["id"] != name or receipt not in receipts or manifest[receipt] != row["receipt_sha256"]:
            raise ValueError("Unverified attempt: " + name)
        receipts.remove(receipt)
        r = stage.read(root / receipt)
        npz = f"inputs/{task['model']}-{task['replicate']}.npz"
        if (
            r["binding"] != binding
            or r["status"] != "completed"
            or r["exit_code"] != 0
            or r["task"] != {**task, "input_sha256": manifest[npz]}
            or r["files"] != stage.hashes((root / receipt).parent)
        ):
            raise ValueError("Unexpected receipt")
    if receipts:
        raise ValueError("Unaccounted receipts")
    return summary


def verify_zip(path, root=None, *, plan=PRIORITY):
    import hashlib

    if grid_snapshot.linked(path) or not path.is_file():
        raise ValueError("Use a regular ZIP")
    with ZipFile(path) as z:
        names = z.namelist()
        grid_return._check_names(names)
        for item in z.infolist():
            if (
                item.orig_filename != item.filename
                or item.is_dir()
                or item.compress_type != ZIP_STORED
                or (item.external_attr >> 16) & 0o170000 not in (0, 0o100000)
                or item.external_attr & 0x410
            ):
                raise ValueError("Invalid archive member")
        raw = z.read(grid_return.SEAL)
        manifest = grid_return._mapping(raw)
        if grid_return.SEAL in manifest or set(names) != set(manifest) | {grid_return.SEAL}:
            raise ValueError("Incomplete archive")
        for name, digest in manifest.items():
            with z.open(name) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError("Invalid archive digest: " + name)
        if root is not None:
            verify_tree(root, plan)
            if (root / grid_return.SEAL).read_bytes() != raw:
                raise ValueError("Different archive already exists")
        summary = grid_return._mapping(z.read("summary.json"))
        if (
            summary["identity"] != plan.VERSION
            or summary["status"] != "stopped_for_review"
            or summary["completed"] != len(plan.tasks())
            or summary["automatic_release"] is not False
        ):
            raise ValueError("Unexpected archive identity")
    return {"sha256": stage.sha(path), "bytes": path.stat().st_size, "members": len(names)}


def pack(root, *, plan=PRIORITY):
    path = root.with_name(root.name + "-private.zip")
    tmp = path.with_name(path.name + ".partial")
    if os.path.lexists(tmp) or (root / "PAUSE").exists():
        raise ValueError("PAUSE or partial archive exists")
    if os.path.lexists(path):
        return verify_zip(path, root, plan=plan)
    verify_tree(root, plan)
    files = grid_return._files(root)
    files[grid_return.SEAL] = root / grid_return.SEAL
    with ZipFile(tmp, "x", compression=ZIP_STORED, allowZip64=True) as z:
        for name, p in sorted(files.items()):
            z.write(p, name)
    receipt = verify_zip(tmp, root, plan=plan)
    if (root / "PAUSE").exists():
        raise InterruptedError("Pause before archive publication")
    if os.name == "nt":
        os.rename(tmp, path)
    else:
        os.link(tmp, path)
        tmp.unlink()
    return receipt


def check_output(root, batches=BATCHES):
    if not root.exists():
        return
    grid_snapshot.files(root)
    allowed = {
        ".writer",
        "PAUSE",
        "storage.json",
        "identity.json",
        "inputs",
        "inputs.json",
        "plan.json",
        "predictions.json",
        "runs",
        "summary.json",
        "REVIEW.md",
        "qualification.csv",
        grid_return.SEAL,
        *(f"batch-{n}.json" for n in batches),
    }
    if any(p.name not in allowed for p in root.iterdir()):
        raise ValueError("Unexpected files in priority output")
    if not (root / "identity.json").exists() and any(p.name != ".writer" for p in root.iterdir()):
        raise ValueError("Missing original priority identity")


def drive(root, source, fresh, rscript, *, guard, space, runner=stage.launch, campaign=None):
    plan = campaign.plan if campaign else PRIORITY
    verify_prior = campaign.evidence if campaign else prior_evidence
    grid_snapshot.disjoint(root, source, *([campaign.previous] if campaign else []))
    grid_continue.check_stop(root, source)
    check_output(root, plan.BATCH_ENDS)
    free = check_space(space())
    if (root / grid_return.SEAL).exists():
        verify_prior(source)
        summary = verify_tree(root, plan)
        if stage.read(root / "identity.json")["preflight"] != fresh:
            raise ValueError("Different environment after closure")
        return summary
    prepare(root, source, fresh, free, campaign=campaign)
    count = 0

    def launch(task, file, binding):
        nonlocal count
        grid_continue.check_stop(root, source)
        check_space(space())
        guard()
        if campaign:
            grid_continue.check_stop(root, campaign.previous)
        if stage.sha(file) != task["input_sha256"]:
            raise ValueError("Changed input before dispatch")
        _, _, cached = stage.resume_or_run(root, task, file, rscript, binding, runner)
        count += 1
        print(
            f"{count:02}/{plan.BATCH_ENDS[-1]} {task['id']} " + ("verified" if cached else "completed"),
            flush=True,
        )

    result = collect(root, source, launch=launch, campaign=campaign)
    guard()
    verify_prior(source)
    grid_continue.check_stop(root, source)
    check_space(space())
    stage.commit(root / "summary.json", result)
    for filename, body in (("REVIEW.md", review_text(result)), ("qualification.csv", table(result))):
        dest = root / filename
        if not dest.exists():
            tmp = root / (uuid.uuid4().hex + ".tmp")
            tmp.write_bytes(body)
            tmp.replace(dest)
        if dest.read_bytes() != body:
            raise ValueError("Changed review or qualification table")
    check_output(root, plan.BATCH_ENDS)
    (campaign.inputs if campaign else prepare_inputs)(root, source, write=False)
    stage.commit(root / grid_return.SEAL, grid_return.assets(root))
    return verify_tree(root, plan)


def replay(root, source, rscript, *, campaign=None):
    from recheck import one

    grid_snapshot.disjoint(root, source, rscript)
    plan = campaign.plan if campaign else PRIORITY
    summary = verify_tree(root, plan)
    old = campaign.evidence(source) if campaign else prior_evidence(source)
    if (campaign.predictions(old) if campaign else predictions(old)) != stage.read(
        root / "predictions.json"
    ):
        raise ValueError("Pre-run forecasts differ")
    rebuilt = collect(root, source, campaign=campaign)
    if summary != rebuilt:
        raise ValueError("Reconstructed summary differs")
    items = []
    for row in summary["records"]:
        work = root / "runs" / row["id"] / row["attempt"] / "work"
        item = one(work, root / "inputs", rscript=rscript)
        if (
            not item["passed"]
            or not item["fresh_r"]
            or item["task_id"] != row["id"]
            or item["audit"]["checked_transitions"] != 6144
        ):
            raise ValueError("Replay failed: " + row["id"])
        items.append(item)
    return {
        "passed": True,
        "identity": plan.VERSION,
        "commit": summary["commit"],
        "manifest_sha256": stage.sha(root / grid_return.SEAL),
        "verified": len(items),
        "new_pairs": summary["new_pairs"],
        "new_sampler_calls": 0,
        "automatic_release": False,
        "tasks": items,
    }


def native(root, source, rscript, *, campaign=None):
    plan = campaign.plan if campaign else PRIORITY
    if not stage.windows_host():
        raise RuntimeError("Use the native Windows 11 x64 workstation")
    if root.drive.upper() != "D:" or not root.is_absolute() or root == Path(root.anchor):
        raise ValueError("Use a dedicated absolute D: output path")

    def space():
        return shutil.disk_usage(root if root.exists() else root.parent).free

    print("Free space before launch (GiB)", check_space(space()) / stage.GIB, flush=True)
    if not source.is_absolute() or source.drive.upper() != "D:":
        raise ValueError("Use the original local D: stage-one tree")
    grid_snapshot.disjoint(root, source, stage.ROOT, *([campaign.previous] if campaign else []))
    if campaign:
        if campaign.previous.drive.upper() != "D:" or not campaign.previous.is_absolute():
            raise ValueError("Previous evidence must be on local D:")
        grid_continue.check_stop(root, campaign.previous)
    grid_continue.check_stop(root, source)
    check_output(root, plan.BATCH_ENDS)
    zipfile = root.with_name(root.name + "-private.zip")
    if os.path.lexists(str(zipfile) + ".partial") or (
        os.path.lexists(zipfile) and not (root / grid_return.SEAL).exists()
    ):
        raise ValueError("Preserve previous or partial archive for review")
    sys.path.insert(0, str(stage.ROOT / "scripts/windows"))
    from job_objects import Job

    with Job("Local\\ParallelBayes-v21-workstation"), stage.exclusive(root):
        fresh = stage.preflight(rscript)

        def guard():
            grid_continue.check_sources(fresh["commit"])

        guard()
        print(
            stage.capture(sys.executable, "-B", str(stage.CODE / "cuda_resume.py"), "--probe"),
            flush=True,
        )
        result = drive(root, source, fresh, rscript, guard=guard, space=space, campaign=campaign)
        grid_continue.check_stop(root, source)
        print(
            json.dumps(
                {
                    k: result[k]
                    for k in (
                        "completed",
                        "status",
                        "worker_seconds",
                        "transitions",
                        "new_pairs",
                        "remaining",
                        "required_hours_unchanged_future_rates",
                        "automatic_release",
                    )
                }
            )
        )
        print("SHA256.json", stage.sha(root / grid_return.SEAL))
        print("Private ZIP", json.dumps(pack(root, plan=plan)))
        print("STOP. No other tasks released.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--verify-zip", type=Path)
    mode.add_argument("--recheck", action="store_true")
    for name in ("source", "output", "rscript", "report"):
        p.add_argument("--" + name, type=Path)
    args = p.parse_args()
    if args.plan:
        q = stage.read(PRICE_FILE)
        if set(q["quotes"]) != {t["id"] for t in PRIORITY.tasks()}:
            p.error("Invalid priority forecast")
        print(json.dumps({**PRIORITY.inventory(), "predictions": q}, indent=2, allow_nan=False))
    elif args.verify_zip:
        print(json.dumps(verify_zip(args.verify_zip, args.output)))
    elif not all((args.source, args.output, args.rscript)):
        p.error("Supply --source --output --rscript")
    elif args.recheck:
        if not args.report or os.path.lexists(args.report) or not args.rscript.is_file():
            p.error("Supply trusted Rscript and a new report path")
        grid_snapshot.disjoint(args.source, args.output, args.report)
        report = replay(args.output, args.source, args.rscript.resolve())
        stage.commit(args.report, report)
        print(json.dumps({k: v for k, v in report.items() if k != "tasks"}))
    else:
        try:
            native(args.output, args.source, args.rscript.resolve())
        except InterruptedError as exc:
            print(f"PAUSED: {exc}")
            raise SystemExit(3) from None


if __name__ == "__main__":
    main()
