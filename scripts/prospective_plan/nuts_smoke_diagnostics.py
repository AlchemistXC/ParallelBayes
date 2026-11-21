"""Convert four saved synthetic Pyro chains to the shared R/posterior format."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import time

import numpy as np
from scipy.special import expit

from audit_qualification import file_hash

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('smoke', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--rscript', type=Path, required=True)
    args = parser.parse_args()
    summary = json.loads((args.smoke / 'summary.json').read_text(encoding='utf-8'))
    rows = summary['results']
    if summary['status'] != 'completed' or [r['chain'] for r in rows] != list(range(4)):
        raise ValueError('Need all four completed synthetic chains')
    if len({r['pid'] for r in rows}) != 4 or any(r['legacy_mcmc_diagnostics_called'] for r in rows):
        raise ValueError('Four distinct worker processes and no legacy diagnostics required')
    if file_hash(args.smoke / 'inputs.npz') != summary['inputs_sha256']:
        raise ValueError('Synthetic input file checksum differs')
    arrays = []
    for row in rows:
        chain = args.smoke / f"chain-{row['chain']}"
        if (file_hash(chain / 'draws.npy') != row['draws_sha256'] or
                file_hash(chain / 'rng.npz') != row['initial_rng_sha256']):
            raise ValueError('Synthetic chain checksum differs')
        values = np.load(chain / 'draws.npy', allow_pickle=False)
        if values.shape != (1, 24, 130) or values.dtype != np.float64 or not np.isfinite(values).all():
            raise ValueError('Invalid synthetic chain array')
        arrays.append(values[0])
    q = np.stack(arrays, axis=1)
    scale = np.exp(q[..., 1])
    probability = expit(q[..., :1] + scale[..., None] * q[..., 2:]).mean(axis=-1)
    values = np.concatenate((q, scale[..., None], probability[..., None]), axis=-1)
    names = ['mu', 'log_tau', *(f'z_{i + 1}' for i in range(128)), 'tau', 'mean_group_probability']
    args.output.mkdir()
    binary = args.output / 'draws.f64'
    with binary.open('xb') as stream:
        stream.write(np.asarray(values, dtype='<f8').tobytes(order='F'))
    manifest = dict(scope='synthetic Windows Pyro smoke only', independent_unit='one four-chain technical call',
                    fits=[dict(id='nuts-smoke', shape=list(values.shape), names=names, input=binary.name)])
    (args.output / 'transport.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    command = [str(args.rscript), '--vanilla', str(ROOT / 'scripts/completion/posterior_diagnostics.R'), str(args.output)]
    started = time.perf_counter()
    with (args.output / 'r-stdout.log').open('xb') as stdout, (args.output / 'r-stderr.log').open('xb') as stderr:
        result = subprocess.run(command, stdout=stdout, stderr=stderr, check=False)
    roundtrip = binary.with_suffix('.f64.roundtrip')
    readback = roundtrip.is_file() and file_hash(binary) == file_hash(roundtrip)
    diagnostics = args.output / 'posterior.json'
    metrics = json.loads(diagnostics.read_text(encoding='utf-8'))['results']['nuts-smoke'] if diagnostics.is_file() else []
    receipt = dict(command=command, r_exit_code=result.returncode, bytes_identical=readback,
                   elapsed_seconds=time.perf_counter()-started, shape=list(values.shape), worker_pids=[r['pid'] for r in rows],
                   rows=len(metrics), undefined_rhat=[r['variable'] for r in metrics if not isinstance(r['rhat'], (float, int))
                                                       or not math.isfinite(r['rhat'])],
                   transport_sha256=file_hash(binary), diagnostics_sha256=file_hash(diagnostics) if diagnostics.is_file() else None,
                   passed=result.returncode == 0 and readback and [r['variable'] for r in metrics] == names,
                   sample_calls=0, scope=manifest['scope'])
    (args.output / 'receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    if not receipt['passed']:
        raise SystemExit('Synthetic R/posterior delivery failed')


if __name__ == '__main__':
    main()
