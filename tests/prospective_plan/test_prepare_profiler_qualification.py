from collections import Counter
from pathlib import Path
import sys

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/prospective_plan'))
import prepare_profiler_qualification as profiles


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
