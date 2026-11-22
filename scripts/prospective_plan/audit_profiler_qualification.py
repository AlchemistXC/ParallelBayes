"""Replay profiled paths and account for each requested backend without executing torch."""

import argparse
from collections import Counter
from pathlib import Path, PurePosixPath

from audit_qualification import file_hash
from gaussian_evidence import audit, json_read
from ode_proxy_replay import replay as ode_replay
from prepare_profiler_qualification import GAUSSIAN, ROOT_KEYS, bind
from nuts_long import save


def profile_state(record, traces, replay):
    if not replay.get('passed'):
        return 'path_ineligible'
    if record['compile_fallback']:
        return 'compile_failed_eager_path_available'
    if record['backend_requested'] == 'inductor' and not record['captured_graph_observed']:
        return 'compile_unverified'
    if not traces or not all(item['has_device_events'] for item in traces):
        return 'profiler_device_evidence_missing'
    return 'eligible' if record['profile_usable'] else 'profile_ineligible'


def inspect_call(row, root, inputs, plan_hash):
    attempt = root / row['call_id']
    work = attempt / 'work'
    result_file = work / 'result.json'
    if not attempt.exists():
        return dict(status='not_started')
    terminal = attempt / 'terminal.json'
    if not terminal.is_file():
        return dict(status='unsealed_attempt')
    owner = json_read(terminal)
    for member,digest in owner['files'].items():
        relative = PurePosixPath(member)
        asset = (attempt / relative).resolve(strict=True)
        if (relative.is_absolute() or '..' in relative.parts or '\\' in member
                or not asset.is_relative_to(attempt.resolve()) or file_hash(asset)!=digest):
            raise ValueError('The archived native profile member path or checksum differs')
    owner_receipt = attempt/'owned/finished.json'
    if file_hash(owner_receipt)!=owner['native']['owner_receipt_sha256']:
        raise ValueError('The archived profile Job outcome differs')
    final = json_read(owner_receipt)['job_final']
    if not owner['native']['job_created']:
        return dict(status='infrastructure_failure', terminal_sha256=file_hash(terminal))
    if final is None or final['active_processes']!=0:
        raise ValueError('No closed Windows Job proof was retained')
    if owner['native']['error'] is not None:
        return dict(status='native_resource_or_infrastructure_failure', reason=owner['native']['error'],
                    terminal_sha256=file_hash(terminal))
    if not result_file.is_file():
        return dict(status='failed_before_delivery', owner_sha256=file_hash(owner_receipt),
                    terminal_sha256=file_hash(terminal))
    if owner['files'].get('work/result.json') != file_hash(result_file):
        raise ValueError('The native result was not bound at closure')
    receipt = json_read(result_file)
    if (receipt['input_plan_sha256'] != plan_hash or receipt['call_id'] != row['call_id']
            or receipt['backend_requested'] != row['backend_requested'] or receipt['dtype'] != 'float64'
            or 'RTX 5080' not in receipt['device'] or receipt['formal_held_out_calls'] != 0):
        raise ValueError('Profile receipt differs from its requested identity')
    expected_exit = 0 if receipt['profile_usable'] else 1
    if owner['outer_exit_code']!=expected_exit or owner['native']['child_exit_code']!=expected_exit:
        raise ValueError('The profiler child or controller exit contradicts the saved status')
    actual = inputs[row['source_group']] / row['source_directory']
    replay = (audit(actual, work, 'mala') if row['model'] == GAUSSIAN else ode_replay(actual, work, 'mala'))
    traces = []
    for name in receipt['regions_with_completed_traces']:
        if not name.isidentifier():
            raise ValueError('Invalid captured operator region name')
        item = json_read(work / f'{name}.profile.json')
        observed = any(event['self_device_us'] > 0 for event in item['events'])
        if (item['invocation'] != 2 or item['has_device_events'] is not observed
                or file_hash(work / f'{name}.trace.json') != item['trace_sha256']):
            raise ValueError('Profiler trace changed')
        traces.append(dict(name=name, has_device_events=observed, trace_sha256=item['trace_sha256']))
    return dict(status=profile_state(receipt, traces, replay), path=replay, traces=traces,
                receipt_sha256=file_hash(result_file), compile_fallback=receipt['compile_fallback'],
                terminal_sha256=file_hash(terminal))


def audit_campaign(root, inputs, plan_file):
    plan = json_read(plan_file)
    if plan != bind(inputs):
        raise ValueError('Input plan or original qualification files differ')
    plan_hash = file_hash(plan_file)
    rows = []
    for row in plan['calls']:
        try:
            outcome = inspect_call(row, root, inputs, plan_hash)
        except (OSError, ValueError, KeyError, FloatingPointError) as exc:
            outcome = dict(status='evidence_gap', reason=f'{type(exc).__name__}: {exc}')
        rows.append(dict(row, **outcome))
    return dict(input_plan_sha256=plan_hash, calls=rows, counts=dict(Counter(row['status'] for row in rows)),
                ordinary_timing_eligible=False, new_sampler_calls=0, formal_held_out_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('plan', type=Path)
    parser.add_argument('output', type=Path)
    for key in ROOT_KEYS:
        parser.add_argument(f'--{key}', type=Path, required=True)
    args = parser.parse_args()
    report = audit_campaign(args.root, {key: getattr(args, key) for key in ROOT_KEYS}, args.plan)
    save(args.output, report)


if __name__ == '__main__':
    main()
