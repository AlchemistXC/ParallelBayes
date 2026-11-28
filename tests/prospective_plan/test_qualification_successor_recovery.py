from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/prospective_plan'))
import resume_windows_qualification_successors as resume


def test_replacement_driver_requires_matching_live_identity(tmp_path, monkeypatch):
    root = tmp_path / 'ode-proxy-w32-recovery-01'
    root.mkdir()
    launcher = root / 'launch.ps1'
    launcher.write_bytes(b'original PowerShell launcher')
    resume.save(root / 'process.json', dict(pid=7, runner=str(launcher), runner_sha256=resume.sha(launcher),
                                           creation_time='2026-11-28T05:00:00+00:00'))
    resume.save(root / 'started.json', dict(pid=7, source_commit=resume.ODE_COMMIT, formal_held_out_calls=0))
    record = tmp_path / 'record'
    record.mkdir()
    identity = SimpleNamespace(pid=7, create_time=lambda: 0, cmdline=lambda: [str(launcher)],
                               wait=lambda: pytest.fail('waited on an unrelated PID'))
    monkeypatch.setattr(resume.psutil, 'Process', lambda pid: identity)
    with pytest.raises(ValueError, match='PID was reused'):
        resume.wait_for_recovered_ode(tmp_path, record)
    assert not (record / 'ode-wait.json').exists()


def test_saved_waits_require_real_replacement_and_exact_original_receipt(tmp_path, monkeypatch):
    root = tmp_path / 'ode-proxy-w32-recovery-01'
    root.mkdir()
    finish = root / 'finished.json'
    resume.save(finish, {'exit_code': 0})
    record = tmp_path / 'record'
    record.mkdir()
    resume.save(record / 'ode-closed.json', dict(source_commit=resume.ODE_COMMIT, finished_sha256=resume.sha(finish)))
    paths = {}
    for alias in ('ode-proxy-qualification', 'qualification-auxiliary-4096'):
        paths[alias] = tmp_path / alias
        resume.save(paths[alias], {'historical': alias})
    observed = []

    def job_closed(path):
        observed.append(path.name)
        return {'activity': 'absent'}

    monkeypatch.setitem(sys.modules, 'windows_gaussian_campaign', SimpleNamespace(job_closed=job_closed))
    wait = resume.saved_waits(tmp_path, record, 'longest', paths)
    assert observed == ['qualification', 'independent-replay', 'auxiliary-owned',
                        'independent-replay-owned', 'updated-forecast-owned']
    assert wait(resume.read(paths['ode-proxy-qualification']))['final_batch'] == 25
    with pytest.raises(ValueError, match='unbound predecessor'):
        wait({'historical': 'different'})
    finish.write_text('{"exit_code":1}', encoding='utf-8')
    with pytest.raises(ValueError, match='exit proof changed'):
        resume.saved_waits(tmp_path, record, 'longest', paths)
