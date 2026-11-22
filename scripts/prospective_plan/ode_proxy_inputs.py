"""Seal only synthetic ODE input arrays for the prespecified qualification frame."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np

from audit_qualification import file_hash
from first_use_policy import DISCARD
from gaussian_evidence import json_read, source_array
from qualification_batches import batches
from qualification_inventory import tasks


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/prospective_torch'))
from nuts_long import save, save_arrays
from ode_reference import states_and_sensitivities


MODELS = {'ode_normal': 1, 'ode_fast': 2}
DOMAIN = {'fit': 7311, 'calibration': 7312, 'qualification': 7313}
STEPS = {'rwm': .01, 'mala': 1e-5}
FILES = {'target.npz', 'probe.npz', 'tape.npz'}
SCOPE = 'synthetic ODE qualification inputs v1'


def frame():
    planned = {row['task_id']: row for row in tasks() if row['model'] in MODELS}
    result = {}
    for block in batches():
        groups = {}
        for task_id in block['task_ids']:
            if task_id not in planned:
                continue
            row = planned[task_id]
            key = (row['model'], row['steps'], row['replicate'])
            group = groups.setdefault(key, dict(model=key[0], retained=key[1], replicate=key[2], tasks=[]))
            group['tasks'].append(row)
        if groups:
            result[block['batch']] = list(groups.values())
    if sum(len(group['tasks']) for block in result.values() for group in block) != 256:
        raise ValueError('The ODE qualification frame changed')
    return result


def declaration(role, model, retained, replicate):
    if role not in DOMAIN or model not in MODELS or retained not in (1024, 4096, 16384):
        raise ValueError('The synthetic ODE input address is outside its authorized namespace')
    if (not isinstance(replicate, int) or isinstance(replicate, bool)
            or not 1 <= replicate <= (9 if role == 'calibration' else 5 if role == 'qualification' else 3)
            or (model == 'ode_normal' and retained == 16384)):
        raise ValueError('No such independent synthetic ODE input')
    record = dict(scope=f'ode_proxy_{role}', model=model, retained=retained, replicate=replicate,
                  discard=DISCARD, dimension=8, rows=21, fixed_steps=STEPS, prior_scale=.30,
                  coordinate_id='log-eight-v1', geometry='identity',
                  seed_address=[20261122, 829037, DOMAIN[role], MODELS[model], retained, replicate])
    if role == 'qualification':
        for number, block in frame().items():
            for group in block:
                if (group['model'], group['retained'], group['replicate']) == (model, retained, replicate):
                    return dict(record, batch=number, task_ids=[row['task_id'] for row in group['tasks']])
        raise ValueError('Synthetic ODE qualification input is outside the planned batches')
    return record


def write(folder, role, model, retained, replicate):
    record = declaration(role, model, retained, replicate)
    if folder.exists():
        verify_input(folder, record)
        return
    folder.mkdir(parents=True)
    streams = np.random.SeedSequence(record['seed_address']).spawn(4)
    data_rng, initial_rng, probe_rng, tape_rng = map(np.random.default_rng, streams)
    center = np.log(np.r_[np.array([.50, .025, .75, .025]) * MODELS[model], [24., 12., .20, .20]])
    exact, _ = states_and_sensitivities(center)
    observations = exact + data_rng.normal(0, .20, exact.shape)
    initial = center + initial_rng.normal(0, .015, (4, 8))
    save_arrays(folder / 'target.npz', observations=observations, center=center, initial=initial)
    for name, generator, length in (('probe.npz', probe_rng, 64), ('tape.npz', tape_rng, retained + DISCARD)):
        shape = (4, length, 8)
        save_arrays(folder / name, noise=generator.standard_normal(shape),
                    log_uniform=np.log(1 - generator.random(shape[:2])),
                    directions=np.where(generator.integers(0, 2, size=shape) == 1, 1., -1.))
    save(folder / 'manifest.json', dict(record, files={name: file_hash(folder / name) for name in sorted(FILES)}))


def verify_input(folder, declaration_record):
    record = json_read(folder / 'manifest.json')
    assets = record.pop('files')
    if record != declaration_record or set(assets) != FILES:
        raise ValueError('Synthetic ODE input declaration differs')
    binding = dict(files=assets)
    target = source_array(folder, binding, 'target.npz')
    shapes = {'observations': (21, 2), 'center': (8,), 'initial': (4, 8)}
    if set(target) != set(shapes) or any(array.shape != shapes[key] or array.dtype != np.float64
                                     or not np.isfinite(array).all() for key, array in target.items()):
        raise ValueError('Invalid synthetic ODE data or initial coordinates')
    for name, length in (('probe.npz', 64), ('tape.npz', record['retained'] + DISCARD)):
        tape = source_array(folder, binding, name)
        shapes = dict(noise=(4, length, 8), directions=(4, length, 8), log_uniform=(4, length))
        if (set(tape) != set(shapes) or any(array.shape != shapes[key] or array.dtype != np.float64
                                          or not np.isfinite(array).all() for key, array in tape.items())
                or np.any(tape['log_uniform'] > 0) or not np.all(np.abs(tape['directions']) == 1)):
            raise ValueError('Invalid actual ODE random arrays')
    return assets


def planned_inputs():
    return {f"{group['model']}-{group['retained']}-r{group['replicate']}":
            (group['model'], group['retained'], group['replicate'])
            for block in frame().values() for group in block}


def sources():
    paths = ('scripts/prospective_plan/ode_proxy_inputs.py', 'scripts/prospective_plan/qualification_inventory.py',
             'scripts/prospective_plan/qualification_batches.py', 'scripts/prospective_torch/ode_reference.py',
             'scripts/prospective_torch/nuts_long.py', 'docs/prospective-first-use-v1/DECISIONS.md')
    return {name: file_hash(ROOT / name) for name in paths}


def prepare(root):
    root.mkdir()
    plan = planned_inputs()
    for name, address in plan.items():
        write(root / name, 'qualification', *address)
    manifest_hashes = {name: file_hash(root / name / 'manifest.json') for name in plan}
    save(root / 'FROZEN.json', dict(scope=SCOPE, sources=sources(), manifests=manifest_hashes))


def verify(root):
    seal_path = root / 'FROZEN.json'
    seal = json_read(seal_path)
    plan = planned_inputs()
    if (seal['scope'] != SCOPE or seal['sources'] != sources() or set(seal['manifests']) != set(plan)
            or {p.name for p in root.iterdir()} != set(plan) | {'FROZEN.json'}):
        raise ValueError('Synthetic ODE input seal or source differs')
    asset_hashes = set()
    for name, address in plan.items():
        folder = root / name
        if (file_hash(folder / 'manifest.json') != seal['manifests'][name]
                or {p.name for p in folder.iterdir()} != FILES | {'manifest.json'}):
            raise ValueError('Synthetic ODE input manifest or files changed')
        asset_hashes.update(verify_input(folder, declaration('qualification', *address)).values())
    if len(asset_hashes) != len(plan) * len(FILES):
        raise ValueError('Synthetic ODE inputs must be independent across addresses')
    return dict(inputs=len(plan), tasks=256, batches=list(frame()), frozen_sha256=file_hash(seal_path),
                sampling_calls=0, formal_held_out_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'verify'))
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.action == 'prepare':
        prepare(args.output)
    print(json.dumps(verify(args.output)))


if __name__ == '__main__':
    main()
