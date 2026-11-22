"""Group the prespecified Gaussian qualification tasks by their shared input."""

import argparse
import hashlib
import json
from pathlib import Path

from qualification_batches import batches
from qualification_inventory import COMBINATIONS, EIGHT, THREE, tasks


SHAPES = {
    "gaussian_d8_m256": (8, 256),
    "gaussian_d8_m2048": (8, 2048),
    "gaussian_d8_m65536": (8, 65536),
    "gaussian_d128_m256": (128, 256),
    "gaussian_d128_m16384": (128, 16384),
    "gaussian_d128_m65536": (128, 65536),
}
ARMS = {256: THREE, 1024: EIGHT, 4096: THREE, 16384: ("sequential", "first_use")}
ROOT = Path(__file__).resolve().parents[2]


def grouped_plan():
    inventory = tasks()
    indexed = {row["task_id"]: row for row in inventory}
    result = []
    for batch in batches():
        groups = {}
        for task_id in batch["task_ids"]:
            row = indexed[task_id]
            if row["model"] in SHAPES:
                groups.setdefault((row["model"], row["steps"], row["replicate"]), []).append(row)
        if not groups:
            continue
        entries = []
        for (model, retained, replicate), rows in groups.items():
            dimensions, observations = SHAPES[model]
            expected = {(device, kernel, arm) for device, kernel in COMBINATIONS for arm in ARMS[retained]}
            identities = [(row["device"], row["kernel"], row["arm"]) for row in rows]
            if (len(identities) != len(expected) or set(identities) != expected
                    or any(row["chains"] != 4 or row["input_set"] != "qualification" for row in rows)):
                raise ValueError(f"Incomplete Gaussian pairs in batch {batch['batch']}")
            entries.append(dict(model=model, dimension=dimensions, rows=observations, retained=retained,
                                replicate=replicate, chains=4, task_ids=[row["task_id"] for row in rows]))
        result.append(dict(batch=batch["batch"], stage=batch["stage"], inputs=entries,
                           task_count=sum(len(entry["task_ids"]) for entry in entries)))
    task_ids = [task for batch in result for entry in batch["inputs"] for task in entry["task_ids"]]
    expected = {row["task_id"] for row in inventory if row["model"] in SHAPES}
    if len(task_ids) != len(expected) or set(task_ids) != expected:
        raise ValueError("Gaussian input groups do not cover the original qualification inventory")
    return result


def describe(batch_number=None):
    plan = grouped_plan()
    if batch_number is not None:
        plan = [batch for batch in plan if batch["batch"] == batch_number]
        if not plan:
            raise ValueError("The requested batch has no planned Gaussian qualification")
    inventory = json.dumps(tasks(), sort_keys=True, separators=(",", ":")).encode()
    decisions = ROOT / "docs/prospective-first-use-v1/DECISIONS.md"
    return dict(identity="prospective-first-use-v1", scope="Gaussian qualification input grouping only",
                plan_sha256=hashlib.sha256(inventory).hexdigest(),
                decisions_sha256=hashlib.sha256(decisions.read_bytes()).hexdigest(), batches=plan,
                gaussian_tasks=sum(batch["task_count"] for batch in plan),
                input_groups=sum(len(batch["inputs"]) for batch in plan), new_sampling_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--batch", type=int)
    args = parser.parse_args()
    result = describe(args.batch)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
