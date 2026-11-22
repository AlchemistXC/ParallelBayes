"""Combine separately rooted qualification ledgers without copying or sampling."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath

from audit_qualification import audit, file_hash
from qualification_batches import batches


def within(root, value):
    relative = PurePosixPath(value)
    if not relative.parts or relative.is_absolute() or ".." in relative.parts or "\\" in value:
        raise ValueError(f"Unsafe qualification evidence directory: {value}")
    result = (root / Path(*relative.parts)).resolve(strict=True)
    if result == root or not result.is_relative_to(root) or not result.is_dir():
        raise ValueError(f"Qualification evidence directory escapes its root: {value}")
    return result


def destination_mapping(value):
    number, separator, directory = value.partition("=")
    if not separator or not number.isascii() or not number.isdecimal() or not directory:
        raise argparse.ArgumentTypeError("Expected BATCH_NUMBER=RELATIVE_DIRECTORY")
    return int(number), directory


def read_batches(artifact_root, sources):
    plan = {batch["batch"]: batch for batch in batches()}
    seen = set()
    directories = set()
    records = []
    bindings = []
    for index, name in sorted(sources):
        if index in seen or index not in plan:
            raise ValueError(f"Unknown or duplicate qualification batch number: {index}")
        directory = within(artifact_root, name)
        if directory in directories:
            raise ValueError(f"Qualification evidence directory was supplied twice: {name}")
        seen.add(index)
        directories.add(directory)
        relative = directory.relative_to(artifact_root).as_posix()
        ledger = directory / "qualification_ledger.jsonl"
        digest = file_hash(ledger)
        validated = audit(ledger, directory)
        source = ledger.read_bytes()
        if digest != validated["ledger_sha256"] or digest != hashlib.sha256(source).hexdigest():
            raise ValueError(f"Ledger changed while batch {index} was being read")
        expected = set(plan[index]["task_ids"])
        rows = [json.loads(line) for line in source.decode("utf-8").splitlines()]
        if {row["task_id"] for row in rows} - expected:
            raise ValueError(f"Ledger contains a task outside prespecified batch {index}")
        for row in rows:
            assets = [dict(asset, path=f"{relative}/{asset['path']}") for asset in row["artifacts"]]
            records.append(dict(row, artifacts=assets))
        bindings.append(dict(batch=index, directory=relative, planned=len(expected),
                             attempts=validated["total_attempts"], attempted_tasks=validated["attempted"],
                             ledger_sha256=digest))
    return records, bindings


def reconcile(artifact_root, sources, destination):
    artifact_root = artifact_root.resolve(strict=True)
    if not artifact_root.is_dir():
        raise ValueError("The common artifact root must be a directory")
    rows, bindings = read_batches(artifact_root, sources)
    if any(destination.resolve().is_relative_to(artifact_root / entry["directory"]) for entry in bindings):
        raise ValueError("Write the accounting output outside the source batch directories")
    destination.mkdir()
    ledger = destination / "qualification_ledger.jsonl"
    with ledger.open("x", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, allow_nan=False) + "\n")
    summary = audit(ledger, artifact_root)
    summary.update(batch_ledger_bindings=bindings, new_sampling_calls=0)
    with (destination / "accounting.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(summary, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-root", required=True, type=Path)
    parser.add_argument("--batch", action="append", required=True, type=destination_mapping)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = reconcile(args.artifact_root, args.batch, args.output)
    print(json.dumps({key: report[key] for key in ("planned", "attempted", "total_attempts",
                                                    "ledger_sha256", "new_sampling_calls")}))


if __name__ == "__main__":
    main()
