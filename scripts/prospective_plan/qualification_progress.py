"""Read an append-only 880-task qualification snapshot without launching or retrying tasks."""

import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import sys

from qualification_batches import batches
from qualification_inventory import tasks


SOURCE_ROOT = Path(__file__).resolve().parents[2]
CAMPAIGNS = (
    (4, 13, 'gaussian-batches-04-13-campaign-01'),
    (14, 16, 'logistic-proxy-qualification-campaign-01'),
    (17, 25, 'ode-proxy-qualification-campaign-01'),
    (26, 31, 'longest-qualification-campaign-01'),
)


def locations(output):
    yield 1, output/'step4-moved-replay-01/output/step4-early-batches-01/first_block', None
    for number in (2,3):
        root = output/f'gaussian-corner-{number:02d}'
        yield number, root.with_name(root.name+'-results-01'), root.with_name(root.name+'-execution-01')/'qualification-owned'
    for first,last,campaign in CAMPAIGNS:
        for number in range(first,last+1):
            root = output/campaign/f'batch-{number:02d}'
            yield number,root/'results',root/'qualification'


def read_json(path):
    return json.loads(path.read_bytes())


def ledger_snapshot(path, allowed):
    if not path.exists():
        return dict(rows={},elapsed=None,sha256=None,unterminated_tail=False)
    data = path.read_bytes()
    complete, _, tail = data.rpartition(b'\n')
    parts = complete.splitlines() if b'\n' in data else []
    result = {}
    for part in parts:
        row = json.loads(part)
        key = row['task_id']
        found = result.setdefault(key,[])
        if (key not in allowed or row['status'] not in ('completed','failed')
                or row['attempt']!=len(found)+1):
            raise ValueError(f'Unexpected task, chronology or terminal status in {path}')
        found.append(row)
    seconds = [r['elapsed_seconds'] for group in result.values() for r in group]
    if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or x<0 for x in seconds):
        raise ValueError(f'Invalid elapsed time in {path}')
    return dict(rows=result,elapsed=sum(seconds) if seconds else None,
                sha256=hashlib.sha256(data).hexdigest(),unterminated_tail=bool(tail))


def native_observation(owner, observe_jobs=False):
    marker = None if owner is None else owner/'job-intent.json'
    if marker is None or not marker.is_file():
        return None
    name = read_json(marker)['name']
    if not observe_jobs:
        return dict(name=name,state='unobserved',members=[],live_tasks={})
    sys.path.insert(0,str(SOURCE_ROOT/'scripts/windows'))
    from job_objects import observe_named_job
    state = observe_named_job(name)
    live = {}
    for member in state.get('members',[]):
        if not member['member_of_owned_job']:
            continue
        pid = member['pid']
        command = member['command']
        if '--qualification-task' in command:
            i = command.index('--qualification-task')+1
            if i < len(command):
                live.setdefault(command[i],[]).append(pid)
    return dict(name=name,state=state['state'],active=state.get('active_processes'),members=state.get('members',[]),
                live_tasks=live)


def observe_batch(root, owner, allowed, observe_jobs):
    ledger = root/'qualification_ledger.jsonl'
    for _ in range(3):
        before = ledger_snapshot(ledger,allowed)
        native = native_observation(owner,observe_jobs)
        attempts = {p.name.removeprefix('attempt-') for p in root.glob('attempt-*') if p.is_dir()}
        after = ledger_snapshot(ledger,allowed)
        if before['sha256']==after['sha256']:
            return after,native,attempts,True
    return after,native,attempts,False


def snapshot(output, *, observe_jobs=False):
    if not output.is_dir():
        raise ValueError('The read-only qualification evidence root does not exist')
    plan = {row['batch']:row for row in batches()}
    assignments = {row['task_id']:row for row in tasks()}
    results = []
    statuses, stage_counts = {}, {}
    for number,root,owner in locations(output):
        ids = set(plan[number]['task_ids'])
        seen,native,attempts,stable = observe_batch(root,owner,ids,observe_jobs)
        live = set() if native is None else set(native['live_tasks'])
        if not live<=ids:
            raise ValueError(f'Native Job contains an out-of-frame task for batch {number}')
        summary = Counter()
        for task_id in sorted(ids):
            records = seen['rows'].get(task_id,[])
            if records:
                state = records[-1]['status']
            elif task_id in live:
                state = 'native_active'
            elif task_id in attempts:
                state = 'attempt_without_ledger_terminal'
            else:
                state = 'not_started'
            summary[state] += 1
            source = assignments[task_id]
            statuses[task_id] = dict(status=state,batch=number,attempts=len(records),
                                      first_terminal=records[0]['status'] if records else None,
                                      reason=records[-1]['reason'] if records else None,
                                      **{name:source[name] for name in ('model','steps','replicate','device','kernel','arm')})
        stage_counts.setdefault(plan[number]['stage'],Counter()).update(summary)
        results.append(dict(batch=number,stage=plan[number]['stage'],planned=len(ids),counts=dict(summary),
                            result_directory=root.relative_to(output).as_posix(),
                            ledger_sha256=seen['sha256'],possible_partial_append=seen['unterminated_tail'],
                            ledger_stable_during_native_observation=stable,
                            ledger_worker_time_seconds=seen['elapsed'],native_job=native,
                            closed_result_present=(root/'batch.json').is_file()))
    counts = Counter(row['status'] for row in statuses.values())
    if len(statuses)!=880:
        raise ValueError('Every original qualification task must appear exactly once')
    cost = [r['ledger_worker_time_seconds'] for r in results if r['ledger_worker_time_seconds'] is not None]
    plan_sha = hashlib.sha256(json.dumps(list(assignments.values()),sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return dict(scope='live accounting snapshot; quarantined and missing remain separate',
                observed=datetime.now().astimezone().isoformat(),planned=880,plan_sha256=plan_sha,
                counts=dict(counts),by_stage={key:dict(value) for key,value in stage_counts.items()},
                batches=results,tasks=statuses,known_ledger_worker_seconds=sum(cost) if cost else None,
                unknown_open_attempt_cost=True,artifact_hashes_reverified=False,formal_held_out_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-output',type=Path,required=True)
    parser.add_argument('--snapshot',type=Path,required=True)
    parser.add_argument('--observe-native-jobs',action='store_true')
    args = parser.parse_args()
    if args.observe_native_jobs and sys.platform!='win32':
        raise ValueError('Live native observation is available only on Windows')
    body = snapshot(args.evidence_output.resolve(),observe_jobs=args.observe_native_jobs)
    with args.snapshot.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(body,stream,indent=2,allow_nan=False)
        stream.write('\n')
    print(json.dumps({key:body[key] for key in ('observed','planned','counts','formal_held_out_calls')}))


if __name__=='__main__':
    main()
