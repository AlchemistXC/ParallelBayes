"""Reject an empty or tampered release and mismatched Gaussian input resume."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts/prospective_plan'))
from gaussian_batches import prepare,verify_rehearsal
from gaussian_evidence import json_read,source_array
from step4_gate import verify_payload


def test_unsigned_boolean_does_not_release(tmp_path):
    with pytest.raises(ValueError,match='missing|Missing'):
        verify_payload(dict(scope='prospective_step4_actual',passed=True,artifacts=[]),tmp_path)
    with pytest.raises(ValueError,match='has not been released'):
        verify_payload(dict(scope='synthetic_test',passed=True,artifacts=[]),tmp_path)


def test_existing_input_is_not_regenerated(tmp_path):
    path = tmp_path/'sealed'
    prepare(path,'rehearsal',1)
    manifest = json_read(path/'manifest.json')
    assert source_array(path,manifest,'tape.npz')['noise'].shape == (4,1536,8)
    prepare(path,'rehearsal',1)
    original = (path/'tape.npz').read_bytes()
    with pytest.raises(ValueError,match='Different input identity'):
        prepare(path,'first_block',1)
    assert (path/'tape.npz').read_bytes()==original
    with (path/'tape.npz').open('ab') as stream:
        stream.write(b'corruption fixture')
    with pytest.raises(ValueError,match='checksum differs'):
        prepare(path,'rehearsal',1)
    with pytest.raises(ValueError,match='checksum differs'):
        source_array(path,manifest,'tape.npz')
    assert (path/'tape.npz').read_bytes().endswith(b'corruption fixture')


def test_missing_rehearsal_cannot_open_first_block(tmp_path):
    with pytest.raises(FileNotFoundError):
        verify_rehearsal(tmp_path)
