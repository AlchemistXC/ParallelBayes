"""Verify the closed native qualification evidence and issue its study receipt."""

import argparse
import json
from pathlib import Path
import sys

from audit_qualification import audit, file_hash
from gaussian_batches import verify_rehearsal
from gaussian_evidence import json_read
from nuts_long import save
from prepare_profiler_qualification import bind as bind_profiler_plan
from qualification_batches import batches
from qualification_budget_forecast import evaluate as evaluate_forecasts
from qualification_closeout import auxiliary, batch_receipts
from qualification_inventory import tasks
from qualification_progress import snapshot
from windows_profile_campaign import native_status


ROOT = Path(__file__).resolve().parents[2]
IDENTITY = 'prospective-first-use-v1'
COUNT = 880


def rehearsal_receipt(root):
    early = root / 'step4-moved-replay-01/output/step4-early-batches-01'
    directory = early / 'rehearsal'
    verify_rehearsal(directory)
    ledger = directory / 'qualification_ledger.jsonl'
    expected = {json.loads(line)['task_id'] for line in ledger.read_bytes().splitlines()}
    path = early / 'rehearsal-replay.json'
    report = json_read(path)
    rows = report['paths']
    if (report['scope'] != 'rehearsal' or report['passed'] is not True or report['new_sampling_calls'] != 0
            or len(rows) != 24 or {row['task_id'] for row in rows} != expected
            or any(row['passed'] is not True or row['acceptance_mismatches'] != 0
                   or row['rejection_self_transition_mismatches'] != 0
                   or row['checked_warmup_and_retained'] != 1536 for row in rows)):
        raise ValueError('Technical rehearsal lacks its 24 independently verified paths')
    return dict(count=24, ledger_sha256=file_hash(ledger), replay_sha256=file_hash(path))


def verify_diagnostics(root, closed, state, plan):
    directory = root / 'qualification-r-readback-01'
    summary_path = directory / 'readback.json'
    summary = json_read(summary_path)
    owner = native_status(root / 'qualification-r-readback-01-owned')
    ids = [row['batch'] for row in summary['batches']]
    if (not owner['job_created'] or owner['child_exit_code'] != 0 or owner['error'] is not None
            or summary['source_ledger_sha256'] != closed['ledger_sha256'] or summary['planned'] != COUNT
            or summary['new_sampling_calls'] != 0 or summary['formal_held_out_calls'] != 0
            or ids != list(plan)):
        raise ValueError('Native R reconstruction did not close for the bound qualification ledger')
    for item in summary['batches']:
        number = item['batch']
        source = state['batches'][number - 1]
        directory_for_batch = directory / f'batch-{number:02d}'
        path = directory_for_batch / 'report.json'
        report = json_read(path)
        expected = plan[number]
        if (item['status'] != 'reproduced' or file_hash(path) != item['sha256']
                or report['scope'] != 'read-only R diagnostic replay' or report['batch'] != number
                or report['planned'] != expected['count'] or report['ledger_sha256'] != source['ledger_sha256']
                or report['new_sampling_calls'] != 0 or report['formal_held_out_calls'] != 0
                or report['counts'] != item['counts'] or report['counts'] != {'reproduced': expected['count']}
                or [row['task_id'] for row in report['outcomes']] != expected['task_ids']):
            raise ValueError(f'R replay evidence differs for batch {number}')
        for index, row in enumerate(report['outcomes'], 1):
            known_attempt = state['tasks'][row['task_id']]['attempts']
            if (row['status'] != 'reproduced' or row['exit_code'] != 0 or row['differences'] != []
                    or row['ledger_attempt'] != known_attempt
                    or file_hash(directory_for_batch / f'row-{index:03d}/posterior.json')
                    != row['rebuilt_diagnostics_sha256']):
                raise ValueError(f'R replay task differs for {row["task_id"]}')
    return file_hash(summary_path)


