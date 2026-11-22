"""Read the specific step-4 receipts required to release the first rehearsal."""
import argparse
import json
from pathlib import Path, PurePosixPath

from audit_qualification import file_hash
from gaussian_evidence import json_read
from qualification_inventory import COMBINATIONS


NUTS_MODELS = ('logistic','ode')
CPU_ODE_POINTS = ('normal','fast','normal-fallback','fast-fallback')
ODE_WORKLOADS = ('normal','fast')
ROLES = {'calibration','ode_static','compiled_gaussian_sequential','compiled_gaussian_quasi_deer',
         'ode_compiler_scope',*(f'ode_window_{device}_{model}' for device in ('cpu','cuda') for model in ODE_WORKLOADS),
         *(f'nuts_{model}_{i}' for model in NUTS_MODELS for i in (1,2,3))}


def safe(root,relative):
    rel = PurePosixPath(relative)
    if rel.is_absolute() or '..' in rel.parts or '\\' in relative:
        raise ValueError('Expected a relative POSIX receipt path')
    dest = (root/rel).resolve(strict=True)
    if not dest.is_relative_to(root.resolve()):
        raise ValueError('Receipt path escapes evidence root')
    return dest


def nuts(path, model):
    record = json_read(path)
    intent = json_read(path.parent/'intent.json')
    if path.parent.name.endswith('-attempt-02'):
        prior = path.parent.with_name(path.parent.name.removesuffix('-attempt-02'))
        recovery = path.parent.parent/(path.parent.name+'-recovery.json')
        old = json_read(prior/'intent.json')
        witness = json_read(recovery)
        retry = intent['retry']
        if (retry['attempt'] != 2 or retry['prior_sibling'] != prior.name
                or retry['prior_intent_sha256'] != file_hash(prior/'intent.json')
                or retry['recovery_sha256'] != file_hash(recovery)
                or witness['classification'] != 'infrastructure_interruption'
                or witness['old_job_state'] != 'absent'
                or file_hash(prior/'inputs.npz') != old['input_sha256']
                or intent['input_sha256'] != old['input_sha256']
                or any(intent[key] != old[key] for key in old)):
            raise ValueError('Interrupted NUTS input or recovery evidence differs')
        for chain in range(4):
            first = prior/f'chain-{chain}'
            second = path.parent/f'chain-{chain}'
            for name in ('rng.json','rng.npz'):
                if (first/name).is_file() and file_hash(first/name) != file_hash(second/name):
                    raise ValueError(f'Retry initial RNG bytes differ for chain {chain}')
    known_model = record.get('model',intent.get('model'))
    if known_model is None and record.get('scope')=='synthetic logistic proxy only':
        known_model = 'logistic'
    workers = record['workers']
    if (known_model!=model or record['status']!='completed' or record['technical_smoke'] or
        not (record['warmup']==1024 and record['retained']==4096) or len(workers)!=4 or
        {w['chain'] for w in workers}!=set(range(4)) or len({w['pid'] for w in workers})!=4 or
        any(w['legacy_mcmc_diagnostics_called'] for w in workers)):
        raise ValueError('Long four-process NUTS milestone has not passed')
    if (record['prepared_input_sha256']!=file_hash(path.parent/'inputs.npz') or
            record['r']['roundtrip_sha256']!=file_hash(path.parent/'r-diagnostics/draws.f64') or
            record['r']['diagnostics_sha256']!=file_hash(path.parent/'r-diagnostics/posterior.json')):
        raise ValueError('Long NUTS asset hashes differ')
    for w in workers:
        folder = path.parent/f'chain-{w["chain"]}'
        for name,digest in w['files'].items():
            if file_hash(safe(folder,name))!=digest:
                raise ValueError('Persisted long-NUTS chain asset changed')
    command = path.parent.with_name(path.parent.name+'-command')
    done = json_read(command/'finished.json')
    if (done['exit_code']!=0 or done['job_final']['active_processes']!=0 or
            done['job_final']['total_processes']<5):
        raise ValueError('Owned NUTS process closure evidence differs')
    return record['prepared_input_sha256']


def verify(release_path):
    return verify_payload(json_read(release_path),release_path.parent)


def verify_payload(release, root):
    if release.get('scope')!='prospective_step4_actual' or release.get('passed') is not True:
        raise ValueError('Step 4 has not been released')
    assets = release['artifacts']
    by_role = {item['role']:item for item in assets}
    if set(by_role)!=ROLES or len(assets)!=len(ROLES):
        raise ValueError('Missing, duplicate or unrecognized step-4 evidence roles')
    paths = {}
    for role,item in by_role.items():
        path = safe(root,item['path'])
        if file_hash(path)!=item['sha256']:
            raise ValueError(f'Changed step-4 receipt for {role}')
        paths[role] = path
    audit = json_read(paths['calibration'])
    cells = {f'{d}-{k}' for d,k in COMBINATIONS}
    if audit.get('passed') is not True or set(audit['cells'])!=cells or any(
        x['calibration']!=9 or x['fitting']!=3 or x['probe_only']!=9 or
        x['delivered']+x['failed']!=60 or not x['exact_calibration_reconstruction']
        for x in audit['cells'].values()):
        raise ValueError('Measured calibration reconstruction is incomplete')
    ode = json_read(paths['ode_static'])
    if (ode.get('passed') is not True or ode.get('device')!='cpu' or not ode.get('branches')
            or any(ode['static'].get(key)!=dict(passed=21,failed=0) for key in CPU_ODE_POINTS)):
        raise ValueError('ODE retry/fallback numerical evidence is incomplete')
    for device in ('cpu','cuda'):
        for model in ODE_WORKLOADS:
            receipt = json_read(paths[f'ode_window_{device}_{model}'])
            if (receipt.get('passed') is not True or receipt['device']!=device or receipt['target']!=model
                    or len(receipt['paths'])!=4 or not all(receipt['paths'].values())
                    or not receipt.get('forced_exhaustion_quarantined')):
                raise ValueError(f'Adaptive ODE paths not released on {device} {model}')
    for model in NUTS_MODELS:
        ids = [nuts(paths[f'nuts_{model}_{i}'],model) for i in (1,2,3)]
        if len(set(ids))!=3:
            raise ValueError('Long NUTS repeat inputs overlap')
    for executor in ('sequential','quasi_deer'):
        report = json_read(paths['compiled_gaussian_'+executor])
        if (report['executor']!=executor or report['steps']!=1024 or
            not report['runs'] or report['runs'][0]['name']!='eager' or not report['runs'][0]['passed']
            or len(report['runs'])<2):
            raise ValueError('A measured compile attempt with a valid eager comparator is required')
    compiler = json_read(paths['ode_compiler_scope'])
    if compiler.get('eager_native') is not True or compiler.get('actual_compile_attempt') is not True:
        raise ValueError('ODE eager and compile scopes have not been attempted')
    return audit


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('release',type=Path)
    args = p.parse_args()
    status = verify(args.release)
    print(json.dumps(dict(passed=True, calibration_scope=status['scope'])))


if __name__=='__main__':
    main()
