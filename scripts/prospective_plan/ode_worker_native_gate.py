"""Require the native ODE interface proof before timed split calibration or qualification."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

import numpy as np

from audit_qualification import file_hash
from gaussian_evidence import json_read
from gaussian_qualification_plan import ROOT
from ode_proxy_replay import reference
from windows_gaussian_campaign import job_closed
from nuts_long import save
from parallelbayes.reference import numpy_reference


SOURCES = (
    'r-package/inst/python/parallelbayes/torch_backend/executors.py',
    'r-package/inst/python/parallelbayes/torch_backend/sampling.py',
    'scripts/prospective_torch/ode_proxy_first_use.py', 'scripts/prospective_torch/ode_window_maps.py',
    'scripts/prospective_torch/ode_candidate.py', 'scripts/prospective_torch/ode_reference.py',
    'scripts/prospective_torch/ode_retry_cpu.py', 'scripts/prospective_torch/gaussian_first_use.py',
)
CASES = {'rwm-sequential', 'rwm-w2', 'mala-sequential', 'mala-w2'}


def source_binding(commit):
    actual = {name: file_hash(ROOT / name) for name in SOURCES}
    for name, value in actual.items():
        raw = subprocess.check_output(['git', 'show', f'{commit}:{name}'], cwd=ROOT)
        if sha256(raw).hexdigest() != value:
            raise ValueError(f'Smoke evidence used different numerical source bytes: {name}')
    return actual


def check_path(folder, row, solve_input):
    file = folder / f"{row['name']}.npz"
    if file_hash(file) != row['raw_sha256']:
        raise ValueError('Native ODE short path changed')
    with np.load(file, allow_pickle=False) as raw:
        saved, events = raw['path'], raw['accept']
    kernel = row['name'].split('-', 1)[0]
    model = reference(solve_input)
    initial, noise, uniforms = (solve_input[key] for key in ('initial', 'noise', 'log_uniform'))
    expected, expected_events = map(np.stack, zip(*(numpy_reference(model, kernel, q, z, u,
        .01 if kernel == 'rwm' else 1e-5) for q,z,u in zip(initial,noise,uniforms,strict=True)), strict=True))
    prior = np.concatenate((initial[:, None], saved[:, :-1]), axis=1)
    errors = np.abs(saved - expected) / (1e-8 + 1e-8 * np.abs(expected))
    if (saved.shape != (4, 2, 8) or events.dtype != np.bool_ or not np.isfinite(errors).all()
            or errors.max() > 1 or not np.array_equal(events, expected_events)
            or not np.array_equal(saved[~events], prior[~events])):
        raise ValueError('Short native ODE path or acceptances failed independent readback')
    return file_hash(file)


def verify_native_smoke(root, rscript):
    proof, commits = {}, set()
    for device in ('cpu', 'cuda'):
        owner = root / 'owned' / device
        closure = job_closed(owner)
        command = json_read(owner / 'started.json')
        commits.add(command['source_commit'])
        cmd = command['command']
        if (Path(cmd[0]).resolve() != Path(sys.executable).resolve()
                or Path(cmd[cmd.index('--rscript')+1]).resolve() != rscript.resolve()
                or cmd[cmd.index('--device')+1] != device
                or not any(Path(arg).name == 'validate_ode_qualification_worker.py' for arg in cmd)):
            raise ValueError('Short native ODE validation used different commands or runtimes')
        receipt = root / device / 'receipt.json'
        result = json_read(receipt)
        if result['passed'] is not True or {row['target'] for row in result['models']} != {'normal', 'fast'}:
            raise ValueError('The complete two-model native ODE check is required')
        measured = []
        for model in result['models']:
            folder = root / device / model['target']
            inputs = folder / 'actual-inputs.npz'
            if (model['passed'] is not True or model['device'] != device or model['qualification_calls'] != 0
                    or model['formal_held_out_calls'] != 0 or len(model['cases']) != 4
                    or {row['name'] for row in model['cases']} != CASES
                    or file_hash(inputs) != model['inputs_sha256']):
                raise ValueError('Native ODE smoke inputs or boundary changed')
            with np.load(inputs, allow_pickle=False) as arrays:
                sources = {name: arrays[name] for name in arrays.files}
            for case in model['cases']:
                if (case['passed'] is not True or case['diagnostics']['tensor_device'].split(':')[0] != device
                        or case['diagnostics']['tensor_dtype'] != 'torch.float64'):
                    raise ValueError('The short ODE execution was not native float64 on the requested device')
                measured.append(check_path(folder, case, sources))
            delivery = model['delivery']
            rdata = folder / 'r-diagnostics'
            if (delivery['variables'] != 10 or delivery['r_exit'] != 0
                    or file_hash(rdata/'draws.f64') != delivery['roundtrip_sha256']
                    or file_hash(rdata/'draws.f64.roundtrip') != delivery['roundtrip_sha256']
                    or file_hash(rdata/'posterior.json') != delivery['diagnostics_sha256']):
                raise ValueError('The short ODE R roundtrip changed')
        proof[device] = dict(closure=closure, receipt_sha256=file_hash(receipt), paths=measured)
    if len(commits) != 1:
        raise ValueError('CPU and CUDA smoke evidence used different source commits')
    commit, = commits
    return dict(passed=True, checked_paths=16, source_commit=commit, numerical_source_sha256s=source_binding(commit),
                devices=proof, new_sampling_calls=0, formal_held_out_calls=0)


def check_saved_proof(path):
    proof = json_read(path)
    if (proof['passed'] is not True or proof['checked_paths'] != 16 or proof['new_sampling_calls'] != 0
            or proof['formal_held_out_calls'] != 0 or set(proof['devices']) != {'cpu', 'cuda'}
            or any(len(row['paths']) != 8 for row in proof['devices'].values())
            or proof['numerical_source_sha256s'] != {name: file_hash(ROOT / name) for name in SOURCES}):
        raise ValueError('The original CPU/CUDA ODE gate does not bind this numerical source')
    return file_hash(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('smoke', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--rscript', type=Path, required=True)
    args = parser.parse_args()
    save(args.output, verify_native_smoke(args.smoke, args.rscript))


if __name__ == '__main__':
    main()
