from pathlib import Path
import sys

import pytest
import torch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/prospective_torch'))
from profile_qualification_worker import GaussianRegions, Regions, json_read, sha


def test_profile_records_one_actual_invocation_without_changing_path(tmp_path):
    device = torch.device('cpu')
    profiles = Regions(tmp_path, device)
    operator = profiles.wrap('region', lambda q: q.square() + 1)
    for n in range(5):
        q = torch.tensor([n, -n], dtype=torch.float64)
        torch.testing.assert_close(operator(q), q.square() + 1)
    receipt = json_read(tmp_path / 'region.profile.json')
    assert receipt['invocation'] == 2 and receipt['has_device_events'] is False
    assert receipt['trace_sha256'] == sha(tmp_path / 'region.trace.json')
    assert any(row['operator'] == 'region' and row['calls'] == 1 for row in receipt['events'])


def test_eager_profile_does_not_call_compiler(tmp_path, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail('Eager call attempted to invoke compiler')

    monkeypatch.setattr(torch, 'compile', unexpected)
    adapter = GaussianRegions(Regions(tmp_path, torch.device('cpu')), compiled=False)
    call = adapter('region', lambda x: x)
    assert call(2) == 2
    assert adapter.requested == ['region']
