"""Freeze actual inputs for a prespecified Gaussian qualification batch after batch 2."""

import argparse
import json
from pathlib import Path

from audit_qualification import file_hash
from first_use_policy import DISCARD
from gaussian_input_arrays import check, write
from gaussian_qualification_plan import describe
from nuts_long import save


ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "prospective-gaussian-qualification-inputs-v1"


def contract(number):
    if number < 3:
        raise ValueError("Preserve the existing batch 1 and 2 input identities")
    frame = describe(number)
    sources = ("scripts/prospective_plan/prepare_gaussian_qualification.py",
               "scripts/prospective_plan/gaussian_input_arrays.py",
               "scripts/prospective_plan/gaussian_qualification_plan.py",
               "scripts/prospective_torch/nuts_long.py")
    return dict(schema=SCHEMA, sampling_authorized=False, identity=frame["identity"],
                decisions_sha256=frame["decisions_sha256"], plan_sha256=frame["plan_sha256"],
                frame=frame["batches"][0],
                sources={name: file_hash(ROOT / name) for name in sources})


def input_label(group):
    return f"{group['model']}-n{group['retained']}-r{group['replicate']}"


def input_identity(number, group):
    return dict(group, scope="gaussian_qualification", batch=number, discard=DISCARD,
                fixed_steps={"rwm": .01, "mala": .001},
                seed_address=[20261122, 648071, 5004, group["dimension"], group["rows"],
                              group["retained"], group["replicate"]])


def prepare(root, number):
    intent = contract(number)
    root.mkdir()
    save(root / "intent.json", intent)
    manifests = {}
    for group in intent["frame"]["inputs"]:
        label = input_label(group)
        declaration = input_identity(number, group)
        folder = root / label
        assets = write(folder, group["dimension"], group["rows"], group["retained"],
                       declaration["seed_address"])
        file = folder / "manifest.json"
        save(file, dict(declaration, files=assets))
        manifests[label] = file_hash(file)
    save(root / "FROZEN.json", dict(intent_sha256=file_hash(root / "intent.json"),
                                   input_manifests=manifests))


def verify(root, number):
    intent_path = root / "intent.json"
    intent = contract(number)
    seal_path = root / "FROZEN.json"
    seal = json.loads(seal_path.read_bytes())
    groups = intent["frame"]["inputs"]
    labels = [input_label(group) for group in groups]
    if (json.loads(intent_path.read_bytes()) != intent or seal["intent_sha256"] != file_hash(intent_path)
            or set(seal["input_manifests"]) != set(labels)):
        raise ValueError("Qualification input identity or source frame differs")
    errors = {}
    tapes = set()
    for label, group in zip(labels, groups, strict=True):
        folder = root / label
        path = folder / "manifest.json"
        if not path.resolve(strict=True).is_relative_to(root.resolve()) or file_hash(path) != seal["input_manifests"][label]:
            raise ValueError(f"Frozen input manifest differs: {label}")
        manifest = json.loads(path.read_bytes())
        assets = manifest.pop("files")
        if manifest != input_identity(number, group):
            raise ValueError(f"Unexpected shared input identity: {label}")
        errors[label] = check(folder, group["dimension"], group["rows"], group["retained"], assets)
        tapes.update((assets["probe.npz"], assets["tape.npz"]))
    if len(tapes) != 2 * len(groups):
        raise ValueError("Unexpected reuse of actual random arrays")
    return dict(batch=number, planned_tasks=intent["frame"]["task_count"], sealed_inputs=len(groups),
                frozen_sha256=file_hash(seal_path), geometry_errors=errors, new_sampling_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify"))
    parser.add_argument("--batch", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.output, args.batch)
    print(json.dumps(verify(args.output, args.batch)))


if __name__ == "__main__":
    main()
