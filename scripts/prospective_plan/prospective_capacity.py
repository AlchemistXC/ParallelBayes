"""Account for actual study capacity, including co-resident volumes and unknowns."""

import argparse
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT/'docs/prospective-first-use-v1/DECISIONS.md'
IDENTITY = 'prospective-first-use-v1'
RESOURCES = {'windows_hours':'hours','windows_disk':'bytes','mac_disk':'bytes','archive':'bytes'}
DISKS = set(RESOURCES)-{'windows_hours'}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def checked_asset(root, reference):
    if reference is None:
        return None
    value = reference['file']
    relative = PurePosixPath(value)
    path = (root/relative).resolve(strict=True)
    if (not relative.parts or relative.is_absolute() or '..' in relative.parts or '\\' in value
            or not path.is_relative_to(root) or digest(path)!=reference['sha256']):
        raise ValueError('Capacity evidence path or SHA-256 differs')
    return reference['sha256']


def amount(value, unit, *, positive=False):
    if value is None:
        return None
    if (isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value)
            or value<0 or (positive and value==0) or (unit=='bytes' and type(value) is not int)):
        raise ValueError(f'Invalid measured or confirmed capacity amount in {unit}')
    return value


def within(use, available):
    if use is None or available is None:
        return None
    return Decimal(str(use))*5 <= Decimal(str(available))*4


def evaluate(root, record):
    root = root.resolve(strict=True)
    if (record['identity']!=IDENTITY or record['decisions_sha256']!=digest(DESIGN)
            or record['evidence_kind']!='actual' or set(record['resources'])!=set(RESOURCES)):
        raise ValueError('The capacity input does not describe the active full study')
    resources = {}
    for name,unit in RESOURCES.items():
        source = record['resources'][name]
        planned = amount(source['conservative'],unit)
        available = amount(source['confirmed_available'],unit,positive=True)
        foreign = checked_asset(root,source['confirmation'])
        estimate = checked_asset(root,source['usage_evidence'])
        if (available is None)!=(foreign is None) or (planned is None)!=(estimate is None):
            raise ValueError(f'Capacity amounts require supporting evidence for {name}')
        observation = source.get('physical_observation')
        resources[name] = dict(unit=unit,conservative=planned,available=available,within_80_percent=within(planned,available),
                               available_proof_sha256=foreign,usage_proof_sha256=estimate,
                               physical_observation_sha256=checked_asset(root,observation))

    accounted = set()
    compresence = []
    volume_ids = set()
    for volume in record['volumes']:
        roles = set(volume['roles'])
        if (not roles or not roles<=DISKS or accounted & roles or len(roles)!=len(volume['roles'])
                or not volume['volume_id'] or volume['volume_id'] in volume_ids):
            raise ValueError('A storage role or physical volume was assigned more than once')
        accounted.update(roles)
        volume_ids.add(volume['volume_id'])
        evidence = checked_asset(root,volume['confirmation'])
        available = amount(volume['confirmed_available_bytes'],'bytes',positive=True)
        if (evidence is None)!=(available is None):
            raise ValueError('A volume budget requires evidence of its confirmed space')
        occupied = amount(volume['additional_simultaneous_bytes'],'bytes')
        peak_proof = checked_asset(root,volume['simultaneous_usage_evidence'])
        if (peak_proof is None)!=(occupied is None):
            raise ValueError('Simultaneous space accounting requires its measured or conservatively projected basis')
        uses = [resources[role]['conservative'] for role in sorted(roles)]
        combined = occupied+sum(uses) if occupied is not None and None not in uses else None
        compresence.append(dict(volume_id=volume['volume_id'],roles=sorted(roles),peak_bytes=combined,
                                available_bytes=available,within_80_percent=within(combined,available),
                                within_capacity=None if combined is None or available is None else combined<=available,
                                confirmation_sha256=evidence,simultaneous_proof_sha256=peak_proof))

    single = record['single_task']
    limits = {}
    for field in ('ram','vram'):
        row = single[field]
        used = amount(row['observed_peak_bytes'],'bytes')
        ceiling = amount(row['supported_limit_bytes'],'bytes',positive=True)
        proof = checked_asset(root,row['observation'])
        if (used is None)!=(proof is None) or (used is None)!=(ceiling is None):
            raise ValueError('Single-task memory must bind the observation and its own resource limit')
        limits[field] = dict(observed_peak_bytes=used,supported_limit_bytes=ceiling,proof_sha256=proof,
                             within_limit=None if used is None else used<=ceiling)

    flags = [row['within_80_percent'] for row in resources.values()]
    flags.extend(row['within_capacity'] for row in compresence)
    flags.extend(row['within_limit'] for row in limits.values())
    status = 'exceeded' if False in flags else 'passed' if None not in flags and accounted==DISKS else 'pending'
    return dict(identity=IDENTITY,scope='prospective_capacity_budget',evidence_kind='actual',status=status,
                decisions_sha256=record['decisions_sha256'],resources=resources,volume_peaks=compresence,
                unassigned_storage_roles=sorted(DISKS-accounted),single_task=limits,
                mac_reception_verified=False,formal_held_out_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('evidence_root',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    result = evaluate(args.evidence_root,json.loads(args.source.read_bytes()))
    result['capacity_input_sha256'] = digest(args.source)
    if args.output.name=='capacity.json' and result['status']!='passed':
        raise ValueError('Keep an incomplete or exceeded capacity assessment separate from the release receipt')
    with args.output.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(result,stream,indent=2,allow_nan=False)
        stream.write('\n')
    print(result['status'])


if __name__=='__main__':
    main()
