"""CPU Pyro adapter using the bounded ODE states and analytic sensitivities."""
from collections import Counter
import json
from pathlib import Path

import numpy as np
import torch

from ode_retry_cpu import OdeFailure, value_gradient


class OdeNutsTarget:
    def __init__(self, observations, center, evidence: Path):
        self.observations = observations
        self.center = center
        self.evidence = evidence
        self.counts = Counter()
        self.states = {}
        target = self

        class Potential(torch.autograd.Function):
            @staticmethod
            def forward(ctx, coordinates):
                q = coordinates.detach().numpy()
                try:
                    value, gradient, states, rows = value_gradient(q,target.observations,target.center,.30)
                except (OdeFailure,FloatingPointError,ValueError) as error:
                    target.log(q, status='failed', reason=str(error), attempts=getattr(error,'attempts',[]))
                    raise
                target.counts['targets'] += 1
                target.counts['rhs'] += sum(row['rhs'] for row in rows)
                target.counts[f'{rows[-1]["method"]}_success'] += 1
                target.counts['recomputed_targets'] += len(rows)>1
                if len(rows)>1:
                    target.log(q,status='recovered',attempts=rows)
                target.states[q.tobytes()] = np.exp([q[0],states[-1,0]])
                ctx.save_for_backward(torch.from_numpy(gradient))
                return coordinates.new_tensor(value)

            @staticmethod
            def backward(ctx, incoming):
                gradient, = ctx.saved_tensors
                return incoming*gradient

        self.log_density = Potential.apply

    def log(self,q,**record):
        with self.evidence.open('a',encoding='utf-8',newline='\n') as stream:
            stream.write(json.dumps(dict(coordinates=q.tolist(),**record),allow_nan=False)+'\n')

    def functions(self, coords):
        q = coords.detach().numpy()
        identity = q.tobytes()
        if identity not in self.states:
            raise ValueError('Accepted/current NUTS state has no trusted ODE solve')
        values = self.states[identity]
        if not np.isfinite(values).all():
            raise ValueError('Nonfinite ODE function')
        self.states = {identity:values}
        return values
