from hashlib import sha256
import json
from pathlib import Path
import sys

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/prospective_plan'))
import ode_calibration_progress as progress


@pytest.fixture
def campaign(tmp_path):
    root = tmp_path / 'campaign'
    root.mkdir()
    intent = dict(planned_tasks=232, batches=list(range(17, 26)), formal_held_out_calls=0,
                  source_commit='a' * 40)
    (root / 'intent.json').write_text(json.dumps(intent), encoding='utf-8')
    return root


def terminal(parent, input_name, arm, status, seconds):
    manifest = parent / 'inputs' / input_name / 'manifest.json'
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_bytes(b'{}')
    destination = parent / 'cpu-rwm' / f'{input_name}-{arm}'
    destination.mkdir(parents=True)
    receipt = dict(binding=dict(input_manifest=sha256(manifest.read_bytes()).hexdigest()),
                   device='cpu', kernel='rwm', arm='probe_only' if arm == '00-prediction' else arm,
                   status=status, reason='independent replay failed' if status == 'failed' else '',
                   exit_code=0, elapsed_seconds=seconds)
    (destination / 'terminal.json').write_text(json.dumps(receipt), encoding='utf-8')
    return manifest


def test_keeps_closed_failure_costs_and_distinguishes_unknown_states(campaign, monkeypatch):
    group = campaign / 'calibrations' / 'ode_normal-n1024'
    root = group / 'campaign'
    terminal(root, 'fit-1', 'sequential', 'completed', 2.0)
    terminal(root, 'fit-1', 'w32', 'failed', 3.0)
    terminal(root, 'calibration-1', '00-prediction', 'completed', 0.25)
    cell = root / 'cpu-rwm'
    partial = cell / 'calibration-1-sequential'
    partial.mkdir()
    (partial / 'terminal.json').write_bytes(b'{')
    (cell / 'calibration-1-w4').mkdir()
    worker = cell / 'calibration-1-w8' / 'work'
    worker.mkdir(parents=True)

    def observe(owner, observe_jobs):
        assert observe_jobs
        if owner != group / 'owned' / 'development-calibration':
            return None
        member = dict(member_of_owned_job=True, pid=41, command=[
            'python', '-B', 'ode_proxy_first_use.py', str(root / 'inputs' / 'calibration-1'), str(worker),
            '--device', 'cpu', '--kernel', 'rwm', '--arm', 'w8'])
        return dict(name='job', state='present', active=1, members=[member], live_tasks={})

    monkeypatch.setattr(progress, 'native_observation', observe)
    result = progress.snapshot(campaign, observe_jobs=True)
    assert len(result['cells']) == 16
    assert result['full'] == dict(planned=960, known_closed_worker_seconds=5.0,
                                  counts=dict(completed=1, failed=1, terminal_unreadable=1,
                                              attempt_without_terminal=1, native_active=1, not_started=955))
    assert result['probe_only'] == dict(planned=144, known_closed_worker_seconds=0.25,
                                        counts=dict(completed=1, not_started=143))
    rows = [r for c in result['cells'] for r in c['attempts']]
    failed = next(r for r in rows if r['status'] == 'failed')
    active = next(r for r in rows if r['status'] == 'native_active')
    assert failed['reason'] == 'independent replay failed' and failed['worker_seconds'] == 3.0
    assert active['native_worker_pids'] == [41] and active['worker_seconds'] is None
    assert result['formal_held_out_calls'] == result['new_sampler_calls'] == 0


def test_rejects_a_terminal_with_changed_input(campaign):
    root = campaign / 'calibrations' / 'ode_normal-n1024' / 'campaign'
    manifest = terminal(root, 'fit-1', 'sequential', 'completed', 1.0)
    manifest.write_bytes(b'{"modified":true}')
    with pytest.raises(ValueError, match='Terminal input manifest differs'):
        progress.snapshot(campaign)


def test_rejects_native_worker_using_a_different_arm(campaign, monkeypatch):
    group = campaign / 'calibrations' / 'ode_normal-n1024'
    root = group / 'campaign'
    worker = root / 'cpu-rwm' / 'calibration-9-w64' / 'work'

    def observe(owner, observe_jobs):
        if owner != group / 'owned' / 'development-calibration':
            return None
        member = dict(member_of_owned_job=True, pid=41, command=[
            'python', 'ode_proxy_first_use.py', str(root / 'inputs' / 'calibration-9'), str(worker),
            '--device', 'cpu', '--kernel', 'rwm', '--arm', 'w32'])
        return dict(name='job', state='present', active=1, members=[member], live_tasks={})

    monkeypatch.setattr(progress, 'native_observation', observe)
    with pytest.raises(ValueError, match='Native ODE worker binding differs'):
        progress.snapshot(campaign, observe_jobs=True)


def test_keeps_cost_and_native_observation_unknown(campaign, monkeypatch):
    def unavailable(owner, observe_jobs):
        raise PermissionError('observer unavailable')

    monkeypatch.setattr(progress, 'native_observation', unavailable)
    result = progress.snapshot(campaign, observe_jobs=True)
    assert result['full']['counts'] == {'not_started': 960}
    assert result['full']['known_closed_worker_seconds'] is None
    assert result['probe_only']['known_closed_worker_seconds'] is None
    assert {row['state'] for row in result['native_owner_observations'].values()} == {'observation_unavailable'}
