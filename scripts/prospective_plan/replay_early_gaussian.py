"""Independently check the 24-call rehearsal or 32-call Gaussian first block."""
import argparse
import json
from pathlib import Path

import numpy as np

from audit_qualification import audit as audit_ledger, file_hash
from gaussian_batches import FIRST, verify_rehearsal
from gaussian_evidence import audit, json_read
from qualification_inventory import COMBINATIONS


def replay(root):
    batch = json_read(root/'batch.json')
    ledger = root/'qualification_ledger.jsonl'
    if file_hash(ledger)!=batch['ledger_sha256']:
        raise ValueError('Early-batch ledger changed')
    if batch['scope']=='rehearsal':
        verify_rehearsal(root)
        frame = {f'rehearsal-{r}-{d}-{k}-{arm}':dict(device=d,kernel=k,arm=arm,replicate=r)
                 for r in (1,2) for d,k in COMBINATIONS for arm in ('first_use','sequential','w32')}
    elif batch['scope']=='first_block':
        counts = audit_ledger(ledger,root)
        if counts['total_attempts']!=32 or counts['stages']['gaussian_corners']['first_completed']!=32:
            raise ValueError('First-block frame does not have 32 completed tasks')
        frame = {r['task_id']:r for r in FIRST}
    else:
        raise ValueError('A closed early Gaussian batch is required')
    records = [json.loads(line) for line in ledger.read_text(encoding='utf-8').splitlines()]
    if len(records)!=len(frame) or {a['task_id'] for a in records}!=set(frame):
        raise ValueError('Early-batch task IDs differ')
    by_pair = {}
    independent = []
    for record in records:
        key = record['task_id']
        row = frame[key]
        source = root/'inputs'/f"{batch['scope']}-{row['replicate']}"
        destination = root/f'attempt-{key}'
        verdict = audit(source,destination/'work',row['kernel'])
        if not verdict['passed']:
            raise ValueError(f'Independent replay failed on {key}')
        independent.append(dict(task_id=key,**verdict))
        elapsed = json_read(destination/'intent.json')['started_ns']
        arm = row['arm']
        with np.load(destination/'work/path.npz',allow_pickle=False) as witness:
            accept,path = witness['accept'],witness['path']
        by_pair.setdefault((row['replicate'],row['device'],row['kernel']),{})[arm] = (elapsed,accept,path,record)
    contrasts = []
    for (replicate,device,kernel),arms in by_pair.items():
        base,base_accept,baseline,rec = arms['sequential']
        selection_time,_,_,_ = arms['first_use']
        if selection_time>=base:
            raise ValueError('Baseline was submitted before the first-use run')
        for arm,(_,accept,path,record) in arms.items():
            if not np.array_equal(accept,base_accept):
                raise ValueError('Paired acceptances differ')
            diff = float(np.max(np.abs(path-baseline)/(1e-8+1e-8*np.abs(baseline))))
            contrasts.append(dict(replicate=replicate,device=device,kernel=kernel,arm=arm,
                                  path_max_normalized_difference=diff,
                                  elapsed_seconds=record['elapsed_seconds'],paired_baseline_seconds=rec['elapsed_seconds']))
    return dict(passed=True,scope=batch['scope'],paths=independent,contrasts=contrasts,new_sampling_calls=0)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('evidence',type=Path)
    p.add_argument('output',type=Path)
    args = p.parse_args()
    report = replay(args.evidence)
    with args.output.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(report,stream,indent=2,allow_nan=False)
        stream.write('\n')


if __name__=='__main__':
    main()
