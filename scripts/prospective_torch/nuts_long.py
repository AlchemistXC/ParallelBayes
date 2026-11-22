"""Four owned single-chain Pyro workers and joint R delivery for synthetic proxies."""
import argparse
from hashlib import file_digest
import json
import multiprocessing as mp
import os
from pathlib import Path
import random
import subprocess
import time
import traceback

import numpy as np
from scipy.special import expit

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def save(path, value):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def save_arrays(destination, **arrays):
    with destination.open('xb') as stream:
        np.savez(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())


def inputs(rep):
    rng = np.random.default_rng(np.random.SeedSequence([20261122, 109817, rep]))
    trials = rng.integers(5, 25, size=128)
    successes = rng.binomial(trials, expit(-.2 + .9 * rng.normal(size=128)))
    return dict(trials=trials, successes=successes, initial=rng.normal(0, .02, (4, 130)))


def worker(source, folder, chain, seed, warmup, retained, model='logistic'):
    import pyro
    import torch
    from pyro.infer.mcmc import MCMC, NUTS
    from logistic import HierarchicalLogistic

    folder.mkdir()
    try:
        if pyro.__version__ != '1.9.2':
            raise RuntimeError('Tree instrumentation is bound to Pyro 1.9.2')
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        pyro.set_rng_seed(seed)
        kind, keys, pos, has_gauss, gauss = np.random.get_state()
        save(folder/'rng.json', dict(seed=seed, python=random.getstate(), numpy_kind=kind))
        save_arrays(folder/'rng.npz', torch=torch.get_rng_state().numpy(), numpy_keys=keys,
                    numpy_pos=pos, numpy_has_gauss=has_gauss, numpy_gauss=gauss)
        with np.load(source, allow_pickle=False) as data:
            if model == 'logistic':
                target = HierarchicalLogistic(data['trials'], data['successes'], 'cpu')
            else:
                from ode_nuts_target import OdeNutsTarget
                target = OdeNutsTarget(data['observations'],data['center'],folder/'ode-retries.jsonl')
            initial = torch.tensor(data['initial'][chain], dtype=torch.float64)
        evaluations = 0

        def potential(params):
            nonlocal evaluations
            evaluations += 1
            return -target.log_density(params['q'])

        class ObservedNUTS(NUTS):
            def sample(self, params):
                self.attempted_depth = 0
                before = evaluations
                result = super().sample(params)
                self.integration_gradients = evaluations - before
                return result

            def _build_tree(self, z, r, z_grads, log_slice, direction, tree_depth, energy_current):
                self.attempted_depth = max(self.attempted_depth, tree_depth + 1)
                return super()._build_tree(z, r, z_grads, log_slice, direction, tree_depth, energy_current)

        class NoLegacyDiagnostics(MCMC):
            def diagnostics(self, *args, **kwargs):
                raise RuntimeError('Legacy aggregate diagnostics are disabled')

        values, depths, gradients, functions = [], [], [], []
        started = time.perf_counter()
        phase_seconds = {}

        def hook(kernel, params, stage, index):
            # Pyro's single-chain hook reports Warmup/Sample and phase-local indices.
            phase = stage.lower()
            budget = {'warmup':warmup, 'sample':retained}[phase]
            values.append(params['q'].detach().numpy().copy())
            depths.append(kernel.attempted_depth)
            gradients.append(kernel.integration_gradients)
            if model=='ode':
                functions.append(target.functions(params['q']))
            if len(values) == 128 or index + 1 == budget:
                extra = {'functions':np.stack(functions)} if functions else {}
                save_arrays(folder/f'{phase}-{index+1:05d}.npz', values=np.stack(values),
                            attempted_depth=np.asarray(depths), gradient_evaluations=np.asarray(gradients),**extra)
                values.clear(); depths.clear(); gradients.clear(); functions.clear()
            if index + 1 == budget:
                phase_seconds[phase] = time.perf_counter() - started - sum(phase_seconds.values())
                if phase == 'warmup':
                    diagonal = kernel.inverse_mass_matrix[('q',)].detach().numpy()
                    if diagonal.shape != (len(initial),):
                        raise ValueError('Expected a diagonal inverse mass')
                    save_arrays(folder/'adaptation.npz', inverse_mass=diagonal, step_size=kernel.step_size,
                                warmup_final=params['q'].detach().numpy())

        kernel = ObservedNUTS(potential_fn=potential, full_mass=False, max_tree_depth=8,
                              step_size=1. if model=='logistic' else .002,
                              target_accept_prob=.8, jit_compile=False)
        execution = NoLegacyDiagnostics(kernel, num_samples=retained, warmup_steps=warmup, num_chains=1,
                                        initial_params={'q':initial}, hook_fn=hook, disable_progbar=True)
        execution.run()
        draws = execution.get_samples()['q'].detach().numpy()
        chunks = [path for path in sorted(folder.glob('sample-*.npz'))]
        with_arrays = []
        for path in chunks:
            with np.load(path, allow_pickle=False) as block:
                with_arrays.append(block['values'])
        if draws.shape != (retained, len(initial)) or not np.isfinite(draws).all() or not np.array_equal(draws, np.vstack(with_arrays)):
            raise ValueError('Incomplete, nonfinite or inconsistent saved chain')
        captured = execution._diagnostics
        if len(captured) != 1 or 'divergences' not in captured[0]:
            raise ValueError('Pyro per-chain kernel diagnostics are unavailable')
        with (folder/'draws.npy').open('xb') as stream:
            np.save(stream, draws, allow_pickle=False)
        files = {path.name:sha(path) for path in folder.iterdir() if path.is_file()}
        save(folder/'result.json', dict(status='completed', chain=chain, pid=os.getpid(),
             files=files, total_potential_evaluations=evaluations, phases_seconds=phase_seconds,
             kernel_diagnostics=captured[0], legacy_mcmc_diagnostics_called=False,
             ode_solver_counts=dict(target.counts) if model=='ode' else None,
             attempted_depth_scope='deepest subtree attempted plus one, not a convergence decision'))
    except BaseException:
        (folder/'failed.log').write_text(traceback.format_exc(), encoding='utf-8')
        raise


