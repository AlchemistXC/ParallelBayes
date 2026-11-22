from collections import Counter
from pathlib import Path
import sys

import numpy as np
import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/prospective_plan'))
from gaussian_evidence import json_read, source_array
from ode_proxy_inputs import declaration, frame, prepare, verify, write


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
