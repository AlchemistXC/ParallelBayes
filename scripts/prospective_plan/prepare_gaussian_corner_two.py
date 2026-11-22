"""Seal the two new qualification inputs for Gaussian corner batch 2."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np

from audit_qualification import audit, file_hash
from first_use_policy import DISCARD
from gaussian_evidence import json_read
from qualification_batches import batches
from qualification_inventory import tasks


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prospective_torch"))
from nuts_long import save, save_arrays


IDENTITY = "prospective-first-use-v1"
SCHEMA = "prospective-gaussian-corner-two-inputs-v1"
MODEL = "gaussian_d8_m65536"
DIMENSION, ROWS, RETAINED = 8, 65536, 1024
FILES = ("target.npz", "probe.npz", "tape.npz")


def input_plan():
    block = batches()[1]
    records = {row["task_id"]: row for row in tasks()}
    selected = [records[task_id] for task_id in block["task_ids"]]
    if (block["batch"] != 2 or block["stage"] != "gaussian_corners" or len(selected) != 64
            or any((row["model"], row["steps"], row["chains"], row["input_set"])
                   != (MODEL, RETAINED, 4, "qualification") for row in selected)):
        raise ValueError("The prespecified second Gaussian corner batch has changed")
    groups = {}
    for row in selected:
        groups.setdefault(row["replicate"], []).append(row["task_id"])
    if set(groups) != {1, 2} or any(len(group) != 32 for group in groups.values()):
        raise ValueError("The second corner batch requires two complete paired inputs")
    return block, groups


def first_block_binding(first, replay):
    ledger = first / "qualification_ledger.jsonl"
    accounting = audit(ledger, first)
    completed = json_read(first / "batch.json")
    replayed = json_read(replay)
    frame = batches()[0]
    expected = set(frame["task_ids"])
    unopened = set(accounting["not_started_task_ids"])
    if (expected & unopened or accounting["total_attempts"] != frame["count"]
            or accounting["stages"]["gaussian_corners"]["first_completed"] != frame["count"]
            or completed != dict(scope="first_block", status="completed", count=frame["count"],
                                 ledger_sha256=accounting["ledger_sha256"])):
        raise ValueError("Batch 1 does not match the completed prespecified frame")
    paths = replayed["paths"]
    if (replayed["scope"] != "first_block" or replayed["passed"] is not True
            or replayed["new_sampling_calls"] != 0 or len(paths) != len(expected)
            or {row["task_id"] for row in paths} != expected or any(
                row["passed"] is not True or row["acceptance_mismatches"] != 0
                or row["rejection_self_transition_mismatches"] != 0
                or row["checked_warmup_and_retained"] != DISCARD + RETAINED
                for row in paths)):
        raise ValueError("Batch 1 independent path verification is incomplete")
    return dict(ledger_sha256=accounting["ledger_sha256"],
                plan_sha256=accounting["plan_sha256"], independent_replay_sha256=file_hash(replay))


def experiment_intent(block, prior):
    sources = ("scripts/prospective_torch/gaussian_cost.py",
               "scripts/prospective_torch/nuts_long.py",
               "scripts/prospective_plan/prepare_gaussian_corner_two.py")
    return dict(schema=SCHEMA, identity=IDENTITY, scientific_sampling_authorized=False,
                decisions_sha256=file_hash(ROOT / "docs/prospective-first-use-v1/DECISIONS.md"),
                sources={name: file_hash(ROOT / name) for name in sources},
                prespecified_batch=block, prior_batch=prior)


def input_identity(replicate, task_ids):
    return dict(scope="gaussian_qualification_corner_two", model=MODEL, dimension=DIMENSION,
                rows=ROWS, retained=RETAINED, discard=DISCARD, replicate=replicate,
                task_ids=task_ids, seed_address=[20261122, 648071, 5004, DIMENSION, ROWS, replicate],
                fixed_steps={"rwm": .01, "mala": .001})


def freeze_input(folder, design, response, replicate, task_ids):
    manifest = input_identity(replicate, task_ids)
    seed = manifest["seed_address"]
    initial_rng, probe_rng, tape_rng = map(np.random.default_rng, np.random.SeedSequence(seed).spawn(3))
    initial = initial_rng.normal(0, .08, (4, DIMENSION))
    folder.mkdir()
    save_arrays(folder / "target.npz", design=design, response=response, initial=initial)
    for name, rng, count in (("probe.npz", probe_rng, 64), ("tape.npz", tape_rng, RETAINED + DISCARD)):
        shape = (4, count, DIMENSION)
        save_arrays(folder / name, noise=rng.standard_normal(shape),
                    log_uniform=np.log(1 - rng.random(shape[:2])),
                    directions=np.where(rng.integers(0, 2, size=shape) == 1, 1., -1.))
    manifest["files"] = {name: file_hash(folder / name) for name in FILES}
    save(folder / "manifest.json", manifest)


def prepare(first, replay, destination):
    from gaussian_cost import inputs

    block, groups = input_plan()
    binding = first_block_binding(first, replay)
    destination.mkdir()
    save(destination / "intent.json", experiment_intent(block, binding))
    design, response, _, _ = inputs(DIMENSION, ROWS)
    assets = {}
    for replicate, task_ids in groups.items():
        name = f"replicate-{replicate}"
        folder = destination / name
        freeze_input(folder, design, response, replicate, task_ids)
        assets[name] = file_hash(folder / "manifest.json")
    save(destination / "FROZEN.json", dict(intent_sha256=file_hash(destination / "intent.json"),
                                          input_manifests=assets))


def geometry_errors(folder):
    with np.load(folder / "target.npz", allow_pickle=False) as stored:
        design, response, initial = (stored[name] for name in ("design", "response", "initial"))
    if (design.shape != (ROWS, DIMENSION) or response.shape != (ROWS,)
            or initial.shape != (4, DIMENSION)
            or any(a.dtype != np.float64 or not np.isfinite(a).all() for a in (design, response, initial))):
        raise ValueError(f"Gaussian input shape, dtype or finiteness differs: {folder}")
    diagonal = np.linspace(2., 10., DIMENSION)
    linear = np.linspace(-1., 1., DIMENSION)
    errors = dict(gram=float(np.abs(design.T @ design - np.diag(diagonal)).max()),
                  cross=float(np.abs(design.T @ response - linear).max()),
                  response=float(abs(response @ response - (np.sum(linear**2 / diagonal) + 1))))
    if max(errors.values()) > 1e-8:
        raise ValueError(f"Gaussian design no longer has the fixed sufficient statistics: {folder}")
    return errors


def verify_tape(path, length):
    shape = (4, length, DIMENSION)
    with np.load(path, allow_pickle=False) as stored:
        if set(stored.files) != {"noise", "log_uniform", "directions"}:
            raise ValueError(f"Unexpected random tape arrays: {path}")
        noise, log_uniform, directions = (stored[name] for name in ("noise", "log_uniform", "directions"))
    if (noise.shape != shape or directions.shape != shape or log_uniform.shape != shape[:2]
            or any(x.dtype != np.float64 or not np.isfinite(x).all()
                   for x in (noise, log_uniform, directions))
            or np.any(log_uniform > 0.) or not np.all(np.abs(directions) == 1.)):
        raise ValueError(f"Invalid fixed random tape: {path}")


def verify(first, replay, root):
    block, groups = input_plan()
    binding = first_block_binding(first, replay)
    intent = json_read(root / "intent.json")
    freeze = json_read(root / "FROZEN.json")
    expected_folders = {f"replicate-{replicate}" for replicate in groups}
    if (intent != experiment_intent(block, binding)
            or freeze["intent_sha256"] != file_hash(root / "intent.json")
            or set(freeze["input_manifests"]) != expected_folders):
        raise ValueError("Frozen input identity or bound prior evidence differs")
    geometry = {}
    random_assets = set()
    for replicate, task_ids in groups.items():
        name = f"replicate-{replicate}"
        folder = root / name
        manifest_file = folder / "manifest.json"
        manifest = json_read(manifest_file)
        files = manifest.pop("files")
        if (file_hash(manifest_file) != freeze["input_manifests"][name]
                or manifest != input_identity(replicate, task_ids) or set(files) != set(FILES)):
            raise ValueError(f"Frozen input manifest differs: {name}")
        for asset, digest in files.items():
            if file_hash(folder / asset) != digest:
                raise ValueError(f"Frozen input file checksum differs: {name}/{asset}")
        geometry[name] = geometry_errors(folder)
        verify_tape(folder / "probe.npz", 64)
        verify_tape(folder / "tape.npz", RETAINED + DISCARD)
        random_assets.update(files[asset] for asset in ("probe.npz", "tape.npz"))
    if len(random_assets) != 2 * len(groups):
        raise ValueError("The qualification tapes are not distinct")
    return dict(identity=IDENTITY, batch=block["batch"], planned_tasks=block["count"],
                frozen_inputs=len(groups), frozen_sha256=file_hash(root / "FROZEN.json"),
                science_calls=0, sufficient_statistic_errors=geometry)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify"))
    parser.add_argument("--first-block", type=Path, required=True)
    parser.add_argument("--prior-replay", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.first_block, args.prior_replay, args.bundle)
    print(json.dumps(verify(args.first_block, args.prior_replay, args.bundle)))


if __name__ == "__main__":
    main()
