import json
from pathlib import Path
import sys

import numpy as np
import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/prospective_plan'))
from replay_qualification_diagnostics import METRICS, compare_reports, file_hash, verify_transport


def test_r_diagnostic_replay_preserves_undefined_quantities():
    scope = dict(scope='synthetic prospective development', independent_unit='one four-chain input')
    transport = dict(scope, fits=[dict(names=['q0'])])
    metrics = dict.fromkeys(METRICS, 1.0)
    original = dict(scope, results={'joint': [dict(metrics, variable='q0', rhat=None)]})
    equivalent = dict(scope, results={'joint': [dict(metrics, variable='q0', rhat=None, mean=1.000000001)]})
    changed = dict(scope, results={'joint': [dict(metrics, variable='q0', rhat=1.0)]})
    assert compare_reports(original, equivalent, transport) == dict(variables=1, undefined={'rhat': 1}, differences=[])
    assert compare_reports(original, changed, transport)['differences'] == [
        dict(variable='q0', metric='rhat', original=None, rebuilt=1.0)]


def test_diagnostics_bind_retained_draws_and_iteration_chain_variable_order(tmp_path):
    work = tmp_path / 'attempt-example' / 'work'
    directory = work / 'r-diagnostics'
    directory.mkdir(parents=True)
    paths = np.arange(4 * 5 * 2, dtype='<f8').reshape(4, 5, 2)
    path_file = work / 'path.npz'
    np.savez(path_file, path=paths)
    transport = dict(scope='synthetic prospective development', independent_unit='one four-chain input',
                     fits=[dict(id='joint', input='draws.f64', shape=[3, 4, 2], names=['q0', 'q1'])])
    (directory / 'transport.json').write_text(json.dumps(transport), encoding='utf-8')
    posterior = directory / 'posterior.json'
    posterior.write_text('{}', encoding='utf-8')
    payload = paths[:, -3:].transpose(1, 0, 2)

    def write_delivery(order):
        for name in ('draws.f64', 'draws.f64.roundtrip'):
            (directory / name).write_bytes(payload.tobytes(order=order))
        receipt = dict(status='completed', path_sha256=file_hash(path_file),
                       delivery=dict(variables=2, r_exit=0, roundtrip_sha256=file_hash(directory / 'draws.f64'),
                                     diagnostics_sha256=file_hash(posterior)))
        (work / 'result.json').write_text(json.dumps(receipt), encoding='utf-8')
        artifacts = [dict(path=path.relative_to(tmp_path).as_posix(), sha256=file_hash(path))
                     for path in work.rglob('*') if path.is_file()]
        return dict(task_id='example', artifacts=artifacts)

    assert verify_transport(write_delivery('F'), tmp_path, dict(steps=3))[0] == directory
    with pytest.raises(ValueError, match='coordinates differ'):
        verify_transport(write_delivery('C'), tmp_path, dict(steps=3))
