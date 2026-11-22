from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/prospective_plan'))
import windows_logistic_campaign as logistic


@pytest.mark.parametrize('tampered', [False, True])
def test_logistic_batch_checks_preceding_path_and_seal_before_dispatch(tmp_path, monkeypatch, tampered):
    calls = []
    source = tmp_path / 'input'
    result, replay = tmp_path / 'result', tmp_path / 'replay.json'
    args = SimpleNamespace(inputs=source, calibration=tmp_path / 'cal', rscript=tmp_path / 'Rscript.exe')
    monkeypatch.setattr(logistic, 'previous_binding', lambda _, __, block: calls.append(block['batch']))

    def stage(owner, child):
        calls.append(owner.name)
        if owner.name == 'contract':
            assert '--check' in child
            owner.mkdir()
            logistic.save(owner / 'stdout.log', dict(passed=True, new_sampling_calls=0,
                          intent=dict(formal_held_out=False, input_seal_sha256='bad' if tampered else 'ok',
                                      prespecified_batch=logistic.batches()[13])))

    fake = SimpleNamespace(args=args, paths=lambda n: (result, replay), stage=stage)
    if tampered:
        with pytest.raises(ValueError, match='Read-only logistic release'):
            logistic.run_block(fake, 14, (tmp_path / 'old-result', tmp_path / 'old-replay'), {'frozen_sha256': 'ok'})
        assert calls == [13, 'contract']
    else:
        assert logistic.run_block(fake, 14, (tmp_path / 'old-result', tmp_path / 'old-replay'),
                                  {'frozen_sha256': 'ok'}) == (result, replay)
        assert calls == [13, 'contract', 'qualification', 'independent-replay', 14]
