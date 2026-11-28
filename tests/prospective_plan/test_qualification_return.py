import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / name) for name in ('scripts/prospective_plan', 'scripts/windows')]
import plan_qualification_return as transfer
from plan_qualification_return import closed_artifacts, inventory
from qualification_progress import snapshot


def test_return_inventory_preserves_output_and_excludes_scratch_and_private_files(tmp_path):
    samples = (
        'gaussian-corner-03-execution-01/tests.xml',
        'gaussian-corner-03-execution-01/pytest-temp/tampered.npz',
        'gaussian-corner-03-results-01/attempt-example/retained.partial',
        'ode-proxy-worker-native-launch-01.json.stderr',
        'ode-proxy-worker-tests-01/tests.xml',
        'ode-proxy-worker-tests-01/pytest-temp/tampered.json',
        'downloads/prospective-reference-input-candidate-v2.zip',
        'qualification-r-readback-source/.git',
    )
    for name in samples:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding='utf-8')
    planned = inventory(tmp_path)
    paths = {name for group in planned.values() for name in group['members']}
    assert paths == {samples[0], 'gaussian-corner-03-results-01', samples[3], samples[4]}
    assert 'profiler-qualification-results-01' in planned['profiler']['missing']


def test_transfer_refuses_ledger_changed_since_original_closeout(tmp_path):
    folder = tmp_path / 'qualification-closeout-01/global'
    folder.mkdir(parents=True)
    previous = dict(path='step4-moved-replay-01/results/ledger.jsonl', sha256='early')
    current = dict(path='gaussian-corner-03-results-01/result.npz', sha256='late')
    ledger = folder / 'qualification_ledger.jsonl'
    ledger.write_text(json.dumps(dict(artifacts=[previous, current])) + '\n', encoding='utf-8')
    close = dict(ledger_sha256=hashlib.sha256(ledger.read_bytes()).hexdigest())
    (folder / 'accounting.json').write_text(json.dumps(dict(batch_ledger_bindings=[dict(batch=3, ledger_sha256='ok')])),
                                           encoding='utf-8')
    status = dict(batches=[dict(batch=3, ledger_sha256='ok')])
    assert closed_artifacts(tmp_path, close, status) == {current['path']: current['sha256']}
    status['batches'][0]['ledger_sha256'] = 'changed'
    with pytest.raises(ValueError, match='original batch ledger changed'):
        closed_artifacts(tmp_path, close, status)
    ledger.write_bytes(b'new bytes')
    with pytest.raises(ValueError, match='consolidated ledger changed'):
        closed_artifacts(tmp_path, close, status)


def test_ode_interruption_keeps_original_job_log_in_separate_increment(tmp_path):
    assert 'ode-recovery' not in inventory(tmp_path)
    original = tmp_path / 'ode-proxy-w32-interrupted-originals-01'
    log = original / 'development-calibration/ownership.ndjson'
    log.parent.mkdir(parents=True)
    log.write_bytes(b'original native observations')
    resumed = tmp_path / 'ode-proxy-w32-recovery-01'
    resumed.mkdir()
    plan = inventory(tmp_path)
    assert plan['ode-recovery']['members'] == [original.name, resumed.name]
    assert 'qualification-successors-recovery-01' in plan['ode-recovery']['missing']
    assert all(original.name not in group['members'] for key, group in plan.items() if key != 'ode-recovery')


def test_incomplete_quiescent_pack_keeps_missing_evidence_and_detached_source(tmp_path, monkeypatch):
    repository = tmp_path / 'repository'
    repository.mkdir()

    def git(*args):
        return subprocess.check_output(['git', *args], cwd=repository, text=True, stderr=subprocess.STDOUT).strip()

    git('init')
    (repository / 'readme').write_text('small transfer fixture\n', encoding='utf-8')
    git('add', 'readme')
    git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'fixture')
    commit = git('rev-parse', 'HEAD')
    git('checkout', '--detach', commit)
    monkeypatch.setattr(transfer, 'ROOT', repository)
    source = tmp_path / 'evidence'
    accounting = source / 'qualification-closeout-01/global'
    accounting.mkdir(parents=True)
    active = snapshot(source)
    ledger = accounting / 'qualification_ledger.jsonl'
    ledger.touch()
    (accounting / 'accounting.json').write_text('{"batch_ledger_bindings": []}', encoding='utf-8')
    final = accounting.parent / 'closeout.json'
    final.write_text(json.dumps(dict(planned=880, identity='prospective-first-use-v1', formal_held_out_calls=0,
                                    counts=active['counts'], plan_sha256=active['plan_sha256'],
                                    ledger_sha256=hashlib.sha256(ledger.read_bytes()).hexdigest())), encoding='utf-8')
    (source / 'qualification-closeout-exit-01.json').write_text('{"exit_code": 0}', encoding='utf-8')
    output = tmp_path / 'planned'
    packed = transfer.seal(source, output, commit)
    index = json.loads((output / 'RETURN-INDEX.json').read_bytes())
    assert packed['files'] == index['file_count'] == 4
    assert index['counts'] == {'not_started': 880}
    assert index['source_commit'] == commit
    assert not index['all_declared_evidence_present'] and not index['mac_reception_verified']
    assert index['new_sampling_calls'] == 0
