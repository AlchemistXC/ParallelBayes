from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/prospective_plan'))
import resume_windows_qualification_closeout as recovery


def test_closeout_waits_on_exact_scientific_controller_and_refuses_failure(tmp_path, monkeypatch):
    base = tmp_path / 'output'
    queue = base / 'qualification-successors-recovery-01'
    queue.mkdir(parents=True)
    registration = base / 'qualification-successors-launch-evidence-01'
    registration.mkdir()
    source = tmp_path / 'scripts/prospective_plan/resume_windows_qualification_successors.py'
    source.parent.mkdir(parents=True)
    source.write_bytes(b'successor source')
    command = ['python', '-B', str(source), '--evidence-output', str(base), '--record', str(queue)]
    digest = recovery.sha(source)
    recovery.save(registration / 'launch.json', dict(command=command, script_sha256=digest, pid=12))
    recovery.save(queue/'started.json', dict(pid=13, coordinator_sha256=digest, stages=list(recovery.PHASES),
                                             formal_held_out_calls=0))
    record = tmp_path / 'record'
    record.mkdir()
    waits = []

    def wait():
        waits.append(13)
        for phase, spec in recovery.PHASES.items():
            recovery.save(queue / f'{phase}-finished.json', dict(exit_code=(1 if phase == 'profiler' else 0),
                                                                 source_commit=spec[1]))

    process = SimpleNamespace(pid=13, create_time=lambda: 100., cmdline=lambda: command, ppid=lambda: 12, wait=wait)
    monkeypatch.setattr(recovery.psutil, 'Process', lambda pid: process)
    with pytest.raises(ValueError, match='no longer matches'):
        recovery.wait_for_science(tmp_path, 99., record)
    assert not waits
    with pytest.raises(ValueError, match='did not finish successfully: profiler'):
        recovery.wait_for_science(tmp_path, 100., record)
    assert waits == [13]
    assert recovery.read(record / 'science-wait.json')['waiting_on_native_process']


def test_closeout_stage_keeps_real_failure_and_separate_logs(tmp_path):
    code = 'import sys; print("output"); print("failure", file=sys.stderr); sys.exit(9)'
    result = recovery.run_stage('fixture', [sys.executable, '-B', '-c', code], tmp_path, tmp_path, 'fixture-source')
    assert result['exit_code'] == 9 and result['formal_held_out_calls'] == 0
    assert recovery.read(tmp_path / 'fixture-finished.json') == result
    assert (tmp_path / 'fixture.stdout').read_text().strip() == 'output'
    assert (tmp_path / 'fixture.stderr').read_text().strip() == 'failure'
