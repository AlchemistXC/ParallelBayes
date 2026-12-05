"""Verify a prospective first-use transfer index without extracting its blocks."""

import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'windows'))
from compact_transfer import file_hash, load, safe


def checked_file(root, name, digest, size=None):
    path = safe(root, name)
    if not path.is_file() or (size is not None and path.stat().st_size != size):
        raise ValueError(f'Missing file or incorrect size: {path}')
    if file_hash(path) != digest:
        raise ValueError(f'SHA-256 mismatch: {path}')
    return path


def verify(root, index, index_sha256):
    """Read each published manifest, block and source bundle from a local spool."""
    raw = index.read_bytes()
    if not re.fullmatch(r'[0-9a-f]{64}', index_sha256) or sha256(raw).hexdigest() != index_sha256:
        raise ValueError('Transfer index SHA-256 mismatch')
    record = json.loads(raw)
    if record['identity'] != 'prospective-first-use-v1':
        raise ValueError('Unexpected transfer identity')
    packets = record['packets']
    keys = [row['key'] for row in packets]
    numbered = sorted(key for key in keys if type(key) is int)
    supplements = [key for key in keys if isinstance(key, str)]
    if (len(numbered) + len(supplements) != len(packets)
            or numbered != list(range(1, record['numbered_packets'] + 1))
            or len(supplements) != record['unnumbered_prerequisite_and_supplements']
            or len(set(keys)) != len(packets)
            or len({row['directory'].casefold() for row in packets}) != len(packets)):
        raise ValueError('Missing or duplicate packet identity')

    members = {}
    packet_receipts = []
    member_records = block_count = block_bytes = bundle_count = 0
    for row in packets:
        directory = safe(root, row['directory'])
        plan = load(safe(directory, row['plan']), row['plan_sha256'])
        if len(plan['files']) != row['files'] or len(plan['chunks']) != len(row['chunks']):
            raise ValueError(f"Packet counts differ: {row['key']}")
        member_records += len(plan['files'])
        for name, info in plan['files'].items():
            value = (name, info['bytes'], info['sha256'])
            if members.setdefault(name.casefold(), value) != value:
                raise ValueError(f'Conflicting repeated member: {name}')
        for actual, manifest in zip(row['chunks'], plan['chunks'], strict=True):
            # Early publications use a different filename for the same block.
            if (actual.get('index', manifest['index']) != manifest['index']
                    or any(actual[key] != manifest[key] for key in ('bytes', 'sha256'))):
                raise ValueError(f"Block identity differs: {row['key']}")
            checked_file(directory, actual['name'], actual['sha256'], actual['bytes'])
            block_count += 1
            block_bytes += actual['bytes']
        if row['source_bundle'] is not None:
            source = checked_file(directory, row['source_bundle'], row['source_bundle_sha256'])
            refs = subprocess.run(
                ['git', 'bundle', 'list-heads', str(source)], check=True, capture_output=True, text=True)
            heads = {line.split()[0] for line in refs.stdout.splitlines() if line.strip()}
            if row['source_bundle_head'] not in heads:
                raise ValueError(f"Bundled Git ref differs: {row['key']}")
            bundle_count += 1
        packet_receipts.append({
            key: row[key] for key in ('key', 'directory', 'plan', 'plan_sha256', 'files', 'chunks',
                                      'source_bundle', 'source_bundle_sha256', 'source_bundle_head')
        })

    totals = dict(member_plan_records=member_records, distinct_original_members=len(members),
                  distinct_original_bytes=sum(value[1] for value in members.values()),
                  transfer_blocks=block_count, block_bytes=block_bytes)
    if any(total != record[key] for key, total in totals.items()):
        raise ValueError('Transfer totals differ from the index')
    return dict(identity=record['identity'], observed=datetime.now().astimezone().isoformat(),
                index_sha256=index_sha256, packets=packet_receipts, packet_count=len(packets),
                source_bundles=bundle_count, all_transfer_block_bytes_rehashed=True,
                all_bundle_bytes_rehashed_and_listed_heads_verified=True, raw_copies_created=0,
                mac_receive_verified=False, mac_replay_executed=False,
                new_sampler_calls=0, formal_held_out_calls=0, **totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path, help='Directory containing the published packet folders')
    parser.add_argument('--index', required=True, type=Path)
    parser.add_argument('--index-sha256', required=True)
    parser.add_argument('--receipt', required=True, type=Path, help='New JSON audit file')
    args = parser.parse_args()
    if args.receipt.exists():
        parser.error('Receipt already exists')
    receipt = verify(args.root, args.index, args.index_sha256)
    with args.receipt.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({key: receipt[key] for key in ('packet_count', 'transfer_blocks', 'block_bytes', 'source_bundles')}))


if __name__ == '__main__':
    main()
