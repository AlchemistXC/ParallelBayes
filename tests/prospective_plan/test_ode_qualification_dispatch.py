import hashlib
from pathlib import Path
import shutil
import sys

import numpy as np
import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/prospective_plan'))
from first_use_calibration import WINDOWS, calibrate
from ode_proxy_replay import NAMES, verify_delivery
from ode_worker_native_gate import check_saved_proof
from run_ode_qualification import dispatch_plan, file_hash, policy_path
from windows_ode_campaign import NUMBERS, calibration_order
from nuts_long import save


def test_proxy_frame_rejects_wrong_budget_and_missing_cells():
    normal = policy_path('ode_normal:1024=normal')
    fast = policy_path('ode_fast:1024=fast')
    groups, _ = dispatch_plan(17, [normal])
    assert sum(len(group['tasks']) for group in groups) == 16
    with pytest.raises(ValueError, match='needs its own'):
        dispatch_plan(18, [normal])
    with pytest.raises(ValueError, match='needs its own'):
        dispatch_plan(23, [normal, fast])
    both = [policy_path(f'{model}:4096={model}') for model in ('ode_normal', 'ode_fast')]
    groups, _ = dispatch_plan(23, both)
    assert sum(len(group['tasks']) for group in groups) == 24
    with pytest.raises(ValueError, match='restricted'):
        dispatch_plan(28, both)


def test_calibration_distinguishes_ode_development_from_gaussian_and_failed_windows():
    records = [dict(input_sha256=hashlib.sha256(str(i).encode()).hexdigest(), dimension=8, rows=21,
                    predicted={w: 1.2 for w in WINDOWS}, observed={w: 1.3 for w in WINDOWS}) for i in range(9)]
    records[-1]['observed'][32] = None
    config = dict(fit_input_sha256s=['a'*64], model_sha256='b'*64)
    result = calibrate(records, input_domain='ode_fast', **config)
    assert result['input_domain'] == 'ode_fast' and result['threshold_infinite']
    assert result['failed_observations'] == [{'input_sha256': records[-1]['input_sha256'], 'window': 32}]
    with pytest.raises(ValueError, match='row count'):
        calibrate(records, **config)


def test_ode_r_delivery_reconstructs_endpoint_and_rejects_changed_transport(tmp_path):
    from ode_reference import states_and_sensitivities
    center = np.log([.5, .025, .75, .025, 24., 12., .2, .2])
    kept = np.tile(center, (2, 4, 1))
    states, _ = states_and_sensitivities(center)
    functions = np.broadcast_to(np.exp([center[0], states[-1,0]]), (2, 4, 2))
    folder = tmp_path / 'r-diagnostics'
    folder.mkdir()
    input_file = folder / 'draws.f64'
    input_file.write_bytes(np.concatenate((kept, functions), axis=-1).astype('<f8').tobytes(order='F'))
    shutil.copyfile(input_file, folder / 'draws.f64.roundtrip')
    posterior = folder / 'posterior.json'
    save(posterior, {'results': {'joint': [dict(variable=name) for name in (*NAMES, 'alpha', 'hare_t20')]}})
    save(tmp_path / 'result.json', dict(delivery=dict(roundtrip_sha256=file_hash(input_file),
                                                       diagnostics_sha256=file_hash(posterior))))
    assert verify_delivery(tmp_path, kept)['max_absolute_log_state_error'] < 1e-12
    with pytest.raises(ValueError, match='transport coordinates'):
        verify_delivery(tmp_path, kept + .01)


def test_controller_requires_one_measured_policy_for_each_model_and_budget():
    blocks = calibration_order()
    assert tuple(blocks) == NUMBERS
    assert blocks[17] == blocks[19] == blocks[21] == [('ode_normal', 1024)]
    assert blocks[18] == blocks[20] == blocks[22] == [('ode_fast', 1024)]
    assert blocks[23] == blocks[24] == blocks[25] == [('ode_fast', 4096), ('ode_normal', 4096)]


def test_frozen_worker_claim_cannot_substitute_fifteen_paths(tmp_path):
    import ode_worker_native_gate as gate
    files = {name: file_hash(gate.ROOT / name) for name in gate.SOURCES}
    proof = tmp_path / 'test-proof.json'
    save(proof, dict(passed=True, checked_paths=16, new_sampling_calls=0, formal_held_out_calls=0,
                     devices={'cpu': {'paths': [None]*8}, 'cuda': {'paths': [None]*7}},
                     numerical_source_sha256s=files))
    with pytest.raises(ValueError, match='does not bind'):
        check_saved_proof(proof)
