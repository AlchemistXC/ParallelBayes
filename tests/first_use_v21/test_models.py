"""Small CPU-only checks of v2.1 synthetic fixtures and independent replay."""

from pathlib import Path
import sys
import unittest

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/first_use_v21"))
from models import coordinates, log_abs_det, make_inputs, replay, torch_model
from parallelbayes.torch_backend.sampling import sample


MODELS = ("g8", "g128", "g64", "logistic", "logistic_check", "wells_proxy")
TAPE = ("noise", "directions", "log_uniform")


class Targets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        previous = torch.get_num_threads()
        torch.set_num_threads(1)
        cls.addClassCleanup(torch.set_num_threads, previous)

    def test_fixed_target_and_stream_separation(self):
        for model in ("logistic", "wells_proxy"):
            a = make_inputs(model, 1, draws=64)
            b = make_inputs(model, 2, draws=64)
            probe = make_inputs(model, 1, draws=64, stream="probe")
            reversed_order = make_inputs(model, 1, draws=64)
            for key in a:
                np.testing.assert_array_equal(a[key], reversed_order[key])
                self.assertEqual(np.array_equal(a[key], probe[key]), key not in TAPE)
                self.assertEqual(np.array_equal(a[key], b[key]), key not in (*TAPE, "initial"))
        check = make_inputs("logistic_check", 1, draws=64)
        tune = make_inputs("logistic", 1, draws=64)
        for key in check:
            self.assertFalse(np.array_equal(check[key], tune[key]))

    def test_no_formal_or_unplanned_inputs(self):
        for model, index in (
            ("g32", 1),
            ("wells", 1),
            ("ode", 1),
            ("logistic", 0),
            ("logistic", 4),
            ("g64", 2),
            ("logistic_check", 2),
            ("g8", True),
        ):
            with self.assertRaises(ValueError):
                make_inputs(model, index)
        with self.assertRaises(ValueError):
            make_inputs("g8", 1, draws=1537)
        with self.assertRaises(ValueError):
            make_inputs("g8", 1, stream="formal")

    def test_parameter_map_and_constant_jacobian(self):
        for model in MODELS:
            a = make_inputs(model, 1, draws=4, stream="test")
            d = a["initial"].shape[1]
            center = coordinates(model, a, np.zeros(d))
            transform = (coordinates(model, a, np.eye(d)) - center).T
            if model == "wells_proxy":
                np.testing.assert_array_equal(center, [0.3, -0.6])
                x = np.column_stack((np.ones(3020), a["x"]))
                scaled = np.einsum("ni,ij->nj", x, transform)
                np.testing.assert_allclose(
                    np.einsum("ni,nj->ij", scaled, scaled), 4.0 * np.eye(2), atol=2e-12
                )
            else:
                k = [0.05, 0.1] + [0.5] * 128 if model.startswith("logistic") else [7.0**-0.5] * d
                np.testing.assert_allclose(transform, np.diag(k))
                np.testing.assert_array_equal(center, np.zeros(d))
            np.testing.assert_array_equal(transform, np.tril(transform))
            det = np.log(np.diag(transform)).sum()
            self.assertAlmostEqual(det, log_abs_det(model, a), places=10)

    def test_density_gradient_and_directional_derivative(self):
        for model in MODELS:
            with self.subTest(model=model):
                a = make_inputs(model, 1, draws=4, stream="test")
                target = torch_model(model, a, "cpu")
                for u, v in zip(a["initial"], a["directions"][:, 0]):
                    x, w = torch.tensor(u), torch.tensor(v)
                    self.assertAlmostEqual(float(target.log_density(x)), target.reference(u), places=9)
                    g, hv = torch.func.jvp(torch.func.grad(target.log_density), (x,), (w,))
                    np.testing.assert_allclose(g.numpy(), target.gradient_reference(u), atol=2e-10)
                    fd = (
                        target.gradient_reference(u + 1e-5 * v) - target.gradient_reference(u - 1e-5 * v)
                    ) / 2e-5
                    np.testing.assert_allclose(hv.numpy(), fd, atol=2e-7)

    def test_actual_tapes_and_rejections(self):
        for model in MODELS:
            a = make_inputs(model, 1, draws=12, stream="test")
            target = torch_model(model, a, "cpu")
            d = target.dimension
            before = {k: v.copy() for k, v in a.items()}
            for kernel, step in (("rwm", 2.4 / np.sqrt(d)), ("mala", 0.7 / d ** (1 / 3))):
                with self.subTest(model=model, kernel=kernel):
                    path, accepted = replay(model, a, kernel, step)
                    result = sample(
                        target,
                        dict(kernel=kernel, step_size=step, initial=a["initial"], chains=4, draws=12),
                        {k: a[k] for k in TAPE},
                    )
                    self.assertEqual(result["status"], "completed")
                    np.testing.assert_allclose(result["unconstrained"], path, atol=1e-8, rtol=1e-8)
                    np.testing.assert_array_equal(result["accept"], accepted)
                    previous = np.concatenate((a["initial"][:, None], path[:, :-1]), axis=1)
                    np.testing.assert_array_equal(path[~accepted], previous[~accepted])
                    for key in a:
                        np.testing.assert_array_equal(before[key], a[key])
        a = make_inputs("g8", 1, draws=6, stream="test")
        a["noise"][:] = 100.0
        path, accepted = replay("g8", a, "rwm", 0.3)
        self.assertFalse(accepted.any())
        np.testing.assert_array_equal(path, np.repeat(a["initial"][:, None], 6, axis=1))

    def test_parallel_tail_and_rejection_projection(self):
        for model in ("g8", "logistic", "wells_proxy"):
            a = make_inputs(model, 1, draws=17, stream="test")
            target = torch_model(model, a, "cpu")
            d = target.dimension
            for kernel, executor, step in (
                ("rwm", "online_picard", 2.4 / np.sqrt(d)),
                ("mala", "quasi_deer", 0.7 / d ** (1 / 3)),
            ):
                with self.subTest(model=model, kernel=kernel):
                    config = dict(
                        kernel=kernel,
                        executor=executor,
                        window=4,
                        step_size=step,
                        initial=a["initial"],
                        chains=4,
                        draws=17,
                        audit=False,
                    )
                    result = sample(target, config, {k: a[k] for k in TAPE})
                    self.assertEqual(result["status"], "completed")
                    expected, events = replay(model, a, kernel, step)
                    path = result["unconstrained"]
                    np.testing.assert_allclose(path, expected, atol=1e-8, rtol=1e-8)
                    np.testing.assert_array_equal(result["accept"], events)
                    previous = np.concatenate((a["initial"][:, None], path[:, :-1]), axis=1)
                    np.testing.assert_array_equal(path[~events], previous[~events])

    def test_replay_fails_closed(self):
        for key, value in (
            ("noise", np.nan),
            ("directions", 0.0),
            ("log_uniform", 0.1),
            ("response", 99.0),
            ("design", 100.0),
            ("initial", np.inf),
        ):
            a = make_inputs("g8", 1, draws=8, stream="test")
            a[key].flat[0] = value
            with self.assertRaises(ValueError):
                replay("g8", a, "rwm", 0.5)
        for model, key in (("logistic", "successes"), ("wells_proxy", "switched")):
            a = make_inputs(model, 1, draws=8, stream="test")
            a[key][:] = 99
            with self.assertRaises(ValueError):
                torch_model(model, a, "cpu")


if __name__ == "__main__":
    unittest.main()
