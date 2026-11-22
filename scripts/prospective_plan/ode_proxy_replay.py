"""Full fixed-tape replay for synthetic ODE qualification, independent of torch."""

import argparse
from functools import lru_cache
from pathlib import Path

import numpy as np

from gaussian_evidence import Model, audit, json_read
from ode_proxy_inputs import declaration, verify_input
from nuts_long import save
from ode_reference import density_and_gradient
from parallelbayes.reference import ReferenceFailure


NAMES = ('log_alpha', 'log_beta', 'log_gamma', 'log_delta',
         'log_hare0', 'log_lynx0', 'log_sigma_hare', 'log_sigma_lynx')


def reference(target):
    center, observations = target['center'], target['observations']

    @lru_cache(maxsize=16)
    def evaluate(key):
        # Current and proposed points can occur multiple times in the same MH step.
        return density_and_gradient(np.frombuffer(key, dtype=np.float64), observations, center, .30)

    def density(q):
        return evaluate(q.tobytes())[0]

    def gradient(q):
        return evaluate(q.tobytes())[1]

    return Model({'kind': 'synthetic_ode_proxy', 'coordinate_id': 'log-eight-v1'}, 8,
                 density, density, gradient, np.asarray, list(NAMES))


def replay(inputs, attempt, kernel):
    manifest = json_read(inputs / 'manifest.json')
    role = manifest['scope'].removeprefix('ode_proxy_')
    expected = declaration(role, manifest['model'], manifest['retained'], manifest['replicate'])
    verify_input(inputs, expected)
    try:
        result = audit(inputs, attempt, kernel, reference_factory=reference)
    except ReferenceFailure as exc:
        return dict(passed=False, reason='independent_ode_reference_failed', error=str(exc),
                    formal_held_out_calls=0, new_sampler_calls=0)
    return dict(result, reference='SciPy DOP853 forward sensitivities',
                formal_held_out_calls=0, new_sampler_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path)
    parser.add_argument('attempt', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--kernel', choices=('rwm', 'mala'), required=True)
    args = parser.parse_args()
    report = replay(args.inputs, args.attempt, args.kernel)
    save(args.output, report)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
