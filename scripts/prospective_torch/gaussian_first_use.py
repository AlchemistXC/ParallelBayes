"""Cold Gaussian development/qualification worker with pre-trajectory decisions."""
import argparse
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
import torch

from gaussian_cost import DenseGaussian
from nuts_long import r_diagnostics, save, save_arrays, sha
from parallelbayes.torch_backend.sampling import sample, sync

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts/prospective_plan'))
from first_use_calibration import bounds
from first_use_policy import DISCARD, THRESHOLD, WINDOWS, decide
from gaussian_evidence import (GAUSSIAN_CALIBRATION_BUDGETS, GAUSSIAN_CALIBRATION_MODELS,
                               REPRESENTATIVE_GAUSSIAN, json_read, oracle, source_array)
from gaussian_qualification_plan import grouped_plan
from prepare_gaussian_budget_anchor import MODELS as ANCHOR_MODELS, assignments as anchor_assignments
from qualification_inventory import tasks


def clean(value):
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {key:clean(item) for key,item in value.items()}
    if isinstance(value, list):
        return [clean(item) for item in value]
    return value


def config(device, kernel, q0, draws, scale, window, max_iter=None):
    executor = 'sequential' if window is None else {'rwm':'online_picard','mala':'quasi_deer'}[kernel]
    return dict(device=device, kernel=kernel, initial=q0, chains=4, draws=draws, step_size=scale,
                executor=executor, window=window or 4, audit=False, on_failure='error',
                max_iter=max_iter or (draws if kernel == 'rwm' else 2048))


def run_probe(folder, manifest, output, model, initial, device, kernel, scale, micro, *, sampler=sample):
    tape = source_array(folder, manifest, 'probe.npz')
    rows = {}
    for window in (None,8,32):
        result = sampler(model, config(device,kernel,initial,64,scale,window), tape)
        tag = 'sequential' if window is None else str(window)
        diag = result['diagnostics']
        save_arrays(output/f'probe-{tag}.npz', accept=result['accept'],
                    path=result['unconstrained'] if result['status']=='completed' else result['failed_trajectory'])
        rows[tag] = dict(status=result['status'], sample_seconds=result['timing']['sample'],
                         total_seconds=result['timing']['total'], diagnostics=diag)
    if not micro:
        return rows
    for window in WINDOWS:
        # A single solver round at the fixed initial state measures its real forward/JVP/scan work.
        micro_tape = {name:value[:,:window] for name,value in tape.items()}
        result = sampler(model, config(device,kernel,initial,window,scale,window,1), micro_tape)
        rows[f'micro{window}'] = dict(status=result['status'], sample_seconds=result['timing']['sample'],
             total_seconds=result['timing']['total'], diagnostics=result['diagnostics'])
    return rows


def selection(folder, manifest, output, model, initial, device, kernel, scale, fitted, calibration, *,
              force=False, sampler=sample):
    retained = manifest['retained']
    if retained != fitted['retained']:
        raise ValueError('This calibration is scoped to one measured retained budget')
    cost = fitted['cost']
    seq_scale = cost['sequential_step_seconds']
    common = {key:cost[key] for key in ('shared_seconds','sequential_setup_seconds',
                         'delivery_fixed_seconds','delivery_per_step_seconds')}
    optim = 1 + (common['sequential_setup_seconds'] + (retained+DISCARD)*seq_scale) / max(
            common['shared_seconds'] + common['delivery_fixed_seconds'] + retained * common['delivery_per_step_seconds'],
            1e-12)
    before = time.perf_counter()
    rows, raw = {}, {}
    if force or optim > THRESHOLD:
        rows = run_probe(folder,manifest,output,model,initial,device,kernel,scale,micro=True,sampler=sampler)
        if rows['sequential']['status'] != 'completed':
            raise RuntimeError('Sequential short probe did not deliver')
        seq_scale = rows['sequential']['sample_seconds']/64
        anchors = []
        for window in (8,32):
            record = rows[str(window)]
            anchors.append(record['diagnostics']['confirmed']/(4*record['diagnostics']['iterations'])
                           if record['status']=='completed' else math.nan)
        if all(math.isfinite(x) and x>0 for x in anchors):
            for window in WINDOWS:
                ratio = (math.log2(window)-3)/2
                progress = min(window, max(.001, math.exp((1-ratio)*math.log(anchors[0])+ratio*math.log(anchors[1]))))
                estimate = rows[f'micro{window}']
                if estimate['diagnostics']['iterations']==1 and estimate['diagnostics']['status']!=2:
                    raw[window] = dict(setup_seconds=cost['parallel_setup_seconds'],progress_per_round=progress,
                                       round_seconds=estimate['sample_seconds'],simultaneous_lower=0.)
    probe_seconds = time.perf_counter()-before if rows else 0.
    request = dict(retained=retained, sequential_step_seconds=seq_scale, **common,
                   probe_seconds=probe_seconds, candidates=raw, optimistic_upper=None if force else optim)
    preliminary = decide(**request)
    predictions = {row['window']:row['predicted_speedup'] for row in preliminary['windows']
                   if 'predicted_speedup' in row}
    if calibration is not None:
        if calibration['model_sha256'] != fitted['sha256']:
            raise ValueError('Calibration and fitted model identity differ')
        if set(predictions) == set(WINDOWS):
            lower = bounds(predictions, calibration, input_sha256=manifest['files']['tape.npz'])
            for window, value in lower.items():
                raw[window]['simultaneous_lower'] = value
    result = decide(**request)
    return dict(selection=result, inputs=request, probes=rows, predictions=predictions,
                calibration_available=calibration is not None, calibration_probe_forced=force,
                descriptive_optimistic_speedup=optim,
                scope=f'Measured workload; one {retained}-step budget', model=manifest['model'])


