"""Seal synthetic logistic qualification and independent development inputs."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import expit

from audit_qualification import file_hash
from first_use_policy import DISCARD
from gaussian_evidence import audit, source_array, Model
from qualification_batches import batches
from qualification_inventory import tasks


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts/prospective_torch"))
from logistic_reference import gradient, log_density
from nuts_long import save, save_arrays


MODEL = "logistic_proxy"
DIMENSION, GROUPS, RETAINED = 130, 128, 1024
STEPS = {"rwm":.0001,"mala":.0001}
ROLES = {"fit":6101,"calibration":6102,"qualification":6103}
FILES = {"target.npz","probe.npz","tape.npz"}
NAMES = ["mu","log_tau",*(f"z_{i+1}" for i in range(GROUPS))]


def frame():
    planned = {row["task_id"]:row for row in tasks() if row["model"]==MODEL}
    result = {block["batch"]: [planned[task] for task in block["task_ids"] if task in planned]
              for block in batches() if block["stage"]==MODEL}
    if len(result)!=3 or any(len(rows)!=16 or len({row["replicate"] for row in rows})!=1 for rows in result.values()):
        raise ValueError("The logistic qualification frame changed")
    return result


def declaration(role, index):
    limit = 9 if role=="calibration" else 3
    if role not in ROLES or not 1<=index<=limit:
        raise ValueError("No such independent logistic proxy input")
    record = dict(scope=f"logistic_proxy_{role}",index=index,model=MODEL,dimension=DIMENSION,rows=GROUPS,
                  retained=RETAINED,discard=DISCARD,fixed_steps=STEPS,
                  coordinate_id="noncentered-log-tau-v1",geometry="identity",
                  seed_address=[20261122,109817,ROLES[role],index])
    if role=="qualification":
        number, rows = next((number,rows) for number,rows in frame().items() if rows[0]["replicate"]==index)
        record.update(batch=number,replicate=index,task_ids=[row["task_id"] for row in rows])
    return record


def write(folder, role, index):
    record = declaration(role,index)
    if folder.exists():
        verify_input(folder, role, index)
        return
    folder.mkdir(parents=True)
    target_rng, initial_rng, probe_rng, tape_rng = map(
        np.random.default_rng,np.random.SeedSequence(record["seed_address"]).spawn(4))
    trials = target_rng.integers(5,25,size=GROUPS)
    successes = target_rng.binomial(trials,expit(-.2+.9*target_rng.normal(size=GROUPS)))
    initial = initial_rng.normal(0,.02,(4,DIMENSION))
    save_arrays(folder/"target.npz",trials=trials,successes=successes,initial=initial)
    for name,generator,length in (("probe.npz",probe_rng,64),("tape.npz",tape_rng,RETAINED+DISCARD)):
        shape = (4,length,DIMENSION)
        save_arrays(folder/name,noise=generator.standard_normal(shape),
                    log_uniform=np.log(1-generator.random(shape[:2])),
                    directions=np.where(generator.integers(0,2,size=shape)==1,1.,-1.))
    save(folder/"manifest.json",dict(record,files={name:file_hash(folder/name) for name in sorted(FILES)}))


def verify_input(folder, role, index):
    record = json.loads((folder/"manifest.json").read_bytes())
    assets = record.pop("files")
    if record!=declaration(role,index) or set(assets)!=FILES:
        raise ValueError("Logistic proxy input or task identity differs")
    target = source_array(folder,dict(files=assets),"target.npz")
    trials, successes, initial = (target[name] for name in ("trials","successes","initial"))
    if (trials.shape!=(GROUPS,) or successes.shape!=(GROUPS,) or initial.shape!=(4,DIMENSION)
            or trials.dtype.kind not in "iu" or successes.dtype.kind not in "iu" or initial.dtype!=np.float64
            or np.any(trials<5) or np.any(trials>24) or np.any(successes<0) or np.any(successes>trials)
            or not np.isfinite(initial).all()):
        raise ValueError("Invalid synthetic logistic data or initial coordinates")
    for name,n in (("probe.npz",64),("tape.npz",RETAINED+DISCARD)):
        tape = source_array(folder,dict(files=assets),name)
        if set(tape)!={"noise","log_uniform","directions"}:
            raise ValueError("Wrong logistic random-array frame")
        noise,logu,directions = (tape[k] for k in ("noise","log_uniform","directions"))
        shape = (4,n,DIMENSION)
        if (noise.shape!=shape or directions.shape!=shape or logu.shape!=shape[:2]
                or any(a.dtype!=np.float64 or not np.isfinite(a).all() for a in tape.values())
                or np.any(logu>0) or not np.all(np.abs(directions)==1)):
            raise ValueError("Invalid actual logistic random arrays")
    return assets


def reference(target):
    trials, successes = target["trials"],target["successes"]
    density = lambda q:log_density(q,trials,successes)
    grad = lambda q:gradient(q,trials,successes)
    return Model({},DIMENSION,density,density,grad,np.asarray,NAMES)


def replay(folder, attempt, kernel):
    return audit(folder,attempt,kernel,reference_factory=reference)


def sources():
    paths = ["scripts/prospective_plan/logistic_proxy_inputs.py",
             "scripts/prospective_torch/logistic_reference.py","scripts/prospective_torch/logistic.py",
             "scripts/prospective_torch/logistic_adapter.py","scripts/prospective_torch/nuts_long.py",
             "docs/prospective-first-use-v1/DECISIONS.md"]
    return {name:file_hash(ROOT/name) for name in paths}


def prepare(root):
    root.mkdir()
    for index in (1,2,3):
        write(root/f"replicate-{index}","qualification",index)
    save(root/"FROZEN.json",dict(scope="synthetic logistic qualification inputs", sources=sources(),
         manifests={f"replicate-{i}":file_hash(root/f"replicate-{i}"/"manifest.json") for i in (1,2,3)}))


def verify(root):
    seal_path = root/"FROZEN.json"
    seal = json.loads(seal_path.read_bytes())
    if (seal["scope"]!="synthetic logistic qualification inputs" or seal["sources"]!=sources()
            or set(seal["manifests"])!={f"replicate-{i}" for i in (1,2,3)}):
        raise ValueError("Logistic proxy input seal or source differs")
    actual = set()
    for index in (1,2,3):
        name = f"replicate-{index}"
        folder = root/name
        if file_hash(folder/"manifest.json")!=seal["manifests"][name]:
            raise ValueError("Logistic proxy input manifest changed")
        assets = verify_input(folder,"qualification",index)
        actual.update(assets.values())
    if len(actual)!=9:
        raise ValueError("The actual proxy inputs are not distinct")
    return dict(sealed_inputs=3,planned_tasks=48,batches=list(frame()),
                frozen_sha256=file_hash(seal_path),new_sampling_calls=0,formal_held_out_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("prepare","verify"))
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    if args.action=="prepare":
        prepare(args.output)
    print(json.dumps(verify(args.output)))


if __name__=="__main__":
    main()
