"""Resolve the prescribed 880-task execution order without running a sampler."""
import argparse
import hashlib
import json
from pathlib import Path

from qualification_inventory import tasks

ROOT = Path(__file__).resolve().parents[2]


def batches():
    plan = tasks()
    blocks = []

    def add(stage, cells, size):
        task_ids = []
        for model, steps, repeats in cells:
            task_ids.extend(row['task_id'] for row in plan if row['stage'] == stage
                            and row['model'] == model and row['steps'] == steps
                            and row['replicate'] in repeats)
        if len(task_ids) != size:
            raise ValueError(f'{stage} batch has {len(task_ids)} instead of {size} tasks')
        blocks.append(dict(batch=len(blocks) + 1, stage=stage, count=size, task_ids=task_ids))

    low = 'gaussian_d8_m256'
    expensive = 'gaussian_d8_m65536'
    wide = 'gaussian_d128_m256'
    high = 'gaussian_d128_m65536'
    for cells in (
        [(low, 1024, (1,))], [(expensive, 1024, (1, 2))], [(wide, 1024, (1,))],
        [(high, 1024, (1, 2))], [(low, 1024, (2, 3))], [(wide, 1024, (2, 3))],
        [(expensive, 1024, (3,)), (high, 1024, (3,))],
    ):
        add('gaussian_corners', cells, 32 if len(cells) == 1 and len(cells[0][2]) == 1 else 64)
    for steps in (256, 4096):
        for repeat in (1, 2, 3):
            add('gaussian_intermediate', [(m, steps, (repeat,)) for m in
                ('gaussian_d8_m2048', 'gaussian_d128_m16384')], 24)
    for repeat in (1, 2, 3):
        add('logistic_proxy', [('logistic_proxy', 1024, (repeat,))], 16)
    ode = ('ode_normal', 'ode_fast')
    for repeats in ((1,), (2, 3), (4, 5)):
        for model in ode:
            add('ode_1024', [(model, 1024, repeats)], 16 * len(repeats))
    for repeat in (1, 2, 3):
        add('ode_4096', [(model, 4096, (repeat,)) for model in ode], 24)
    for repeats in ((1,), (2, 3)):
        for model in (low, high, 'ode_fast'):
            add('longest', [(model, 16384, repeats)], 8 * len(repeats))

    dispatched = [task_id for block in blocks for task_id in block['task_ids']]
    if len(dispatched) != 880 or set(dispatched) != {row['task_id'] for row in plan}:
        raise ValueError('Qualified batch design must cover each planned task exactly once')
    return blocks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    decisions = ROOT / 'docs/prospective-first-use-v1/DECISIONS.md'
    canonical_plan = json.dumps(tasks(), sort_keys=True, separators=(',', ':')).encode()
    record = dict(identity='prospective-first-use-v1', scope='batch ordering metadata only',
                  decisions_sha256=hashlib.sha256(decisions.read_bytes()).hexdigest(),
                  plan_sha256=hashlib.sha256(canonical_plan).hexdigest(), batches=batches())
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(record, stream, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()
