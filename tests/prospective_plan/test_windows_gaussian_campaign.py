from datetime import datetime, timezone
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/prospective_plan'))
from windows_gaussian_campaign import ALL_BATCHES, Campaign, block_plan, wait_for_controller


def test_prespecified_gaussian_order_and_shared_calibration():
    blocks = block_plan()
    assert tuple(block['batch'] for block in blocks) == ALL_BATCHES
    assert [block['task_count'] for block in blocks] == [64] * 4 + [24] * 6
    assert blocks[0]['new_calibration'] == [('gaussian_d128_m65536', 1024)]
    assert blocks[1]['new_calibration'] == blocks[2]['new_calibration'] == blocks[3]['new_calibration'] == []
    assert [len(block['new_calibration']) for block in blocks[4:]] == [2, 0, 0, 2, 0, 0]
    assert not blocks[6]['requires_short_forecasts'] and blocks[7]['requires_short_forecasts']
    assert all(not block['requires_short_forecasts'] for block in blocks[:7])
    assert sum(block['task_count'] for block in blocks) == 400


def test_wait_uses_exact_recorded_script_and_creation_time(monkeypatch):
    import psutil

    waited = []

    class Process:
        def __init__(self, pid):
            assert pid == 100

        def create_time(self):
            return 1795363200.0

        def cmdline(self):
            return ['pwsh', '-NoProfile', '-File', 'D:/a/controller.ps1']

        def wait(self):
            waited.append(True)

    monkeypatch.setattr(psutil, 'Process', Process)
    record = {'pid': 100, 'creation_time': datetime.fromtimestamp(1795363200., timezone.utc).isoformat(),
              'args': ['-NoProfile', '-File', 'D:/a/controller.ps1']}
    assert wait_for_controller(record)['state'] == 'exited_after_wait'
    assert waited == [True]
    with pytest.raises(ValueError, match='identity'):
        wait_for_controller(dict(record, args=['-File', 'D:/elsewhere/controller.ps1', 'unused']))
    wrong_time = datetime.fromtimestamp(1, timezone.utc).isoformat()
    with pytest.raises(ValueError, match='identity'):
        wait_for_controller(dict(record, creation_time=wrong_time))
    assert waited == [True]


def test_closed_stage_is_verified_without_launch(tmp_path, monkeypatch):
    import windows_gaussian_campaign as controller

    owner = tmp_path / 'qualification'
    owner.mkdir()
    args = SimpleNamespace(output=tmp_path, host_lock=tmp_path / 'shared.lock')
    campaign = Campaign(args, 'source-id')
    child = ['native-worker.py', '--example']
    command = [sys.executable, '-B', str(controller.WINDOWS_SCRIPTS / 'run_owned_command.py'), '--cwd',
               str(controller.ROOT), '--host-lock', str(args.host_lock), '--output', str(owner), '--',
               sys.executable, '-B', *child]
    native = dict(name='local-job', finished_sha256='terminal-checksum', activity='present')
    receipt = dict(command=command, source_commit='source-id', exit_code=0, native=native)
    controller.save(owner.with_suffix('.json'), receipt)
    monkeypatch.setattr(controller, 'job_closed', lambda folder: dict(native, activity='absent'))
    monkeypatch.setattr(controller.subprocess, 'run', lambda *_a, **_k: pytest.fail('reran a closed stage'))
    campaign.stage(owner, child)
    with pytest.raises(ValueError, match='new attempt'):
        campaign.stage(owner, ['another-worker.py'])