def fitted_inputs(args, manifest):
    if not args.fitted or (args.arm=='first_use' and not args.calibration):
        raise ValueError('The probe needs a fitted model and first use also needs measured calibration')
    fitted = json_read(args.fitted)
    fitted['sha256'] = sha(args.fitted)
    expected = (manifest['model'], args.device, args.kernel, manifest['retained'])
    if (fitted.get('model', REPRESENTATIVE_GAUSSIAN), fitted['device'], fitted['kernel'],
            fitted['retained']) != expected:
        raise ValueError('Fitted model does not match target cost, device, kernel or budget')
    calibrated = json_read(args.calibration) if args.calibration else None
    if calibrated is not None and (
            (calibrated['model'], calibrated['device'], calibrated['kernel'], calibrated['retained']) != expected
            or calibrated['real_windows_calls'] is not True
            or calibrated['model_sha256'] != fitted['sha256']):
        raise ValueError('Measured calibration does not match the requested workflow')
    return fitted, calibrated


def check_qualification_task(args, manifest):
    scope = manifest['scope']
    if scope=='gaussian_budget_anchor':
        model = manifest['model']
        if (model not in ANCHOR_MODELS or manifest['retained']!=4096 or args.preprobe_window
                or args.qualification_task not in manifest['task_ids']
                or not any((row['task_id'],row['device'],row['kernel'],row['arm'])==
                           (args.qualification_task,args.device,args.kernel,args.arm)
                           for row in anchor_assignments(model))):
            raise ValueError('Auxiliary task differs from the sealed 4096-step assignment')
        return
    if scope not in ('gaussian_qualification_corner_two','gaussian_qualification'):
        raise ValueError('A qualification task ID requires a bounded qualification input')
    if args.preprobe_window or args.arm=='probe_only' or args.qualification_task not in manifest['task_ids']:
        raise ValueError('Qualification task differs from the sealed input assignment')
    task = next((row for row in tasks() if row['task_id']==args.qualification_task),None)
    if task is None or task['stage'] not in ('gaussian_corners','gaussian_intermediate') or (
            task['model'],task['steps'],task['replicate'],task['device'],task['kernel'],task['arm']
            ) != (manifest['model'],manifest['retained'],
                  manifest['replicate'],args.device,args.kernel,args.arm):
        raise ValueError('Qualification task differs from the prespecified conditions')
    if scope=='gaussian_qualification_corner_two':
        if (manifest['model']!='gaussian_d8_m65536' or manifest['retained']!=1024
                or manifest['replicate'] not in (1,2)):
            raise ValueError('Second corner task uses the wrong cost or budget')
        return
    block = next((batch for batch in grouped_plan() if batch['batch']==manifest['batch']),None)
    if (block is None or block['batch']<3 or block['stage']!=task['stage']
            or not any(group['task_ids']==manifest['task_ids'] for group in block['inputs'])):
        raise ValueError('Qualification assignment differs from the prespecified Gaussian block')


def arguments(description):
    p = argparse.ArgumentParser(description=description)
    p.add_argument('inputs', type=Path); p.add_argument('output', type=Path)
    p.add_argument('--device', choices=('cpu','cuda'), required=True)
    p.add_argument('--kernel', choices=('rwm','mala'), required=True)
    p.add_argument('--arm', choices=('sequential','w4','w8','w16','w32','w64','first_use','short_race','probe_only'), required=True)
    p.add_argument('--rscript', type=Path, required=True)
    p.add_argument('--fitted', type=Path)
    p.add_argument('--calibration', type=Path)
    p.add_argument('--preprobe-window', action='store_true')
    p.add_argument('--qualification-task')
    return p.parse_args()


def verify_policy(args, manifest, calibration_scope):
    force = args.arm=='probe_only' or args.preprobe_window
    if force and manifest['scope']!=calibration_scope:
        raise ValueError('Forced counterfactual probes are available only in calibration')
    return fitted_inputs(args,manifest) if (args.arm=='first_use' or force) else None


def configure_device(device):
    if device=='cuda' and (not torch.cuda.is_available() or 'RTX 5080' not in torch.cuda.get_device_name(0)):
        raise RuntimeError('Missing native RTX 5080')
    torch.set_num_threads(1)


def gaussian_delivery(values, names, directory, rscript):
    return r_diagnostics(values.transpose(1,0,2),names,directory,rscript)