def diagnostics(draws, directory, rscript):
    q = np.stack(draws, axis=1)
    scale = np.exp(q[...,1])
    probability = expit(q[..., :1] + scale[...,None]*q[...,2:]).mean(axis=-1)
    values = np.concatenate((q, scale[...,None], probability[...,None]), axis=-1)
    names = ['mu', 'log_tau', *(f'z_{i+1}' for i in range(128)), 'tau', 'mean_group_probability']
    return r_diagnostics(values, names, directory, rscript)


def r_diagnostics(values, names, directory, rscript):
    directory.mkdir()
    path = directory/'draws.f64'
    with path.open('xb') as stream:
        stream.write(np.asarray(values, dtype='<f8').tobytes(order='F'))
    save(directory/'transport.json', dict(scope='synthetic prospective development',
         independent_unit='one four-chain input', fits=[dict(id='joint', input=path.name,
             shape=list(values.shape), names=names)]))
    with (directory/'stdout.log').open('xb') as out, (directory/'stderr.log').open('xb') as err:
        result = subprocess.run([str(rscript), '--vanilla', str(ROOT/'scripts/completion/posterior_diagnostics.R'),
                                 str(directory)], stdout=out, stderr=err, check=False)
    if result.returncode or sha(path) != sha(path.with_suffix('.f64.roundtrip')):
        raise RuntimeError('Joint R diagnostic delivery or byte roundtrip failed')
    diagnostics_path = directory/'posterior.json'
    metrics = json.loads(diagnostics_path.read_text(encoding='utf-8'))['results']['joint']
    if [row['variable'] for row in metrics] != names:
        raise RuntimeError('Joint R diagnostic variables differ')
    return dict(variables=len(metrics), r_exit=result.returncode, roundtrip_sha256=sha(path),
                diagnostics_sha256=sha(diagnostics_path),
                undefined_rhat=[row['variable'] for row in metrics if row['rhat'] is None])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--replicate', type=int, required=True, choices=(1,2,3))
    parser.add_argument('--rscript', type=Path, required=True)
    parser.add_argument('--interface-smoke', action='store_true')
    parser.add_argument('--model', choices=('logistic','ode'), default='logistic')
    parser.add_argument('--ode-validation', type=Path)
    parser.add_argument('--retry-from', type=Path,
                        help='Replay a preserved interrupted long input from the beginning')
    args = parser.parse_args()
    if os.name != 'nt':
        raise RuntimeError('Run the four-chain execution inside a native Windows Job')
    warmup, retained = (32,24) if args.interface_smoke else (1024,4096)
    solver_gate = None
    if args.model=='ode':
        if args.ode_validation is None:
            raise ValueError('CPU ODE numerical validation must pass first')
        proof = json.loads(args.ode_validation.read_text(encoding='utf-8'))
        if (proof.get('passed') is not True or proof.get('device')!='cpu'
                or proof['solver_sha256']!=sha(Path(__file__).with_name('ode_retry_cpu.py'))):
            raise ValueError('ODE qualification has the wrong outcome, device or solver identity')
        solver_gate = sha(args.ode_validation)
    use = [20261122,448917,args.replicate,int(args.interface_smoke)]
    if args.model=='ode':
        use.append(5080)
    seeds = np.random.SeedSequence(use).generate_state(4).tolist()
    intent = dict(replicate=args.replicate,
         seeds=seeds, warmup=warmup, retained=retained, target_accept=.8, max_tree_depth=8,
         dense_mass=False, model=args.model, ode_validation_sha256=solver_gate,
         scope='synthetic NUTS proxy', technical_smoke=args.interface_smoke)
    replay = None
    if args.retry_from:
        original = args.retry_from.resolve(strict=True)
        destination = args.output.resolve()
        if (args.interface_smoke or destination.parent != original.parent
                or destination.name != original.name+'-attempt-02'):
            raise ValueError('Retry requires a new sibling attempt-02 for the original long call')
        recovery_path = destination.parent/(destination.name+'-recovery.json')
        recovery = json.loads(recovery_path.read_text(encoding='utf-8-sig'))
        original_intent = original/'intent.json'
        prior = json.loads(original_intent.read_text(encoding='utf-8'))
        for key,value in intent.items():
            if prior.get(key) != value:
                raise ValueError(f'Interrupted attempt has different configuration: {key}')
        if (recovery.get('old_job_state') != 'absent' or recovery.get('classification') != 'infrastructure_interruption'
                or recovery.get('original_intent_sha256') != sha(original_intent)
                or recovery.get('original_input_sha256') != prior['input_sha256']
                or (original/'receipt.json').exists() or (original/'exits.json').exists()
                or any(original.glob('chain-*/failed.log'))):
            raise ValueError('No reconciled interruption eligible for replay')
        replay = (original/'inputs.npz').read_bytes()
        from hashlib import sha256
        if sha256(replay).hexdigest() != prior['input_sha256']:
            raise ValueError('Preserved original input checksum differs')
        intent['retry'] = dict(attempt=2, prior_sibling=original.name,
                               prior_intent_sha256=sha(original_intent),
                               recovery_sha256=sha(recovery_path))
    args.output.mkdir()
    source = args.output/'inputs.npz'
    if replay is not None:
        with source.open('xb') as stream:
            stream.write(replay)
            stream.flush()
            os.fsync(stream.fileno())
    elif args.model=='ode':
        from validate_ode_retry import fixture
        center,observations,initial = fixture(args.replicate)
        save_arrays(source,center=center,observations=observations,initial=initial)
    else:
        save_arrays(source, **inputs(args.replicate))
    save(args.output/'intent.json',dict(input_sha256=sha(source),**intent))
    started = time.perf_counter()
    ctx = mp.get_context('spawn')
    workers = [ctx.Process(target=worker, args=(source,args.output/f'chain-{i}',i,seed,warmup,retained,args.model))
               for i,seed in enumerate(seeds)]
    for process in workers:
        process.start()
    save(args.output/'spawn.json', dict(pids=[process.pid for process in workers]))
    for process in workers:
        process.join()
    exits = [process.exitcode for process in workers]
    save(args.output/'exits.json', dict(exit_codes=exits))
    if any(exits):
        raise RuntimeError('One or more NUTS workers failed; retain all chain folders')
    folders = [args.output/f'chain-{i}' for i in range(4)]
    draws = [np.load(folder/'draws.npy',allow_pickle=False) for folder in folders]
    if args.model=='logistic':
        r = diagnostics(draws,args.output/'r-diagnostics',args.rscript)
    else:
        combined = []
        for folder,draw in zip(folders,draws,strict=True):
            functions = []
            for path in sorted(folder.glob('sample-*.npz')):
                with np.load(path,allow_pickle=False) as chunk:
                    functions.append(chunk['functions'])
            combined.append(np.column_stack((draw,np.vstack(functions))))
        names = ['log_alpha','log_beta','log_gamma','log_delta','log_hare0','log_lynx0',
                 'log_sigma_hare','log_sigma_lynx','alpha','hare_t20']
        r = r_diagnostics(np.stack(combined,axis=1),names,args.output/'r-diagnostics',args.rscript)
    save(args.output/'receipt.json', dict(status='completed', prepared_input_sha256=sha(source),
         workers=[json.loads((folder/'result.json').read_text(encoding='utf-8')) for folder in folders],
         r=r, warmup=warmup, retained=retained, seconds=time.perf_counter()-started,
         scope='synthetic proxy only', model=args.model, technical_smoke=args.interface_smoke))


if __name__ == '__main__':
    main()
