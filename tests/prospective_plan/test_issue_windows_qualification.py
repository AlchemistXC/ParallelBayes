import json
from pathlib import Path
import sys

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/prospective_plan'))
import issue_windows_qualification as qualification


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding='utf-8')


@pytest.mark.parametrize('counts, owner', [
    ({'completed': 576, 'not_started': 304}, None),
    ({'completed': 880}, {'state': 'present', 'active': 1}),
    ({'completed': 880}, {'state': 'unknown', 'active': None}),
])
def test_incomplete_or_unsettled_native_evidence_cannot_issue(tmp_path, monkeypatch, counts, owner):
    monkeypatch.setattr(qualification, 'snapshot', lambda *a, **kw: {
        'counts': counts, 'batches': [{'native_job': owner}],
    })
    output = tmp_path / 'windows_qualification.json'
    with pytest.raises(ValueError, match='incomplete or native activity remains'):
        qualification.issue(tmp_path, output)
    assert not output.exists()


def test_rehearsal_receipt_checks_task_identity_and_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(qualification, 'verify_rehearsal', lambda directory: None)
    early = tmp_path / 'step4-moved-replay-01/output/step4-early-batches-01'
    ledger = early / 'rehearsal/qualification_ledger.jsonl'
    ledger.parent.mkdir(parents=True)
    rows = [dict(task_id=f'fixture-{index}', passed=True, acceptance_mismatches=0,
                 rejection_self_transition_mismatches=0, checked_warmup_and_retained=1536) for index in range(24)]
    ledger.write_text(''.join(json.dumps({'task_id': row['task_id']}) + '\n' for row in rows), encoding='utf-8')
    replay = early / 'rehearsal-replay.json'
    summary = dict(scope='rehearsal', passed=True, new_sampling_calls=0, paths=rows)
    write(replay, summary)
    assert qualification.rehearsal_receipt(tmp_path)['count'] == 24
    rows[0]['task_id'] = rows[1]['task_id']
    write(replay, summary)
    with pytest.raises(ValueError, match='independently verified paths'):
        qualification.rehearsal_receipt(tmp_path)


def test_diagnostic_receipt_binds_original_attempt_and_rebuilt_file(tmp_path, monkeypatch):
    monkeypatch.setattr(qualification, 'COUNT', 1)
    monkeypatch.setattr(qualification, 'native_status', lambda owner: {
        'job_created': True, 'child_exit_code': 0, 'error': None,
    })
    output = tmp_path / 'qualification-r-readback-01'
    batch = output / 'batch-01'
    rebuilt = batch / 'row-001/posterior.json'
    write(rebuilt, {'fixture': True})
    state = dict(batches=[dict(ledger_sha256='local-ledger')], tasks={'case': dict(attempts=1)})
    plan = {1: dict(count=1, task_ids=['case'])}
    closed = dict(ledger_sha256='global-ledger')
    report = batch / 'report.json'
    write(report, dict(scope='read-only R diagnostic replay', batch=1, planned=1, ledger_sha256='local-ledger',
                       new_sampling_calls=0, formal_held_out_calls=0, counts={'reproduced': 1},
                       outcomes=[dict(task_id='case', status='reproduced', exit_code=0, differences=[],
                                      ledger_attempt=1, rebuilt_diagnostics_sha256=qualification.file_hash(rebuilt))]))
    summary = output / 'readback.json'
    write(summary, dict(source_ledger_sha256='global-ledger', planned=1, new_sampling_calls=0,
                        formal_held_out_calls=0, batches=[dict(batch=1, status='reproduced',
                            counts={'reproduced': 1}, sha256=qualification.file_hash(report))]))
    assert qualification.verify_diagnostics(tmp_path, closed, state, plan) == qualification.file_hash(summary)
    state['tasks']['case']['attempts'] = 2
    with pytest.raises(ValueError, match='R replay task differs'):
        qualification.verify_diagnostics(tmp_path, closed, state, plan)
    state['tasks']['case']['attempts'] = 1
    write(rebuilt, {'fixture': 'changed'})
    with pytest.raises(ValueError, match='R replay task differs'):
        qualification.verify_diagnostics(tmp_path, closed, state, plan)


def test_profile_allows_recorded_compile_failure_with_verified_eager_path(tmp_path, monkeypatch):
    campaign = tmp_path / 'profiler-qualification-results-01'
    plan_path = tmp_path / 'profiler-qualification-plan-01/plan.json'
    calls = [dict(call_id='a', backend_requested='eager'), dict(call_id='b', backend_requested='inductor')]
    plan = dict(calls=calls)
    write(plan_path, plan)
    monkeypatch.setattr(qualification, 'bind_profiler_plan', lambda roots: plan)
    rows = []
    owners = {}
    for call, status in zip(calls, ('eligible', 'compile_failed_eager_path_available'), strict=True):
        fallback = status != 'eligible'
        directory = campaign / call['call_id']
        owner = dict(job_created=True, child_exit_code=int(fallback), error=None)
        owners[directory / 'owned'] = owner
        terminal = directory / 'terminal.json'
        write(terminal, dict(native=owner))
        result = directory / 'work/result.json'
        write(result, dict(compile_fallback=fallback, backend_used='eager',
                           compile_error='CUDA compilation unavailable' if fallback else None))
        rows.append(dict(call, status=status, compile_fallback=fallback,
                         path=dict(passed=True, checked_warmup_and_retained=1536,
                                   acceptance_mismatches=0, rejection_self_transition_mismatches=0),
                         receipt_sha256=qualification.file_hash(result), terminal_sha256=qualification.file_hash(terminal)))
    monkeypatch.setattr(qualification, 'native_status', lambda owner: owners[owner])
    summary = campaign / 'independent-replay.json'
    report = dict(calls=rows, input_plan_sha256=qualification.file_hash(plan_path), ordinary_timing_eligible=False,
                  new_sampler_calls=0, formal_held_out_calls=0)
    write(summary, report)
    supplements = {'profiler': {'sha256': qualification.file_hash(summary)}}
    assert qualification.verify_profiler(tmp_path, supplements) == supplements['profiler']
    rows[-1]['path']['acceptance_mismatches'] = 1
    write(summary, report)
    with pytest.raises(ValueError, match='Missing eligible profiler evidence'):
        qualification.verify_profiler(tmp_path, supplements)
