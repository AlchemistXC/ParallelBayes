"""Generate and independently audit only authorized synthetic Gaussian work."""
from pathlib import Path
import hashlib
import json
import sys

import numpy as np

from audit_qualification import file_hash

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'r-package/inst/python'))
from parallelbayes.reference import Model, numpy_reference
from gaussian_qualification_plan import SHAPES


REPRESENTATIVE_GAUSSIAN = 'gaussian_d8_m256'
GAUSSIAN_CALIBRATION_MODELS = SHAPES
GAUSSIAN_CALIBRATION_BUDGETS = {
    'gaussian_d8_m256': (1024,4096),
    'gaussian_d8_m2048': (256,4096),
    'gaussian_d8_m65536': (1024,),
    'gaussian_d128_m256': (1024,),
    'gaussian_d128_m16384': (256,4096),
    'gaussian_d128_m65536': (1024,4096),
}


def json_read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def source_array(folder, intent, name):
    path = folder/name
    if file_hash(path) != intent['files'][name]:
        raise ValueError(f'Input checksum differs: {path}')
    with np.load(path, allow_pickle=False) as data:
        return {key:data[key] for key in data.files}


def oracle(target):
    x, y = target['design'], target['response']
    precision, linear = x.T @ x + np.eye(x.shape[1]), x.T @ y
    def density(q):
        return float(q @ linear - .5 * q @ precision @ q)
    def gradient(q):
        return linear - precision @ q
    return Model({}, x.shape[1], density, density, gradient, np.asarray, [])


def audit(folder, attempt, kernel, *, reference_factory=oracle):
    intent = json_read(folder/'manifest.json')
    target = source_array(folder, intent, 'target.npz')
    main = source_array(folder, intent, 'tape.npz')
    receipt = json_read(attempt/'result.json')
    if receipt['input_manifest_sha256'] != file_hash(folder/'manifest.json'):
        raise ValueError('Attempt input identity differs')
    if receipt['status'] != 'completed':
        return dict(passed=False, reason=receipt['stopping_reason'])
    digest = hashlib.sha256()
    for name in sorted(main):
        array = np.ascontiguousarray(main[name], dtype='<f8')
        digest.update(name.encode())
        digest.update(str(array.shape).encode())
        digest.update(array.tobytes())
    if digest.hexdigest() != receipt['tape_sha256']:
        raise ValueError('Actual random array identity differs')
    if file_hash(attempt/'decision-before-tape.json') != receipt['decision_sha256']:
        raise ValueError('Pre-trajectory decision checksum differs')
    if file_hash(attempt/'path.npz') != receipt['path_sha256']:
        raise ValueError('Trajectory checksum differs')
    with np.load(attempt/'path.npz', allow_pickle=False) as result:
        path, accept = result['path'], result['accept']
    if path.shape != main['noise'].shape or accept.shape != path.shape[:2] or accept.dtype != np.bool_:
        raise ValueError('Unexpected delivered path shape')
    model = reference_factory(target)
    scale = intent['fixed_steps'][kernel]
    replay = [numpy_reference(model, kernel, q,z,u,scale) for q,z,u in
              zip(target['initial'], main['noise'], main['log_uniform'], strict=True)]
    expected, events = (np.stack(column) for column in zip(*replay, strict=True))
    previous = np.concatenate((target['initial'][:,None],path[:,:-1]),axis=1)
    err = np.abs(path-expected)/(1e-8+1e-8*np.abs(expected))
    mismatches = int(np.count_nonzero(accept!=events))
    self_mismatches = int(np.count_nonzero(np.any(path[~accept]!=previous[~accept], axis=-1)))
    evidence = receipt['diagnostics']
    solver_valid = evidence['status'] == 0 and evidence['confirmed'] == accept.size
    if receipt['effective_window'] and not receipt['fallback']:
        if kernel == 'mala':
            final = {entry['offset']:entry for entry in evidence['rounds']}
            solver_valid &= (list(final) == list(range(0, path.shape[1], receipt['effective_window']))
                             and all(row['residual'] <= 1 and row.get('projection_acceptance_consistent', True)
                                     for row in final.values()))
        else:
            end = 0
            for row in evidence['rounds']:
                prefix = row['confirmed_prefix']
                solver_valid &= row['offset'] == end and 0 < prefix <= min(receipt['effective_window'],path.shape[1]-end)
                end += prefix
            solver_valid &= end == path.shape[1]
    return dict(passed=bool(np.isfinite(path).all() and err.max()<=1 and not mismatches
                            and not self_mismatches and solver_valid),
                max_normalized_error=float(err.max()), acceptance_mismatches=mismatches,
                rejected=int(np.count_nonzero(~accept)), rejection_self_transition_mismatches=self_mismatches,
                solver_valid=bool(solver_valid), checked_warmup_and_retained=path.shape[1])
