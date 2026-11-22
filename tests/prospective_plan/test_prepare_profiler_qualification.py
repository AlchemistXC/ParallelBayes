from collections import Counter
from pathlib import Path
import sys

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/prospective_plan'))
import prepare_profiler_qualification as profiles
from audit_profiler_qualification import inspect_call, profile_state


def test_six_fixed_inputs_with_equal_four_call_pairs(tmp_path, monkeypatch):
    fake = {location: tmp_path / location for location in profiles.ROOT_KEYS}
    for model, idx, location, name in profiles.plan():
        folder = fake[location] / name
        folder.mkdir(parents=True)
        profiles.save(folder / 'manifest.json', dict(model=model, replicate=idx, retained=1024, discard=512,
                                                    files={'tape.npz': name}))
    monkeypatch.setattr(profiles, 'verify_ode', lambda _: {'frozen_sha256': 'ode-seal'})
    monkeypatch.setattr(profiles, 'verify_gaussian', lambda _, n: {'frozen_sha256': f'gaussian-seal-{n}'})
    bound = profiles.bind(fake)
    calls = bound['calls']
    assert len(calls) == len({row['call_id'] for row in calls}) == 24
    assert set(Counter((row['model'], row['replicate']) for row in calls).values()) == {4}
    assert set(Counter(row['tape_file_sha256'] for row in calls).values()) == {4}
    assert sorted({(row['executor'], row['backend_requested']) for row in calls}) == [
        ('quasi_deer', 'eager'), ('quasi_deer', 'inductor'), ('sequential', 'eager'), ('sequential', 'inductor')]
    assert bound['qualification_repetitions_added'] == bound['formal_held_out_calls'] == 0
    with pytest.raises(ValueError, match='All three'):
        profiles.bind({'gaussian3': fake['gaussian3']})


def test_replay_and_profiling_evidence_are_separate():
    receipt = dict(compile_fallback=False, backend_requested='inductor', captured_graph_observed=True,
                   profile_usable=True)
    trace = [{'has_device_events': True}]
    assert profile_state(receipt, trace, {'passed': True}) == 'eligible'
    assert profile_state(receipt, trace, {'passed': False}) == 'path_ineligible'
    assert profile_state(receipt, [], {'passed': True}) == 'profiler_device_evidence_missing'
    assert profile_state(dict(receipt, compile_fallback=True), trace, {'passed': True}) == 'compile_failed_eager_path_available'


def test_unsealed_attempt_never_becomes_profiler_evidence(tmp_path):
    path = tmp_path/'case'
    path.mkdir()
    (path/'work').mkdir()
    profiles.save(path/'work/result.json',dict(profile_usable=True))
    assert inspect_call({'call_id':'case'},tmp_path,{},'hash') == {'status':'unsealed_attempt'}
