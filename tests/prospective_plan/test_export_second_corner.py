from pathlib import Path
import sys

import pytest


sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/prospective_plan'))
import export_second_corner as handoff


def test_pending_original_creates_no_delivery_or_metadata(tmp_path,monkeypatch):
    meta,destination = tmp_path/'meta',tmp_path/'return'
    monkeypatch.setattr(handoff,'git_identity',lambda: 'revision')
    monkeypatch.setattr(handoff,'members',lambda scope: ['fixed-source'])
    def active(*args):
        raise ValueError('The original Windows Job remains active')
    monkeypatch.setattr(handoff,'receipt',active)
    monkeypatch.setattr(handoff,'call',lambda *a: pytest.fail('started a private archive before closure'))
    with pytest.raises(ValueError,match='remains active'):
        handoff.export(None,destination,meta,'qualification')
    assert not destination.exists() and not meta.exists()


def test_calibration_scope_never_reads_incomplete_qualification(tmp_path,monkeypatch):
    monkeypatch.setattr(handoff,'BASE',tmp_path)
    monkeypatch.setattr(handoff,'calibration_binding',lambda *a: {'real_windows': True})
    monkeypatch.setattr(handoff,'job_closed',lambda path: {'phase': path.name})
    monkeypatch.setattr(handoff,'verify_inputs',lambda *a: {'original_inputs_match': True})
    monkeypatch.setattr(handoff,'previous_binding',lambda *a: pytest.fail('calibration requested qualification'))
    result = handoff.receipt(None,'calibration')
    assert result['examined_qualification_results'] is False
    assert set(result['native_calibration_jobs']) == set(handoff.PHASES)
    assert result['formal_held_out_calls'] == result['new_sampler_calls'] == 0
