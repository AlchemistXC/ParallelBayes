"""Plan bounded private transfer from the original, quiescent qualification tree."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from audit_qualification import file_hash
from qualification_progress import snapshot
from replay_qualification_diagnostics import save_json


ROOT = Path(__file__).resolve().parents[2]
GROUPS = {
    'corner-three': (
        'gaussian-corner-03-calibration-01', 'gaussian-corner-03-inputs-01', 'gaussian-corner-03-evidence-01',
        'gaussian-corner-03-execution-01', 'gaussian-corner-03-results-01',
        'corner-three-qualification-closure-evidence-01',
    ),
    'gaussian': (
        'gaussian-batches-04-13-campaign-01', 'gaussian-batches-04-13-input-evidence-01',
        'gaussian-batches-04-13-inputs-01',
    ),
    'logistic': (
        'logistic-proxy-calibration-01', 'logistic-proxy-qualification-campaign-01',
        'logistic-proxy-input-evidence-01', 'logistic-proxy-inputs-01',
    ),
    'ode': (
        'ode-proxy-inputs-01', 'ode-proxy-input-evidence-01', 'ode-proxy-worker-native-01',
        'ode-proxy-qualification-campaign-01',
    ),
    'longest': (
        'qualification-budget-1024-anchor-01', 'qualification-auxiliary-4096-inputs-01',
        'qualification-auxiliary-4096-evidence-01', 'qualification-auxiliary-4096-calibration-01',
        'qualification-auxiliary-4096-execution-01', 'qualification-auxiliary-4096-results-01',
        'gaussian-longest-inputs-01', 'gaussian-longest-input-evidence-01', 'longest-qualification-campaign-01',
    ),
    'profiler': (
        'profiler-qualification-plan-01', 'profiler-qualification-results-01', 'compile-candidate-01/runtime.json',
        'compile-candidate-01/compile-extra.lock', 'compile-candidate-01/wheel-hash.json',
    ),
    'accounting': (
        'qualification-closeout-01', 'qualification-early-cost-accounting-01', 'qualification-r-readback-01',
        'qualification-r-readback-01-owned', 'prospective-capacity-observation-01', 'preflight-01',
        'preflight-command-01/pip-freeze.txt', 'preflight-command-01/pip-check.txt', 'followup-01/batch-order.json',
        'private-transfer-02/DELIVERY-SHA256.json', 'private-transfer-03-corner-two/DELIVERY-SHA256.json',
        'reconstruct-early-qualification-costs.py',
    ),
}
PREFIXES = ('gaussian-corner-03-', 'gaussian-batches-04-13-', 'logistic-proxy-', 'ode-proxy-', 'gaussian-longest-',
            'qualification-', 'prospective-capacity-', 'longest-qualification-', 'profiler-qualification-',
            'corner-two-private-export-')
LOG_ENDINGS = ('.json', '.log', '.stderr', '.stdout')
LOG_KINDS = ('-launch-', '-controller', '-exit-', '-observation-', '-closed-', '-command-')
RUNNERS = ('run-gaussian-corner-three-after-second.ps1', 'run-gaussian-auxiliary-4096-after-third.ps1',
           'run-gaussian-batches-04-13.ps1', 'run-logistic-proxy-calibration-after-auxiliary.ps1',
           'run-logistic-proxy-qualification.ps1', 'run-ode-proxy-worker-native.ps1',
           'run-ode-proxy-worker-native-02.ps1', 'run-ode-proxy-qualification.ps1', 'run-longest-qualification.ps1',
           'run-profiler-qualification.ps1', 'run-qualification-closeout.ps1',
           'run-second-corner-export-after-closeout.ps1', 'run-qualification-r-after-closeout.py',
           'run-qualification-bounded-return.ps1')
TEST_FILES = ('tests.xml', 'command.json', 'exit.json', 'stdout.log', 'stderr.log', 'archived-transport-readback.json')
EARLIER = ('step4-moved-replay-01/', 'gaussian-corner-02-results-01/')
ODE_RECOVERY = (
    'prospective-native-user-stop-20261127-230148-2745', 'ode-proxy-w32-interrupted-originals-01',
    'ode-proxy-w32-recovery-01', 'qualification-successors-launch-evidence-01',
    'qualification-successors-recovery-01', 'q-successor-fixture-01.xml', 'q-successor-fixture-02.xml',
)


def inventory(source):
    groups = dict(GROUPS)
    if any((source / member).exists() for member in ODE_RECOVERY):
        groups['ode-recovery'] = ODE_RECOVERY
    selected = {name: [member for member in members if (source / member).exists()] for name, members in groups.items()}
    missing = {name: sorted(set(members) - set(selected[name])) for name, members in groups.items()}
    busy = selected['accounting']
    intake = source / 'gaussian-corner-03-execution-01'
    if intake.is_dir():
        # Retain the real test command, JUnit and owner evidence. Pytest scratch
        # directories may contain intentionally malformed test assets.
        selected['corner-three'].remove(intake.name)
        selected['corner-three'].extend(path.relative_to(source).as_posix() for path in sorted(intake.iterdir())
                                        if path.name != 'pytest-temp')
    for path in sorted(source.iterdir()):
        provenance = (path.name.startswith(PREFIXES) and path.name.endswith(LOG_ENDINGS)
                      and any(kind in path.name for kind in LOG_KINDS))
        if path.is_file() and (provenance or path.name in RUNNERS):
            busy.append(path.name)
        if path.is_dir() and path.name.startswith(PREFIXES) and '-tests-' in path.name:
            busy.extend((path / name).relative_to(source).as_posix() for name in TEST_FILES if (path / name).is_file())
    return {name: dict(members=sorted(set(members)), missing=missing[name]) for name, members in selected.items()}


def native_observations(source, selections):
    from job_objects import observe_named_job

    observed = {}
    for details in selections.values():
        for member in details['members']:
            candidate = source / member
            if not candidate.is_dir():
                continue
            for marker in candidate.rglob('job-intent.json'):
                name = json.loads(marker.read_bytes())['name']
                if name in observed:
                    continue
                state = observe_named_job(name)
                active = state.get('active_processes')
                if state['state'] != 'absent' and active != 0:
                    raise ValueError(f'Ongoing or unknown native Job: {name}')
                observed[name] = dict(state=state['state'], active_processes=active,
                                      marker=marker.relative_to(source).as_posix(), marker_sha256=file_hash(marker))
    return observed


def git(*args):
    return subprocess.check_output(['git', *map(str, args)], text=True, cwd=ROOT).strip()


def closed_artifacts(source, closed, observed):
    accounting = source / 'qualification-closeout-01/global'
    ledger = accounting / 'qualification_ledger.jsonl'
    if file_hash(ledger) != closed['ledger_sha256']:
        raise ValueError('The consolidated ledger changed after closeout')
    bindings = json.loads((accounting / 'accounting.json').read_bytes())['batch_ledger_bindings']
    if {row['batch']: row['ledger_sha256'] for row in bindings} != {
            row['batch']: row['ledger_sha256'] for row in observed['batches'] if row['ledger_sha256'] is not None}:
        raise ValueError('An original batch ledger changed after closeout')
    expected = {}
    with ledger.open(encoding='utf-8') as stream:
        for line in stream:
            for asset in json.loads(line)['artifacts']:
                name = asset['path']
                if name.startswith(EARLIER):
                    continue   # Earlier independent transfer inventories retain these original paths.
                if expected.setdefault(name, asset['sha256']) != asset['sha256']:
                    raise ValueError(f'Contradictory closed ledger checksums for {name}')
    return expected


def seal(source, output, expected_commit):
    from compact_transfer import plan

    if git('rev-parse', 'HEAD') != expected_commit or git('status', '--porcelain'):
        raise ValueError('Use the recorded clean source checkout when planning private return')
    source = source.resolve(strict=True)
    output = output.resolve()
    if output.is_relative_to(source) or source.is_relative_to(output):
        raise ValueError('Save the staged transfer plans outside the original evidence root')
    final = source / 'qualification-closeout-01/closeout.json'
    closed = json.loads(final.read_bytes())
    launch = json.loads((source / 'qualification-closeout-exit-01.json').read_bytes())
    if (closed['planned'] != 880 or closed['identity'] != 'prospective-first-use-v1'
            or closed['formal_held_out_calls'] != 0 or launch['exit_code'] != 0):
        raise ValueError('The original Windows closeout receipt is missing or differs')
    observed = snapshot(source, observe_jobs=True)
    if (observed['counts'] != closed['counts'] or observed['plan_sha256'] != closed['plan_sha256']
            or any(row['native_job'] and row['native_job']['active'] for row in observed['batches'])):
        raise ValueError('The original qualification task frame or native state has changed')
    expected_assets = closed_artifacts(source, closed, observed)
    selections = inventory(source)
    jobs = native_observations(source, selections)
    output.mkdir()
    bundle = output / 'prospective-first-use-windows-source.bundle'
    git('bundle', 'create', bundle, 'HEAD')
    if f'{expected_commit} HEAD' not in git('bundle', 'list-heads', bundle).splitlines():
        raise ValueError('The source bundle does not advertise the pinned source')
    git('bundle', 'verify', bundle)
    seen = set()
    groups = {}
    for name, details in selections.items():
        manifest = output / f'{name}.json'
        group = None
        if details['members']:
            group = plan(source, manifest, include=details['members'])
            files = json.loads(manifest.read_bytes())['files']
            if seen.intersection(files):
                raise ValueError('A raw artifact was planned in more than one transfer increment')
            for path, entry in files.items():
                expected = expected_assets.pop(path, None)
                if expected is not None and entry['sha256'] != expected:
                    raise ValueError(f'Raw attempt artifact differs from the closed ledger: {path}')
            seen.update(files)
            group['manifest'] = manifest.name
        groups[name] = dict(**details, blocks=group)
    if expected_assets:
        raise ValueError('Selected increments omit assets referenced by the closed qualification ledger')
    if git('rev-parse', 'HEAD') != expected_commit or git('status', '--porcelain'):
        raise ValueError('Source checkout changed during transfer planning')
    result = dict(identity=closed['identity'], scope='Windows qualification archive inventory', source_commit=expected_commit,
                  source_bundle=dict(name=bundle.name, bytes=bundle.stat().st_size, sha256=file_hash(bundle)),
                  closeout_sha256=file_hash(final), qualification_ledger_sha256=closed['ledger_sha256'],
                  counts=closed['counts'], native_jobs=jobs, groups=groups, file_count=len(seen),
                  all_declared_evidence_present=all(not row['missing'] for row in groups.values()),
                  mac_reception_verified=False, formal_held_out_calls=0, new_sampling_calls=0, whole_tar_created=False)
    index = output / 'RETURN-INDEX.json'
    save_json(index, result)
    with (output / 'RETURN-INDEX.json.sha256').open('x', encoding='ascii', newline='\n') as stream:
        stream.write(f'{file_hash(index)}  {index.name}\n')
    return dict(index=str(index), files=len(seen), index_sha256=file_hash(index), counts=closed['counts'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-commit')
    parser.add_argument('--host-lock', type=Path)
    parser.add_argument('--inventory-only', action='store_true')
    args = parser.parse_args()
    if args.inventory_only:
        if args.output.resolve().is_relative_to(args.source.resolve()):
            raise ValueError('Write inventory outside the evidence source')
        save_json(args.output, inventory(args.source.resolve(strict=True)))
        return
    if os.name != 'nt' or not args.source_commit or not args.host_lock:
        parser.error('Final planning must run with a pinned source commit and the real native shared host lock')
    sys.path.insert(0, str(ROOT / 'scripts/windows'))
    sys.path.insert(0, str(ROOT / 'scripts/completion'))
    from formal_runtime import host_lease

    with host_lease(args.host_lock, 'prospective qualification private return planning'):
        print(json.dumps(seal(args.source, args.output, args.source_commit)))


if __name__ == '__main__':
    main()
