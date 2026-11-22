"""Check archived NUTS paths/chunks and rebuild the joint R diagnostic delivery."""
import argparse
from pathlib import Path
import sys

import numpy as np

from gaussian_evidence import json_read
from step4_gate import nuts

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts/prospective_torch'))
from nuts_long import diagnostics,r_diagnostics,save


def restore(root,index,model):
    directory = root/f'chain-{index}'
    q = np.load(directory/'draws.npy',allow_pickle=False)
    functions, blocks = [],[]
    depths, calls = [],[]
    for phase,budget in (('warmup',1024),('sample',4096)):
        next_index = 128
        for chunk in sorted(directory.glob(phase+'-*.npz')):
            if chunk.name!=f'{phase}-{next_index:05d}.npz':
                raise ValueError('Missing or reordered original chunk')
            with np.load(chunk,allow_pickle=False) as data:
                values = data['values']
                depth = data['attempted_depth']
                gradients = data['gradient_evaluations']
                if (values.shape[0]!=128 or len(depth)!=128 or len(gradients)!=128 or
                        not np.isfinite(values).all() or
                        np.any(depth<1) or np.any(depth>8) or np.any(gradients<1)):
                    raise ValueError('Invalid saved long-chain phase block')
                if phase=='sample':
                    blocks.append(values)
                    depths.extend(depth.tolist())
                    calls.extend(gradients.tolist())
                    if model=='ode':
                        functions.append(data['functions'])
            next_index += 128
        if next_index != budget+128:
            raise ValueError(f'Saved {phase} did not reach its planned budget')
    if not np.array_equal(q,np.vstack(blocks)):
        raise ValueError('Archived retained arrays differ from saved chunks')
    evidence = dict(chain=index,profiler_free=True,gradient_evaluations=sum(calls),
                    attempted_max_depth_steps=sum(depth==8 for depth in depths),
                    divergences=len(json_read(directory/'result.json')['kernel_diagnostics']['divergences']))
    return (np.column_stack((q,np.vstack(functions))) if model=='ode' else q),evidence


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--model',choices=('logistic','ode'),required=True)
    p.add_argument('--rscript',type=Path,required=True)
    args = p.parse_args()
    identity = nuts(args.source/'receipt.json',args.model)
    rows = [restore(args.source,index,args.model) for index in range(4)]
    arrays,evidence = zip(*rows,strict=True)
    if args.model=='logistic':
        report = diagnostics(arrays,args.output,args.rscript)
    else:
        names = ['log_alpha','log_beta','log_gamma','log_delta','log_hare0','log_lynx0',
                 'log_sigma_hare','log_sigma_lynx','alpha','hare_t20']
        report = r_diagnostics(np.stack(arrays,axis=1),names,args.output,args.rscript)
    old = json_read(args.source/'r-diagnostics/posterior.json')['results']['joint']
    new = json_read(args.output/'posterior.json')['results']['joint']
    if [r['variable'] for r in old] != [r['variable'] for r in new]:
        raise ValueError('R diagnostic variable frame differs')
    def finite(value):
        return np.nan if value is None else float(value)
    fields = ('mean','sd','rhat','ess_bulk','ess_tail','mcse_mean')
    compare = lambda rows:np.array([[finite(r[k]) for k in fields] for r in rows])
    equivalent = bool(np.allclose(compare(old),compare(new),rtol=1e-8,atol=1e-9,equal_nan=True))
    save(args.output/'replay.json',dict(passed=equivalent,no_new_sampler_calls=True,
         input_sha256=identity,chains=list(evidence),r=report,undefined_values_compared=True))
    if not equivalent:
        raise SystemExit('Recovered R diagnostics differ outside stated replay tolerance')


if __name__=='__main__':
    main()
