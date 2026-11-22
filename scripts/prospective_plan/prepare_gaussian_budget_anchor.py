"""Seal an auxiliary 4096-step Gaussian input for the longest-budget forecast update."""

import argparse
import hashlib
import json
from pathlib import Path

from audit_qualification import file_hash
from first_use_policy import DISCARD
from gaussian_input_arrays import check, write
from gaussian_qualification_plan import SHAPES
from qualification_inventory import COMBINATIONS
from nuts_long import save


MODELS = ("gaussian_d8_m256","gaussian_d128_m65536")
ROOT = Path(__file__).resolve().parents[2]


def assignments(model):
    records = []
    for device,kernel in COMBINATIONS:
        for arm in ("first_use","sequential"):
            row = dict(scope="gaussian_budget_anchor", model=model, device=device, kernel=kernel,
                       arm=arm, retained=4096)
            address = json.dumps(row,sort_keys=True,separators=(",",":")).encode()
            records.append(dict(row,task_id=hashlib.sha256(address).hexdigest()))
    return records


def declaration(original, model):
    if model not in MODELS:
        raise ValueError("Only the two planned longest Gaussian costs have auxiliary anchors")
    forecast = json.loads(original.read_bytes())
    required = {(device,kernel,arm) for device,kernel in COMBINATIONS for arm in ("first_use","sequential")}
    if (forecast["revision"]!="1024_anchor" or forecast["target_retained"]!=16384
            or forecast["new_sampling_calls"]!=0 or len(forecast["estimates"])!=len(required)
            or {(row["device"],row["kernel"],row["arm"]) for row in forecast["estimates"]}!=required
            or {(row["device"],row["kernel"],row["arm"]) for row in forecast["observations"]}!=required
            or any(row["model"]!=model for row in forecast["estimates"])
            or any(row["model"]!=model or row["retained"]!=1024 for row in forecast["observations"])):
        raise ValueError("The original forecast must cover the same planned cost and workflows")
    dimension, rows = SHAPES[model]
    return dict(scope="gaussian_budget_anchor", model=model, dimension=dimension, rows=rows,
                retained=4096, discard=DISCARD, fixed_steps={"rwm":.01,"mala":.001},
                seed_address=[20261122,648071,5005,dimension,rows,4096,1],
                task_ids=[row["task_id"] for row in assignments(model)], original_sha256=file_hash(original))


def source_binding():
    names = ("scripts/prospective_plan/prepare_gaussian_budget_anchor.py",
             "scripts/prospective_plan/gaussian_input_arrays.py","scripts/prospective_torch/nuts_long.py")
    return {name:file_hash(ROOT/name) for name in names}


def prepare(original, model, root):
    manifest = declaration(original,model)
    root.mkdir()
    original_hash = manifest["original_sha256"]
    save(root/"intent.json",dict(scope="auxiliary forecast anchor only",qualification_grid_calls=0,
         formal_held_out_calls=0,original_forecast_sha256=original_hash,sources=source_binding()))
    group = root/"input"
    files = write(group,manifest["dimension"],manifest["rows"],manifest["retained"],manifest["seed_address"])
    save(group/"manifest.json",dict(manifest,files=files))
    save(root/"FROZEN.json",dict(intent_sha256=file_hash(root/"intent.json"),
                               manifest_sha256=file_hash(group/"manifest.json")))


def verify(original, model, root):
    expected = declaration(original,model)
    seal_path = root/"FROZEN.json"
    seal = json.loads(seal_path.read_bytes())
    intent_path = root/"intent.json"
    intent = json.loads(intent_path.read_bytes())
    source = root/"input"
    manifest_path = source/"manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    assets = manifest.pop("files")
    if (manifest!=expected or intent["sources"]!=source_binding() or intent["qualification_grid_calls"]!=0
            or intent["formal_held_out_calls"]!=0 or intent["original_forecast_sha256"]!=expected["original_sha256"]
            or seal["intent_sha256"]!=file_hash(intent_path) or seal["manifest_sha256"]!=file_hash(manifest_path)):
        raise ValueError("The auxiliary forecast anchor seal differs")
    old = json.loads(original.read_bytes())["observations"]
    if assets["tape.npz"] in {row["tape_sha256"] for row in old}:
        raise ValueError("A newer forecast needs an independent actual input")
    result = check(source,expected["dimension"],expected["rows"],expected["retained"],assets)
    return dict(model=model,retained=4096,auxiliary_workflows=len(expected["task_ids"]),qualification_grid_calls=0,
                new_sampling_calls=0,frozen_sha256=file_hash(seal_path),sufficient_statistic_errors=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("prepare","verify"))
    parser.add_argument("--original-forecast",required=True,type=Path)
    parser.add_argument("--model",required=True,choices=MODELS)
    parser.add_argument("--output",required=True,type=Path)
    args = parser.parse_args()
    if args.action=="prepare":
        prepare(args.original_forecast,args.model,args.output)
    print(json.dumps(verify(args.original_forecast,args.model,args.output)))


if __name__=="__main__":
    main()
