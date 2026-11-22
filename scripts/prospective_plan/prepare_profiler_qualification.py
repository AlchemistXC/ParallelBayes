"""Bind the 24 profiling calls to the prespecified six four-chain qualification inputs."""

import argparse
import hashlib
import json
from pathlib import Path

from audit_qualification import file_hash
from gaussian_evidence import json_read
from gaussian_qualification_plan import ROOT
from prepare_gaussian_qualification import verify as verify_gaussian
from ode_proxy_inputs import verify as verify_ode
from nuts_long import save


GAUSSIAN = 'gaussian_d128_m256'
ODE = 'ode_normal'
EXECUTORS = ('sequential', 'quasi_deer')
BACKENDS = ('eager', 'inductor')
ROOT_KEYS = ('gaussian3', 'gaussian6', 'ode')


def plan():
    for model in (GAUSSIAN, ODE):
        for replicate in (1, 2, 3):
            if model == GAUSSIAN:
                location = 'gaussian3' if replicate == 1 else 'gaussian6'
                name = f'{model}-n1024-r{replicate}'
            else:
                location, name = 'ode', f'{model}-1024-r{replicate}'
            yield model, replicate, location, name


def workload(model, replicate, location, name, digest, tape):
    for executor in EXECUTORS:
        for backend in BACKENDS:
            identity = dict(scope='qualification-profiler-v1', model=model, replicate=replicate,
                            source_group=location, source_directory=name, manifest_sha256=digest,
                            tape_file_sha256=tape, device='cuda', dtype='float64', chains=4,
                            kernel='mala', retained=1024, discard=512, executor=executor,
                            window=32 if executor == 'quasi_deer' else None, backend_requested=backend)
            canonical = json.dumps(identity, sort_keys=True, separators=(',', ':')).encode()
            yield dict(identity, call_id=hashlib.sha256(canonical).hexdigest())


def bind(roots):
    if set(roots) != set(ROOT_KEYS):
        raise ValueError('All three original input bundle roots are required')
    seals = {'gaussian3': verify_gaussian(roots['gaussian3'], 3),
             'gaussian6': verify_gaussian(roots['gaussian6'], 6), 'ode': verify_ode(roots['ode'])}
    calls = []
    for model, replicate, location, name in plan():
        relative = roots[location] / name / 'manifest.json'
        manifest = json_read(relative)
        if (manifest['model'], manifest['replicate'], manifest['retained'], manifest['discard']) != (
                model, replicate, 1024, 512):
            raise ValueError('The actual profiler input differs from the prespecified replicate')
        calls.extend(workload(model, replicate, location, name, file_hash(relative), manifest['files']['tape.npz']))
    if (len(calls) != 24 or len({row['call_id'] for row in calls}) != 24
            or len({row['tape_file_sha256'] for row in calls}) != 6):
        raise ValueError('Invalid six-input pairing or 24-call denominator')
    return dict(schema='prospective-qualification-profiler-inputs-v1',
                decisions_sha256=file_hash(ROOT / 'docs/prospective-first-use-v1/DECISIONS.md'),
                source_seals={location: receipt['frozen_sha256'] for location, receipt in seals.items()},
                calls=calls, qualification_repetitions_added=0, formal_held_out_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'verify'))
    parser.add_argument('record', type=Path)
    parser.add_argument('--gaussian3', type=Path, required=True)
    parser.add_argument('--gaussian6', type=Path, required=True)
    parser.add_argument('--ode', type=Path, required=True)
    args = parser.parse_args()
    record = bind({key: getattr(args, key) for key in ROOT_KEYS})
    if args.action == 'prepare':
        save(args.record, record)
    elif json_read(args.record) != record:
        raise ValueError('The profiler plan or the sealed source data changed')
    print(json.dumps(dict(calls=len(record['calls']), original_inputs=6, sha256=file_hash(args.record),
                          sampling_calls=0, formal_held_out_calls=0)))


if __name__ == '__main__':
    main()