def verify_profiler(root, supplements):
    profile = root / 'profiler-qualification-results-01'
    summary = json_read(profile / 'independent-replay.json')
    plan_path = root / 'profiler-qualification-plan-01/plan.json'
    plan = json_read(plan_path)
    roots = dict(gaussian3=root / 'gaussian-corner-03-inputs-01',
                 gaussian6=root / 'gaussian-batches-04-13-inputs-01/batch-06',
                 ode=root / 'ode-proxy-inputs-01')
    if (plan != bind_profiler_plan(roots) or summary['input_plan_sha256'] != file_hash(plan_path)
            or summary['ordinary_timing_eligible'] is not False or summary['new_sampler_calls'] != 0
            or summary['formal_held_out_calls'] != 0
            or len(summary['calls']) != len(plan['calls'])):
        raise ValueError('Profiler input bindings or timing scope differ')
    for call, row in zip(plan['calls'], summary['calls'], strict=True):
        directory = profile / call['call_id']
        status = row['status']
        valid = {'eligible'} if call['backend_requested'] == 'eager' else {
            'eligible', 'compile_failed_eager_path_available',
        }
        if (any(row[key] != value for key, value in call.items()) or status not in valid
                or row['path']['passed'] is not True or row['path']['checked_warmup_and_retained'] != 1536
                or row['path']['acceptance_mismatches'] != 0 or row['path']['rejection_self_transition_mismatches'] != 0
                or file_hash(directory / 'terminal.json') != row['terminal_sha256']
                or file_hash(directory / 'work/result.json') != row['receipt_sha256']):
            raise ValueError(f'Missing eligible profiler evidence for {call["call_id"]}')
        owner = native_status(directory / 'owned')
        terminal = json_read(directory / 'terminal.json')
        result = json_read(directory / 'work/result.json')
        if (not owner['job_created'] or owner['error'] is not None or terminal['native'] != owner
                or owner['child_exit_code'] != (0 if status == 'eligible' else 1)
                or row['compile_fallback'] != result['compile_fallback']
                or (status == 'compile_failed_eager_path_available'
                    and (result['backend_used'] != 'eager' or not result['compile_error']))):
            raise ValueError(f'Profiler fallback evidence differs for {call["call_id"]}')
    if supplements['profiler']['sha256'] != file_hash(profile / 'independent-replay.json'):
        raise ValueError('Profiler receipt changed during review')
    return supplements['profiler']


def verify_forecasts(root, supplements):
    forecasts = root / 'longest-qualification-campaign-01/forecasts'
    low_model = 'gaussian_d8_m256'
    for model in (low_model, 'gaussian_d128_m65536', 'ode_fast'):
        model_dir = forecasts / model
        path = model_dir / 'measured-comparison.json'
        comparison = json_read(path)
        if model == low_model:
            original = root / 'qualification-budget-1024-anchor-01/gaussian-d8-m256-to-16384.json'
            updated = root / 'qualification-auxiliary-4096-execution-01/gaussian-d8-m256-to-16384-updated.json'
        else:
            original = model_dir / 'original.json'
            updated = model_dir / 'updated.json'
        expected = {task['task_id'] for task in tasks() if task['stage'] == 'longest' and task['model'] == model}
        observed = comparison['observed']
        if (file_hash(path) != supplements['longest_forecasts'][model]
                or comparison['identity'] != IDENTITY or comparison['new_sampling_calls'] != 0
                or comparison['original_forecast_sha256'] != file_hash(original)
                or comparison['updated_forecast_sha256'] != file_hash(updated)
                or len(observed) != len(expected) or {row['task_id'] for row in observed} != expected
                or comparison['comparisons'] != evaluate_forecasts(observed, json_read(original), json_read(updated))):
            raise ValueError(f'Longest-chain measured forecast differs for {model}')
    return supplements['longest_forecasts']