def main():
    entered = time.perf_counter()
    args = arguments(__doc__)
    manifest = json_read(args.inputs/'manifest.json')
    model_id = manifest['model']
    scopes = ('gaussian_fit','gaussian_calibration')
    if model_id == REPRESENTATIVE_GAUSSIAN and manifest['retained']==1024:
        scopes += ('gaussian_rehearsal','gaussian_first_block')
    if args.qualification_task:
        check_qualification_task(args, manifest)
        scopes += ('gaussian_qualification_corner_two','gaussian_qualification','gaussian_budget_anchor')
    if (manifest['scope'] not in scopes or manifest['retained'] not in GAUSSIAN_CALIBRATION_BUDGETS.get(model_id,())
            or manifest['discard'] != DISCARD
            or manifest['fixed_steps'] != {'rwm':.01,'mala':.001}):
        raise ValueError('The input scope, Gaussian cost or fixed kernel controls are not authorized here')
    policy = verify_policy(args,manifest,'gaussian_calibration')
    configure_device(args.device)
    args.output.mkdir()
    arrays = source_array(args.inputs,manifest,'target.npz')
    initial = arrays['initial']
    dimension, rows = GAUSSIAN_CALIBRATION_MODELS[model_id]
    if arrays['design'].shape != (rows, dimension) or initial.shape != (4, dimension):
        raise ValueError('Actual target shape does not match its declared Gaussian cost')
    dense = DenseGaussian(arrays['design'],arrays['response'],args.device)
    model = oracle(arrays)
    model.log_density, model.backend, model.device = dense.log_density,'torch',dense.device
    model.constrain_device = lambda q:q
    model.spec = dict(kind='prospective_dense_gaussian',coordinate_id='native-gaussian-v1')
    model.names = [f'q{i}' for i in range(dimension)]
    run_workflow(args,manifest,model,initial,entered,policy,gaussian_delivery)


def run_workflow(args, manifest, model, initial, entered, policy, deliver, *, sampler=sample):
    sync(model.device)
    setup_seconds = time.perf_counter()-entered
    retained = manifest['retained']
    scale = manifest['fixed_steps'][args.kernel]
    decision = {}
    window = int(args.arm[1:]) if args.arm.startswith('w') else None
    if policy is not None:
        fitted, calibrated = policy
        force = args.arm=='probe_only' or args.preprobe_window
        decision = selection(args.inputs,manifest,args.output,model,initial,args.device,args.kernel,scale,
                             fitted,calibrated,force=force,sampler=sampler)
        decision['fit_sha256'] = fitted['sha256']
        decision['calibration_sha256'] = sha(args.calibration) if args.calibration else None
        if args.arm=='first_use':
            choice = decision['selection']['choice']
            window = choice if type(choice) is int else None
    elif args.arm=='short_race':
        rows = run_probe(args.inputs,manifest,args.output,model,initial,args.device,args.kernel,scale,micro=False,
                         sampler=sampler)
        eligible = [key for key,row in rows.items() if row['status']=='completed']
        choice = min(eligible,key=lambda x:rows[x]['sample_seconds']) if eligible else 'sequential'
        window = None if choice=='sequential' else int(choice)
        decision = dict(rule='fastest valid synchronized 64-step sample among sequential/W8/W32',probes=rows,choice=choice)
    # The controller does not launch a paired baseline until this file is committed.
    decision.update(arm=args.arm, selected_window=window,input_manifest_sha256=sha(args.inputs/'manifest.json'))
    save(args.output/'decision-before-tape.json',clean(decision))
    if args.arm=='probe_only':
        return
    tape = source_array(args.inputs,manifest,'tape.npz')
    settings = config(args.device,args.kernel,initial,DISCARD+retained,scale,window)
    if args.arm in ('first_use','short_race') or args.preprobe_window:
        settings['on_failure'] = 'sequential'
    output = sampler(model,settings,tape)
    passed = output['status']=='completed'
    path = output['unconstrained'] if passed else output['failed_trajectory']
    save_arrays(args.output/'path.npz',path=path,accept=output['accept'])
    if output['primary_failed_trajectory'] is not None:
        save_arrays(args.output/'primary-failed.npz',path=output['primary_failed_trajectory'],accept=output['primary_accept'])
    delivery = None
    before = time.perf_counter()
    if passed:
        delivery = deliver(path[:,DISCARD:],model.names,args.output/'r-diagnostics',args.rscript)
    sync(model.device)
    result = dict(status=output['status'],stopping_reason=output['stopping_reason'],effective_window=window,
                  fallback=output['fallback'],diagnostics=output['diagnostics'],primary=output['primary_diagnostics'],
                  timing=output['timing'],memory=output['memory'],delivery=delivery,input_setup_seconds=setup_seconds,
                  save_and_diagnostics_seconds=time.perf_counter()-before,
                  path_sha256=sha(args.output/'path.npz'),tape_sha256=output['tape_sha256'],
                  decision_sha256=sha(args.output/'decision-before-tape.json'),
                  input_manifest_sha256=sha(args.inputs/'manifest.json'))
    save(args.output/'result.json',clean(result))
    if not passed:
        raise SystemExit('Executor output quarantined')


if __name__=='__main__':
    main()
