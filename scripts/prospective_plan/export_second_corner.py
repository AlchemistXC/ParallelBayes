"""Seal only closed second-corner evidence and export a verifiable private Windows increment."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from audit_qualification import audit, file_hash
from gaussian_corner_two import calibration_binding
from gaussian_evidence import json_read
from prepare_gaussian_corner_two import verify as verify_inputs
from qualification_batches import batches
from run_gaussian_qualification import previous_binding
from windows_gaussian_campaign import ROOT, git_identity, job_closed
from windows_profile_campaign import native_status
from nuts_long import save


PHASES = ('development-calibration', 'independent-replay')
BASE = ROOT/'output'
MODEL = 'gaussian_d8_m65536'


def receipt(rscript, mode):
    calibration = BASE/'gaussian-corner-02-calibration-01'
    measured = calibration_binding(calibration, rscript, MODEL, 1024)
    jobs = {phase: job_closed(calibration/'owned'/phase) for phase in PHASES}
    early = BASE/'step4-moved-replay-01/output/step4-early-batches-01'
    source = BASE/'gaussian-corner-02-inputs-01'
    frozen = verify_inputs(early/'first_block',early/'first-block-replay.json',source)
    record = dict(schema='prospective-windows-second-corner-return-v1',
                  export_scope=mode, calibration=measured, native_calibration_jobs=jobs,
                  sealed_inputs=frozen, examined_qualification_results=False, formal_held_out_calls=0,
                  independent_mac_replay='pending', new_sampler_calls=0)
    if mode == 'calibration':
        return record
    run = BASE/'gaussian-corner-02-execution-01'
    result = BASE/'gaussian-corner-02-results-01'
    preflight = BASE/'gaussian-corner-02-preflight-02'
    preflight_jobs = {phase:job_closed(preflight/f'{phase}-owned')
                      for phase in ('portable-tests','closed-first-block-readback','contract')}
    if mode == 'qualification':
        proof = previous_binding(result,run/'replay.json',batches()[1])
        closed = {phase:job_closed(run/f'{phase}-owned') for phase in ('qualification','independent-replay')}
    else:
        closed = {'qualification': native_status(run/'qualification-owned')}
        optional = run/'independent-replay-owned'
        if optional.exists():
            closed['independent-replay'] = native_status(optional)
        ledger = result/'qualification_ledger.jsonl'
        accounting = audit(ledger,result)
        planned = set(batches()[1]['task_ids'])
        attempted = {json.loads(line)['task_id'] for line in ledger.read_text(encoding='utf-8').splitlines()}
        if not attempted <= planned:
            raise ValueError('Stopped qualification includes an unrelated task')
        proof = dict(verified_scope='preserved original attempts without qualification release',
                     ledger_sha256=accounting['ledger_sha256'], planned=len(planned), ledger_attempts=len(attempted),
                     task_ids_without_ledger_terminal=sorted(planned-attempted))
    record.update(examined_qualification_results=True, batch=proof,
                  native_qualification_jobs=closed, native_preflight_jobs=preflight_jobs)
    return record


def members(mode):
    required = ['output/gaussian-corner-02-calibration-01', 'output/gaussian-corner-02-calibration-launch-01.json',
                'output/run-gaussian-corner-two-calibration.ps1', 'output/gaussian-corner-02-inputs-01',
                'output/gaussian-corner-02-evidence-01', 'output/preflight-01',
                'output/corner-two-calibration-closure-evidence-01',
                'output/preflight-command-01/pip-freeze.txt', 'docs/prospective-first-use-v1/WINDOWS-GAUSSIAN-CORNER-TWO.md',
                'output/private-transfer-02/DELIVERY-SHA256.json']
    if mode != 'calibration':
        required.extend(f'output/{item}' for item in (
            'gaussian-corner-02-execution-01', 'gaussian-corner-02-results-01',
            'gaussian-corner-02-execution-launch-01.json', 'gaussian-corner-02-preflight-launch-01.json',
            'gaussian-corner-02-preflight-launch-02.json', 'run-gaussian-corner-two-after-preflight.ps1',
            'check-gaussian-corner-two-after-calibration-02.ps1', 'gaussian-corner-02-preflight-02'))
    if mode == 'qualification':
        required.append('output/corner-two-qualification-closure-evidence-01')
    if any(not (ROOT/item).exists() for item in required):
        missing = [name for name in required if not (ROOT/name).exists()]
        raise ValueError(f'Missing closed return evidence: {missing}')
    entries = []
    for name in required:
        path = ROOT/name
        if path.name=='gaussian-corner-02-preflight-02':
            # Pytest intermediates are excluded, while actual commands, logs and JUnit are retained.
            entries.extend(p.relative_to(ROOT).as_posix() for p in sorted(path.iterdir())
                           if p.name not in ('pytest-temp','test-temp'))
        else:
            entries.append(name)
    return entries


def call(argv):
    return subprocess.check_output(list(map(str,argv)),cwd=ROOT,text=True).strip()


def export(rscript, output, metadata, mode):
    commit = git_identity()
    sources = members(mode)
    proof = receipt(rscript,mode)
    branch = call(['git','branch','--show-current'])
    if not branch or output.exists() or metadata.exists():
        raise ValueError('Use a clean named branch and fresh separate archive and metadata roots')
    metadata.mkdir()
    save(metadata/'increment.json',dict(proof,export_source_commit=commit,export_branch=branch,
                                        selected_evidence=sources))
    command = [sys.executable,'-B','scripts/windows/export_results.py','--run',metadata,'--output',output]
    for item in sources:
        command.extend(('--include',item))
    archive = Path(call(command))
    verification = output/'archive-verification.json'
    call([sys.executable,'-B','scripts/verify-windows-return.py',archive,'--output',verification])
    bundle = output/'prospective-first-use-corner-two-source.bundle'
    call(['git','bundle','create',bundle,branch])
    refs = call(['git','bundle','list-heads',bundle])
    if (commit + ' refs/heads/' + branch) not in refs.splitlines() or json_read(verification)['source_commit'] != commit:
        raise ValueError('Source checkout moved during private export')
    verified = subprocess.run(['git','bundle','verify',str(bundle)],cwd=ROOT,capture_output=True,check=True,text=True)
    (output/'source-bundle-verify.txt').write_text(verified.stdout+verified.stderr,encoding='utf-8')
    bundle.with_suffix('.bundle.sha256').write_text(file_hash(bundle)+'  '+bundle.name+'\n',encoding='ascii')
    delivery = {file.name:{'bytes':file.stat().st_size,'sha256':file_hash(file)}
                for file in sorted(output.iterdir()) if file.is_file()}
    save(output/'DELIVERY-SHA256.json',dict(source_commit=commit,scope=mode,files=delivery,
                                           independent_mac_replay='pending',formal_held_out_calls=0))
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scope',choices=('calibration','qualification','attempted'),required=True)
    parser.add_argument('--rscript',type=Path,required=True)
    parser.add_argument('--metadata',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--host-lock',type=Path)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    if sys.platform!='win32' or not os.environ.get('R_LIBS_USER'):
        raise ValueError('Use the observed native Windows/R environment')
    if args.check:
        print(json.dumps(receipt(args.rscript,args.scope),indent=2))
    else:
        if not all((args.metadata,args.output,args.host_lock)):
            parser.error('Export needs --metadata, --output and the native --host-lock')
        paths = [path.resolve() for path in (args.output,args.metadata)]
        if any(not path.is_relative_to(BASE.resolve()) for path in paths) or any(
                a.is_relative_to(b) for a,b in (paths,paths[::-1])):
            raise ValueError('Keep metadata and archive roots separate under the project output root')
        sys.path.insert(0,str(ROOT/'scripts/completion'))
        from formal_runtime import host_lease

        with host_lease(args.host_lock,'export closed prospective second-corner evidence'):
            print(export(args.rscript,*paths,args.scope))


if __name__=='__main__':
    main()
