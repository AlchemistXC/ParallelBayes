"""Run all 24 prespecified auxiliary profiler configurations in owned native jobs."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from audit_qualification import file_hash
from gaussian_evidence import json_read
from prepare_profiler_qualification import ROOT_KEYS, bind
from windows_gaussian_campaign import Campaign, ROOT, WINDOWS_SCRIPTS, git_identity, job_closed, wait_for_controller
from windows_longest_campaign import closed_batches
from nuts_long import save


def delivered_sources(args):
    third = args.gaussian_third
    for name in ('qualification-owned', 'independent-replay-owned'):
        job_closed(third / name)
    from qualification_batches import batches
    from run_gaussian_qualification import previous_binding

    third_proof = previous_binding(args.gaussian_third_results, third/'replay.json', batches()[2])
    later = [*closed_batches(args.gaussian_main,(6,)), *closed_batches(args.ode_main,(17,19))]
    return dict(gaussian_third=third_proof, other_replay_sha256=[file_hash(replay) for _,replay in later])


def native_status(owner):
    sys.path.insert(0,str(WINDOWS_SCRIPTS))
    from job_objects import observe_named_job

    outcome = json_read(owner/'finished.json')
    name_file = owner/'job-intent.json'
    if not name_file.exists():
        if outcome['error'] is None or outcome['job_final'] is not None:
            raise ValueError('No native job recorded and no classified ownership failure')
        return dict(job_created=False, owner_receipt_sha256=file_hash(owner/'finished.json'),
                    error=outcome['error'], child_exit_code=outcome['exit_code'])
    name = json_read(name_file)['name']
    observed = observe_named_job(name)
    if ((observed['state']!='absent' and observed['active_processes'] != 0)
            or outcome['job_final'] is None or outcome['job_final']['active_processes'] != 0):
        raise ValueError('The original profiler job still has or may have active descendants')
    for path,digest in outcome['logs'].items():
        if path not in ('stdout.log','stderr.log') or file_hash(owner/path)!=digest:
            raise ValueError('Native profiler job logs changed')
    return dict(job_created=True, job_name=name, owner_receipt_sha256=file_hash(owner/'finished.json'),
                error=outcome['error'], child_exit_code=outcome['exit_code'])


def artifacts(attempt):
    return {item.relative_to(attempt).as_posix():file_hash(item) for item in sorted(attempt.rglob('*'))
            if item.is_file() and item!=attempt/'terminal.json'}


def run_call(args,row,roots,commit):
    attempt = args.output/row['call_id']
    owner = attempt/'owned'
    command = [str(args.profile_python),'-B','scripts/prospective_torch/profile_qualification_worker.py',
               '--plan',str(args.plan),'--inputs',str(roots[row['source_group']]),'--output',str(attempt/'work'),
               '--owned-command',str(owner),'--rscript',str(args.rscript),'--call-id',row['call_id']]
    terminal = attempt/'terminal.json'
    if attempt.exists():
        prior = json_read(terminal)
        if (prior['command']!=command or prior['source_commit']!=commit
                or prior['native']!=native_status(owner) or prior['files']!=artifacts(attempt)):
            raise ValueError('Existing original profile attempt or native job evidence changed')
        return prior
    if git_identity()!=commit or shutil.disk_usage(args.output).free<4*1024**3:
        raise ValueError('Source or free disk guard failed before profiling')
    attempt.mkdir()
    run = [sys.executable,'-B',str(WINDOWS_SCRIPTS/'run_owned_command.py'),'--cwd',str(ROOT),
           '--host-lock',str(args.host_lock),'--output',str(owner),'--',*command]
    started = time.time_ns()
    save(attempt/'intent.json',dict(command=run,source_commit=commit,started_ns=started,
                                   call_id=row['call_id'],formal_held_out_calls=0))
    before = time.perf_counter()
    with (attempt/'stdout.log').open('xb') as stdout,(attempt/'stderr.log').open('xb') as stderr:
        processor = subprocess.run(run,cwd=ROOT,stdout=stdout,stderr=stderr,check=False)
    wall = time.perf_counter()-before
    status = native_status(owner)
    outcome = dict(command=command,source_commit=commit,outer_exit_code=processor.returncode,
                   wall_seconds=wall,finished_ns=time.time_ns(),native=status,files=artifacts(attempt))
    save(terminal,outcome)
    return outcome


def run(args, plan, roots, commit):
    guards = [wait_for_controller(json_read(path)) for path in args.wait]
    predecessors = args.output/'predecessors.json'
    if not predecessors.exists():
        save(predecessors,guards)
    expected = delivered_sources(args)
    gate = args.output/'qualification-sources.json'
    if gate.exists():
        if json_read(gate)!=expected:
            raise ValueError('Prior qualification sources changed during profile recovery')
    else:
        save(gate,expected)
    for row in plan['calls']:
        outcome = run_call(args,row,roots,commit)
        if not outcome['native']['job_created']:
            raise RuntimeError('Cannot establish exclusive native ownership for profiling')
        print(f"Profiler {row['call_id']}: native exit {outcome['outer_exit_code']}",flush=True)
    filenames = ['scripts/prospective_plan/audit_profiler_qualification.py',args.output,args.plan,
                 args.output/'independent-replay.json']
    for key,path in roots.items():
        filenames.extend((f'--{key}',path))
    Campaign(args,commit).stage(args.output/'independent-replay-owner',filenames)


def compiler_runtime(python, expected):
    snippet = ('import json,sys,torch,triton; print(json.dumps(dict(python=sys.executable,prefix=sys.prefix,'
               'torch=torch.__version__,torch_file=torch.__file__,triton=triton.__version__,triton_file=triton.__file__)))')
    env = dict(os.environ)
    env.pop('PYTHONPATH',None)
    env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',PYTHONUTF8='1')
    runtime = json.loads(subprocess.check_output([str(python),'-B','-c',snippet],cwd=ROOT,env=env))
    if runtime!=json_read(expected):
        raise ValueError('The known native compiler environment or torch binary import changed')
    return dict(runtime=runtime,receipt_sha256=file_hash(expected))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (*ROOT_KEYS,'plan','output','profile-python','rscript','host-lock','gaussian-third',
                 'gaussian-third-results','gaussian-main','ode-main','compiler-runtime'):
        parser.add_argument(f'--{name}',type=Path,required=True)
    parser.add_argument('--wait',action='append',type=Path,required=True)
    parser.add_argument('--resume',action='store_true')
    args = parser.parse_args()
    if sys.platform!='win32' or not os.environ.get('R_LIBS_USER') or not args.profile_python.is_file():
        raise ValueError('Only the verified native Windows profiler environment is supported')
    roots = {key:getattr(args,key) for key in ROOT_KEYS}
    plan = json_read(args.plan)
    if plan!=bind(roots):
        raise ValueError('The actual profiling inputs or prespecified assignments changed')
    commit = git_identity()
    compiler = compiler_runtime(args.profile_python,args.compiler_runtime)
    intent = dict(source_commit=commit,source=str(ROOT),python=sys.executable,r_library=os.environ['R_LIBS_USER'],
                  arguments={key:str(value) for key,value in vars(args).items() if key!='resume'},
                  plan_sha256=file_hash(args.plan),planned=24,formal_held_out_calls=0,compiler=compiler)
    receipt = args.output/'intent.json'
    if args.output.exists():
        if not args.resume or json_read(receipt)!=intent:
            raise ValueError('Existing profiler campaign requires an identical explicit resume')
    else:
        if args.resume:
            raise ValueError('No original profiler campaign exists')
        args.output.mkdir()
        save(receipt,intent)
    sys.path.insert(0,str(ROOT/'scripts/completion'))
    from formal_runtime import host_lease

    with host_lease(args.output/'controller.lock','prospective profiler qualification controller'):
        run(args,plan,roots,commit)


if __name__=='__main__':
    main()
