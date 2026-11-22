from collections import Counter
from pathlib import Path
import sys

import numpy as np
import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/prospective_plan'))
from gaussian_evidence import json_read, source_array
from ode_proxy_inputs import declaration, frame, prepare, verify, write
from ode_proxy_replay import reference, replay
from ode_reference import density_and_gradient
from parallelbayes.reference import numpy_reference


def test_frame_and_independent_addresses():
    grouped = frame()
    assert list(grouped) == [*range(17, 26), 28, 31]
    groups = [group for block in grouped.values() for group in block]
    assert Counter({budget: sum(g['retained'] == budget for g in groups)
                    for budget in (1024, 4096, 16384)}) == {1024: 10, 4096: 6, 16384: 3}
    assert sum(len(group['tasks']) for group in groups) == 256
    assert all(len({(row['device'], row['kernel']) for row in group['tasks']}) == 4 for group in groups)
    addresses = [tuple(declaration('qualification', g['model'], g['retained'], g['replicate'])['seed_address'])
                 for g in groups]
    assert len(set(addresses)) == 19
    for role in ('fit', 'calibration'):
        assert tuple(declaration(role, 'ode_normal', 1024, 1)['seed_address']) not in addresses
    with pytest.raises(ValueError):
        declaration('qualification', 'real_ode', 1024, 1)
    with pytest.raises(ValueError):
        declaration('qualification', 'ode_normal', 16384, 1)


def test_seal_preserves_actual_input_and_rejects_tampering(tmp_path):
    root = tmp_path / 'data'
    prepare(root)
    assert verify(root)['inputs'] == 19
    folder = root / 'ode_normal-1024-r1'
    manifest = json_read(folder / 'manifest.json')
    tape = source_array(folder, manifest, 'tape.npz')
    probe = source_array(folder, manifest, 'probe.npz')
    assert tape['noise'].shape == (4, 1536, 8) and probe['noise'].shape == (4, 64, 8)
    assert not np.array_equal(tape['noise'][:, :64], probe['noise'])
    original = (folder / 'tape.npz').read_bytes()
    write(folder, 'qualification', 'ode_normal', 1024, 1)
    assert (folder / 'tape.npz').read_bytes() == original
    (folder / 'tape.npz').write_bytes(original + b'changed')
    with pytest.raises(ValueError, match='checksum'):
        verify(root)


def test_replay_reference_matches_independent_static_and_short_path(tmp_path):
    folder = tmp_path / 'normal'
    write(folder, 'fit', 'ode_normal', 1024, 1)
    manifest = json_read(folder / 'manifest.json')
    data = source_array(folder, manifest, 'target.npz')
    model = reference(data)
    start = data['initial'][0]
    expected, gradient = density_and_gradient(start, data['observations'], data['center'], .30)
    np.testing.assert_equal(model.reference(start), expected)
    np.testing.assert_array_equal(model.gradient_reference(start), gradient)
    noise = np.stack((np.zeros(8), np.full(8, .15)))
    path, accept = numpy_reference(model, 'rwm', start, noise, np.array([-1., -1000.]), .01)
    assert accept.tolist() == [True, True]
    np.testing.assert_array_equal(path[0], start)
    np.testing.assert_array_equal(path[1], start + .01 * noise[1])
    with pytest.raises(FileNotFoundError):
        replay(folder, tmp_path / 'missing-original-attempt', 'rwm')
