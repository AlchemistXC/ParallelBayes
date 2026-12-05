from hashlib import sha256
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/prospective_plan'))
from verify_return_index import verify
from compact_transfer import emit, plan


def spool(tmp_path, second_payload=b'original'):
    root = tmp_path / 'spool'
    root.mkdir()
    packets = []
    for folder, key, payload in [('early', 'setup', b'original'), ('packet-1', 1, second_payload)]:
        source = tmp_path / f'{folder}-input'
        source.mkdir()
        (source / 'data.bin').write_bytes(payload)
        packet = root / folder
        packet.mkdir()
        manifest = packet / 'plan.json'
        summary = plan(source, manifest)
        block = packet / 'legacy.block'
        emitted = emit(source, manifest, summary['manifest_file_sha256'], 0, block)
        packets.append(dict(directory=folder, key=key, files=1, plan=manifest.name,
                            plan_sha256=summary['manifest_file_sha256'],
                            chunks=[dict(name=block.name, bytes=emitted['bytes'], sha256=emitted['sha256'])],
                            source_bundle=None, source_bundle_sha256=None, source_bundle_head=None))
    index = tmp_path / 'INDEX.json'
    index.write_text(json.dumps(dict(identity='prospective-first-use-v1', numbered_packets=1,
                                     unnumbered_prerequisite_and_supplements=1, packets=packets,
                                     member_plan_records=2, distinct_original_members=1,
                                     distinct_original_bytes=8, transfer_blocks=2, block_bytes=16)),
                     encoding='utf-8')
    return root, index, sha256(index.read_bytes()).hexdigest()


def test_verifies_legacy_chunk_names_and_shared_member(tmp_path):
    root, index, digest = spool(tmp_path)
    before = {path: path.read_bytes() for path in root.rglob('*') if path.is_file()}
    receipt = verify(root, index, digest)
    assert receipt['transfer_blocks'] == 2 and receipt['distinct_original_members'] == 1
    assert receipt['raw_copies_created'] == 0
    assert receipt['mac_replay_executed'] is False
    assert {path: path.read_bytes() for path in root.rglob('*') if path.is_file()} == before


def test_refuses_wrong_index_hash(tmp_path):
    root, index, _ = spool(tmp_path)
    with pytest.raises(ValueError, match='index SHA-256 mismatch'):
        verify(root, index, '0' * 64)


def test_refuses_same_size_corrupt_block(tmp_path):
    root, index, digest = spool(tmp_path)
    (root / 'packet-1' / 'legacy.block').write_bytes(b'modified')
    with pytest.raises(ValueError, match='SHA-256 mismatch'):
        verify(root, index, digest)


def test_refuses_conflicting_shared_member(tmp_path):
    root, index, digest = spool(tmp_path, second_payload=b'modified')
    with pytest.raises(ValueError, match='Conflicting repeated member'):
        verify(root, index, digest)
