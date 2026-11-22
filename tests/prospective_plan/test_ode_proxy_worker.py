from pathlib import Path
import sys

import numpy as np
import pytest
import torch


ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'scripts/prospective_torch'), str(ROOT / 'r-package/inst/python')]
from ode_proxy_first_use import AuditedMaps, deliver
from ode_retry_cpu import OdeFailure
from parallelbayes.reference import make_reference
from parallelbayes.torch_backend.executors import PointMapError
from parallelbayes.torch_backend.sampling import sample, tape_hash


class MapFixture:
    def __init__(self, *, exhaust_chain=False):
        self.exhaust_chain = exhaust_chain

    def hard(self, q, z, logu, scale):
        if q.ndim == 3 or (self.exhaust_chain and bool(q[0, 0] > 0)):
            raise PointMapError('controlled point exhaustion', {'test': True})
        accepted = torch.ones_like(logu, dtype=torch.bool)
        return q + scale * z, accepted, accepted

    def linearized(self, q, z, logu, directions):
        raise PointMapError('controlled linearization exhaustion', {'test': True})


def run(maps, *, kernel='rwm', executor='sequential', fallback='error'):
    model = make_reference({'kind': 'gaussian', 'dimension': 1})
    model.backend, model.device, model.constrain_device = 'torch', torch.device('cpu'), lambda q: q
    tape = dict(noise=np.ones((1, 4, 1)), directions=np.ones((1, 4, 1)), log_uniform=np.full((1, 4), -1.))
    cfg = dict(kernel=kernel, executor=executor, chains=1, draws=4, window=2, step_size=.01,
               audit=False, on_failure=fallback)
    out = sample(model, cfg, tape, point_maps=maps)
    assert out['tape_sha256'] == tape_hash(tape)
    return out


def test_exhaustion_quarantines_partial_sequential_path():
    out = run(MapFixture(exhaust_chain=True))
    assert out['status'] == 'failed' and out['draws'] is None
    assert out['stopping_reason'] == 'point_map_exhausted'
    assert out['diagnostics']['confirmed'] == 1
    assert out['diagnostics']['point_failure']['offset'] == 1
    assert np.isnan(out['failed_trajectory'][0, 1:]).all()
    assert out['failed_trajectory'][0, 0, 0] == .01
    assert out['accept'].tolist() == [[True, False, False, False]]


@pytest.mark.parametrize(('kernel', 'executor'), [('rwm', 'online_picard'), ('mala', 'quasi_deer')])
def test_map_exhaustion_uses_original_tape_when_fallback_is_authorized(kernel, executor):
    out = run(MapFixture(), kernel=kernel, executor=executor, fallback='sequential')
    assert out['status'] == 'completed' and out['fallback']
    assert out['primary_diagnostics']['point_failure']['evidence'] == {'test': True}
    assert np.isnan(out['primary_failed_trajectory']).all()
    assert out['timing']['sample'] > 0 and out['timing']['fallback'] > 0
    np.testing.assert_allclose(out['unconstrained'][0, :, 0], [.01, .02, .03, .04])


def test_real_ode_adapter_translates_typed_exhaustion():
    class Exhausted:
        @staticmethod
        def solve(q):
            raise OdeFailure([{'reason': 'fixture'}])

    maps = AuditedMaps(Exhausted(), 'rwm', .01)
    q = torch.zeros((4, 8), dtype=torch.float64)
    with pytest.raises(PointMapError) as error:
        maps.hard(q, q, torch.zeros(4), .01)
    assert error.value.evidence['failed_solves'] == [{'reason': 'fixture'}]
    assert error.value.evidence['mapped_states'] == q.tolist()


def test_retained_functions_align_with_iteration_chain_variable(tmp_path, monkeypatch):
    class SolveFixture:
        device = torch.device('cpu')

        @staticmethod
        def solve(q, *, return_states):
            assert return_states
            states = q.new_zeros((len(q), 21, 2))
            states[:, -1, 0] = q[:, 1]
            return None, None, states, None

    from types import SimpleNamespace
    solver = SolveFixture()
    solver.evidence = SimpleNamespace(phase=None)
    draws = np.zeros((4, 5, 8))
    draws[..., 0] = np.arange(20).reshape(4, 5) / 20
    draws[..., 1] = -draws[..., 0]

    def diagnostic_receipt(values, names, directory, rscript):
        assert values.shape == (5, 4, 10)
        assert names[-2:] == ['alpha', 'hare_t20']
        np.testing.assert_array_equal(values[..., 8:], np.exp(draws[..., :2]).transpose(1, 0, 2))
        return {'checked': True}

    monkeypatch.setattr('ode_proxy_first_use.r_diagnostics', diagnostic_receipt)
    assert deliver(draws, [str(i) for i in range(8)], tmp_path / 'r', None, solver=solver)['checked']
    assert solver.evidence.phase == 'retained_estimands'
