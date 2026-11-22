"""Execute one frozen 16,384-step synthetic qualification assignment."""

from functools import partial
import itertools
import time

from gaussian_first_use import arguments, configure_device, gaussian_delivery, run_workflow
from gaussian_cost import DenseGaussian
from gaussian_evidence import json_read, oracle, source_array
from gaussian_qualification_plan import SHAPES
from nuts_long import sha
from ode_proxy_first_use import AuditedMaps, BoundedRefinement, WaveJournal, deliver, run_native
from ode_proxy_replay import reference
from project_longest_policy import MODELS, RETAINED
from qualification_inventory import tasks


def assigned(args, manifest):
    rows = [row for row in tasks() if row['task_id'] == args.qualification_task and row['stage'] == 'longest']
    if (len(rows) != 1 or args.preprobe_window or args.arm not in ('sequential','first_use')
            or manifest['retained'] != RETAINED or manifest['model'] not in MODELS
            or args.qualification_task not in manifest['task_ids']):
        raise ValueError('Expected a prespecified synthetic longest-chain assignment')
    planned = rows[0]
    if ((planned['model'],planned['steps'],planned['replicate'],planned['device'],planned['kernel'],planned['arm'])
            != (manifest['model'],manifest['retained'],manifest['replicate'],args.device,args.kernel,args.arm)):
        raise ValueError('Saved longest-chain assignment does not match the requested worker')
    scope = 'ode_proxy_qualification' if manifest['model'] == 'ode_fast' else 'gaussian_qualification'
    if manifest['scope'] != scope:
        raise ValueError('Input is outside the frozen longest qualification namespace')


def policy(args, manifest):
    if args.arm == 'sequential':
        if args.calibration or args.fitted:
            raise ValueError('The direct baseline does not use a projected policy')
        return None
    fitted, risk = json_read(args.fitted), json_read(args.calibration)
    fitted['sha256'] = sha(args.fitted)
    expected = manifest['model'], args.device, args.kernel, RETAINED
    for row in (fitted, risk):
        if tuple(row[name] for name in ('model','device','kernel','retained')) != expected:
            raise ValueError('Longest projected policy has a different calculation identity')
    if (risk['model_sha256'] != fitted['sha256'] or risk['real_windows_calls'] is not False
            or risk['threshold_infinite'] is not True or risk['nominal_marginal_coverage'] is not None):
        raise ValueError('Longest projected policy may not claim unvalidated coverage')
    return fitted, risk


def main():
    entered = time.perf_counter()
    args = arguments(__doc__)
    manifest = json_read(args.inputs / 'manifest.json')
    assigned(args, manifest)
    prediction = policy(args, manifest)
    configure_device(args.device)
    args.output.mkdir()
    target = source_array(args.inputs, manifest, 'target.npz')
    initial = target['initial']
    model_id = manifest['model']
    if model_id in SHAPES:
        dimension, rows = SHAPES[model_id]
        if target['design'].shape != (rows, dimension) or initial.shape != (4, dimension):
            raise ValueError('Wrong longest Gaussian frame')
        dense = DenseGaussian(target['design'], target['response'], args.device)
        model = oracle(target)
        model.log_density, model.backend, model.device = dense.log_density, 'torch', dense.device
        model.constrain_device = lambda q: q
        model.spec = dict(kind='prospective_dense_gaussian',coordinate_id='native-gaussian-v1')
        model.names = [f'q{i}' for i in range(dimension)]
        run_workflow(args, manifest, model, initial, entered, prediction, gaussian_delivery)
    else:
        solver = BoundedRefinement(target['observations'], target['center'], args.device)
        maps = AuditedMaps(solver, args.kernel, manifest['fixed_steps'][args.kernel])
        model = reference(target)
        model.backend, model.device = 'torch', solver.device
        model.constrain_device = lambda q: q
        with (args.output/'ode-solve-waves.jsonl').open('x', encoding='utf-8', newline='\n') as out:
            journal = solver.evidence = WaveJournal(out)
            sampler = partial(run_native, maps=maps, journal=journal, call_numbers=itertools.count(1))
            run_workflow(args, manifest, model, initial, entered, prediction, partial(deliver, solver=solver), sampler=sampler)


if __name__=='__main__':
    main()