def issue(root, output):
    root = root.resolve(strict=True)
    output = output.resolve()
    if output.is_relative_to(root) and output.parent != root:
        raise ValueError('Write the receipt outside original evidence subdirectories')
    state = snapshot(root, observe_jobs=True)
    if state['counts'] != {'completed': COUNT} or any(
            batch['native_job'] and batch['native_job']['state'] != 'absent' and batch['native_job']['active'] != 0
            for batch in state['batches']):
        raise ValueError(f'Qualification is incomplete or native activity remains: {state["counts"]}')
    directory = root / 'qualification-closeout-01'
    closeout_path = directory / 'closeout.json'
    closed = json_read(closeout_path)
    ledger = directory / 'global/qualification_ledger.jsonl'
    accounted_path = directory / 'global/accounting.json'
    accounted = json_read(accounted_path)
    plan = {batch['batch']: batch for batch in batches()}
    if (closed['identity'] != IDENTITY or closed['counts'] != state['counts']
            or closed['planned'] != COUNT or closed['accounted'] != COUNT
            or closed['plan_sha256'] != state['plan_sha256'] or closed['formal_held_out_calls'] != 0
            or closed['new_sampling_calls'] != 0 or closed['verified_replay_batches'] != len(plan)
            or json_read(root / 'qualification-closeout-exit-01.json')['exit_code'] != 0
            or file_hash(ledger) != closed['ledger_sha256']):
        raise ValueError('Stored original closeout differs from the native task frame')
    observed = audit(ledger, root)
    if (any(accounted[key] != value for key, value in observed.items())
            or observed['attempted'] != COUNT or observed['ledger_sha256'] != closed['ledger_sha256']
            or observed['plan_sha256'] != closed['plan_sha256']
            or observed['first_failures'] != closed['first_attempt_failures']):
        raise ValueError('The consolidated ledger or raw artifact hashes differ from closed accounting')
    ledger_rows = [json.loads(line) for line in ledger.read_bytes().splitlines()]
    latest = {row['task_id']: row for row in ledger_rows}
    if any(row['status'] != 'completed' or row['attempt'] != state['tasks'][key]['attempts']
           for key, row in latest.items()):
        raise ValueError('The last consolidated attempt differs from the qualified native attempt')
    _, replay = batch_receipts(root, state)
    proof_fields = ('batch', 'planned', 'counts', 'numerical_replay', 'native_terminal')
    def proof(rows):
        return [{key: row.get(key) for key in proof_fields} for row in rows]
    if (proof(replay) != proof(closed['batches'])
            or [row['batch'] for row in replay if row['numerical_replay']] != list(plan)):
        raise ValueError('The original independent path evidence changed or is incomplete')
    supplements = auxiliary(root)
    if supplements != closed['auxiliary'] or not supplements['step4']:
        raise ValueError('Step 4, profiler or forecast evidence changed since the actual closeout')
    rehearsal = rehearsal_receipt(root)
    diagnostics = verify_diagnostics(root, closed, state, plan)
    profiler = verify_profiler(root, supplements)
    forecasts = verify_forecasts(root, supplements)
    receipt = dict(identity=IDENTITY, scope='prospective_windows_qualification', evidence_kind='actual',
                   status='passed', planned=COUNT, accounted=COUNT, ledger_sha256=observed['ledger_sha256'],
                   plan_sha256=observed['plan_sha256'], actual_attempts=observed['total_attempts'],
                   first_attempt_failures=observed['first_failures'], windows_closeout_sha256=file_hash(closeout_path),
                   accounting_sha256=file_hash(accounted_path), diagnostics_sha256=diagnostics,
                   examined_batches=len(replay), step4_sha256=supplements['step4']['sha256'], profiler=profiler,
                   rehearsal=rehearsal, forecast_comparisons=forecasts, issuer_source_sha256=file_hash(Path(__file__)),
                   new_sampling_calls=0, formal_held_out_calls=0)
    save(output, receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-output', type=Path, required=True)
    parser.add_argument('--host-lock', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if sys.platform != 'win32':
        parser.error('Issuing a new receipt requires live native Windows evidence')
    sys.path.insert(0, str(ROOT / 'scripts/completion'))
    from formal_runtime import host_lease

    with host_lease(args.host_lock, 'prospective Windows qualification receipt'):
        receipt = issue(args.evidence_output, args.output)
    print(json.dumps(dict(planned=receipt['planned'], accounted=receipt['accounted'],
                          ledger_sha256=receipt['ledger_sha256'], receipt_sha256=file_hash(args.output))))


if __name__ == '__main__':
    main()
