"""Read resource observations from one closed qualification batch and its native owner."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

from audit_qualification import file_hash
from qualification_batches import batches
from qualification_inventory import tasks


def read(path):
    return json.loads(path.read_bytes())


def byte_count(value, label):
    if type(value) is not int or value<0:
        raise ValueError(f'Invalid {label} from original native evidence')
    return value


def summarize_job(owner):
    finished = read(owner/'finished.json')
    final = finished['job_final']
    if final is None or final['active_processes']!=0 or finished['exit_code']!=0 or finished['error'] is not None:
        raise ValueError('A closed native Job receipt is required')
    job = read(owner/'job-intent.json')['name']
    if final['job_name']!=job:
        raise ValueError('Owner closure refers to a different native Job')
    log = owner/'ownership.ndjson'
    count = 0
    peak_rss = 0
    raw_commit_counter = 0
    low_free = None
    with log.open(encoding='utf-8') as stream:
        for line in stream:
            point = json.loads(line)
            if point['job_name']!=job:
                raise ValueError('Ownership time series changed its native Job identity')
            peak_rss = max(peak_rss,byte_count(point['sampled_rss_bytes'],'sampled process-set RSS'))
            raw_commit_counter = max(raw_commit_counter,byte_count(point['kernel_peak_job_commit_bytes'],'kernel Job counter'))
            free = byte_count(point['disk_free_bytes'],'volume free-space observation')
            low_free = min(free,low_free) if low_free is not None else free
            count += 1
    if not count:
        raise ValueError('Native Job memory observations are absent')
    raw_commit_counter = max(raw_commit_counter,byte_count(final['kernel_peak_job_commit_bytes'],'kernel Job counter'))
    return dict(name=job, observations=count, observed_sampled_process_set_rss_peak_bytes=peak_rss,
                raw_peak_job_memory_counter_bytes=raw_commit_counter, minimum_observed_disk_free_bytes=low_free,
                job_commit_limit_bytes=final['hard_job_commit_limit_bytes'],final_active_processes=0,
                observed_job_cpu_seconds=final['job_cpu_seconds'], memory_poll_is_hard_bound=False,
                raw_job_counter_is_vram=False, raw_job_counter_is_certified_successful_commit_peak=False,
                owner_terminal_sha256=file_hash(owner/'finished.json'),ownership_sha256=file_hash(log))


def summarize(root, owner, number):
    planned = set(batches()[number-1]['task_ids'])
    assignments = {row['task_id']:row for row in tasks() if row['task_id'] in planned}
    ledger = root/'qualification_ledger.jsonl'
    closure = read(root/'batch.json')
    started = read(owner/'started.json')
    cmd = started['command']
    original = cmd[cmd.index('--output')+1] if '--output' in cmd else cmd[cmd.index('first_block')+1]
    if original.replace('\\','/').rsplit('/output/',1)[-1] != root.resolve().as_posix().rsplit('/output/',1)[-1]:
        raise ValueError('Original native Job output differs from the received qualification directory')
    if closure['status']!='completed' or closure['ledger_sha256']!=file_hash(ledger):
        raise ValueError('A closed original qualification ledger with matching checksum is required')
    records = [json.loads(line) for line in ledger.read_text(encoding='utf-8').splitlines()]
    if (len(records)!=len(planned) or {row['task_id'] for row in records}!=planned
            or any(row['status']!='completed' for row in records)):
        raise ValueError('Resource observations do not cover this closed original batch')
    device_rows = defaultdict(list)
    for row in records:
        task = assignments[row['task_id']]
        case = root/('attempt-'+row['task_id'])
        result = case/'work/result.json'
        expected = {entry['path']:entry['sha256'] for entry in row['artifacts']}.get(result.relative_to(root).as_posix())
        if expected!=file_hash(result):
            raise ValueError('Memory receipt is outside the original task ledger')
        receipt = read(result)
        device = task['device']
        if receipt['diagnostics']['tensor_device'].split(':')[0]!=device:
            raise ValueError('Actual device differs from the planned resource row')
        mem = receipt['memory']
        allocated = reserved = None
        if device=='cuda':
            allocated = byte_count(mem['peak_allocated_bytes'],'CUDA tensor allocation peak')
            reserved = byte_count(mem['peak_reserved_bytes'],'CUDA allocator reserve peak')
            if allocated>reserved:
                raise ValueError('CUDA allocator reserve peak is below the allocation peak')
        device_rows[device].append(dict(task_id=row['task_id'], model=task['model'],kernel=task['kernel'],arm=task['arm'],
                                        retained=task['steps'],peak_cuda_allocated_bytes=allocated,
                                        peak_cuda_reserved_bytes=reserved,result_sha256=expected))
    summary = {key:dict(measured_attempts=len(rows),
        maximum_observed_cuda_allocated_bytes=max((r['peak_cuda_allocated_bytes'] for r in rows),default=None) if key=='cuda' else None,
        maximum_observed_cuda_reserved_bytes=max((r['peak_cuda_reserved_bytes'] for r in rows),default=None) if key=='cuda' else None,
        attempts=rows) for key,rows in sorted(device_rows.items())}
    return dict(batch=number,planned=len(planned),ledger_sha256=closure['ledger_sha256'],device_attempts=summary,
                native_job=summarize_job(owner),maximum_device_capacity_certified=False,
                measurement_scope='archived sampled process-set RSS and per-worker PyTorch CUDA allocator peaks',
                new_sampling_calls=0,formal_held_out_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('result',type=Path)
    parser.add_argument('owner',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--batch',type=int,choices=range(1,32),required=True)
    args = parser.parse_args()
    record = summarize(args.result,args.owner,args.batch)
    with args.output.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(record,stream,indent=2,allow_nan=False)
        stream.write('\n')


if __name__=='__main__':
    main()
