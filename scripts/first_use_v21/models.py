"""Synthetic v2.1 development inputs, scaled Torch targets and independent replay.

Only the cheap tuning cells, two cost checks and a synthetic wells proxy are
addressable here. Save the arrays themselves. Replay never regenerates a tape.
"""

import hashlib
from pathlib import Path
import sys

import numpy as np
from scipy.special import expit

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "r-package/inst/python"))
from parallelbayes.reference import Model, numpy_reference


# Numeric addresses are permanent, independent of a Python hash seed or run order.
_IDS = {"g8": 11, "g128": 12, "logistic": 13, "g64": 21, "logistic_check": 22, "g16": 23, "wells_proxy": 31}
_GAUSSIANS = {"g8": (8, 256), "g128": (128, 256), "g64": (64, 65536), "g16": (16, 256)}
_HIERARCHICAL = ("logistic", "logistic_check")
_STREAMS = {"main": 1, "probe": 2, "test": 3}


def _dimension(model):
    if model not in _IDS:
        raise ValueError("unknown synthetic v2.1 development target")
    if model in _GAUSSIANS:
        return _GAUSSIANS[model][0]
    return 130 if model in _HIERARCHICAL else 2


def _target(model, rng):
    if model in _GAUSSIANS:
        d, m = _GAUSSIANS[model]
        diag = np.linspace(2.0, 10.0, d)
        phase = np.pi * (np.arange(m) + 0.5) / m
        basis = np.cos(phase[:, None] * np.arange(1, d + 1)) * np.sqrt(2.0 / m)
        response = np.einsum("ij,j->i", basis, np.linspace(-1.0, 1.0, d) / np.sqrt(diag))
        response += np.cos(phase * (d + 1)) * np.sqrt(2.0 / m)
        return dict(design=basis * np.sqrt(diag), response=response)
    if model in _HIERARCHICAL:
        trials = rng.integers(5, 25, size=128)
        successes = rng.binomial(trials, expit(-0.2 + 0.9 * rng.normal(size=128)))
        return dict(trials=trials, successes=successes)
    x = rng.uniform(0.0, 2.0, size=3020)
    return dict(x=x, switched=rng.binomial(1, expit(0.3 - 0.6 * x)))


def make_inputs(model, replicate, *, draws=1536, stream="main", priority=False):
    """Build one four-chain block shared across devices, kernels and candidates."""
    d = _dimension(model)
    if priority:
        if model not in ("g16", "g64"):
            raise ValueError("Only priority qualification models are available")
        maximum = 2
    else:
        if model == "g16":
            raise ValueError("G16 requires the phase-two qualification identity")
        maximum = 1 if model in ("g64", "logistic_check") else 3
    if type(replicate) is not int or not 1 <= replicate <= maximum:
        raise ValueError("replicate outside the development block")
    if type(draws) is not int or not 1 <= draws <= 1536 or stream not in _STREAMS:
        raise ValueError("invalid draw count or stream")
    base = [20261213, 2101, _IDS[model], int(stream == "test")]

    def rng(*address):
        return np.random.default_rng(np.random.SeedSequence([*base, *address]))

    # One fixed dataset per target, paired initial states, separate probe tape.
    data = _target(model, rng(0))
    shape = (4, draws, d)
    key = (replicate, _STREAMS[stream])
    data.update(
        initial=rng(1, replicate).standard_normal((4, d)),
        noise=rng(2, *key).standard_normal(shape),
        log_uniform=np.log1p(-rng(3, *key).random(shape[:2])),
        directions=(2 * rng(4, *key).integers(0, 2, shape) - 1).astype(float),
    )
    return data


def _check_target(model, a):
    """Validate the actual target arrays before giving them to a backend."""
    d = _dimension(model)
    if model in _GAUSSIANS:
        shapes = {"design": (_GAUSSIANS[model][1], d), "response": (_GAUSSIANS[model][1],)}
    elif model in _HIERARCHICAL:
        shapes = {"trials": (128,), "successes": (128,)}
    else:
        shapes = {"x": (3020,), "switched": (3020,)}
    for key, shape in shapes.items():
        if key not in a or a[key].shape != shape or not np.isfinite(a[key]).all():
            raise ValueError("invalid target array " + key)
    if model in _HIERARCHICAL:
        n, y = a["trials"], a["successes"]
        if (
            np.any((n < 5) | (n > 24) | (y < 0) | (y > n))
            or np.any(n != np.floor(n))
            or np.any(y != np.floor(y))
        ):
            raise ValueError("invalid binomial data")
    if model == "wells_proxy":
        x, y = a["x"], a["switched"]
        if np.any((x < 0) | (x > 2)) or not np.isin(y, [0, 1]).all() or len(np.unique(y)) != 2:
            raise ValueError("invalid wells proxy")
        # Overlap of the two distance ranges rules out separation in this 1D GLM.
        if max(x[y == j].min() for j in (0, 1)) >= min(x[y == j].max() for j in (0, 1)):
            raise ValueError("separated wells proxy")
    return shapes


def _wells_factor(a):
    x = np.column_stack((np.ones(3020), a["x"]))
    return np.linalg.cholesky(np.linalg.inv(np.einsum("ni,nj->ij", x, x) / 4.0))


def coordinates(model, arrays, u):
    """Map a computational path (..., d) to the original parameterization."""
    u = np.asarray(u, dtype=float)
    if u.shape[-1:] != (_dimension(model),):
        raise ValueError("coordinate dimension mismatch")
    if model in _GAUSSIANS:
        return u / np.sqrt(7.0)
    if model in _HIERARCHICAL:
        return u * np.r_[0.05, 0.10, np.full(128, 0.50)]
    return np.array([0.3, -0.6]) + np.einsum("...i,ji->...j", u, _wells_factor(arrays))


def log_abs_det(model, arrays):
    d = _dimension(model)
    if model in _GAUSSIANS:
        return -0.5 * d * np.log(7.0)
    if model in _HIERARCHICAL:
        return np.log(0.05) + np.log(0.1) + 128 * np.log(0.5)
    return np.log(np.diag(_wells_factor(arrays))).sum()


def _oracle(model, a):
    """Analytic densities and gradients in u, independent of torch/autograd."""
    d = _dimension(model)
    if model in _GAUSSIANS:
        precision = np.linspace(3.0, 11.0, d) / 7.0
        linear = np.linspace(-1.0, 1.0, d) / np.sqrt(7.0)
        jac = -0.5 * d * np.log(7.0)
        return (
            lambda u: np.sum((linear - 0.5 * precision * u) * u) + jac,
            lambda u: linear - precision * u,
        )
    if model in _HIERARCHICAL:
        n, y = a["trials"], a["successes"]

        def terms(u):
            mu, log_tau, z = u[0] / 20.0, u[1] / 10.0, u[2:] / 2.0
            tau = np.exp(log_tau)
            return mu, log_tau, z, tau, mu + tau * z

        def value(u):
            mu, log_tau, z, _, eta = terms(u)
            return (
                np.sum(y * eta - n * np.logaddexp(0.0, eta))
                - 0.5 * ((mu / 2.0) ** 2 + log_tau**2 + np.sum(z**2))
                - np.log(200.0)
                - 128 * np.log(2.0)
            )

        def gradient(u):
            mu, log_tau, z, tau, eta = terms(u)
            residual = y - n * expit(eta)
            return np.r_[
                (residual.sum() - mu / 4.0) / 20.0,
                (tau * np.sum(residual * z) - log_tau) / 10.0,
                (tau * residual - z) / 2.0,
            ]

        return value, gradient

    x, y = a["x"], a["switched"]
    # Analytic lower factor of 4 (X'X)^-1, independent of the device parameter map.
    xx, sx, n = np.sum(x**2), x.sum(), len(x)
    l00 = 2.0 / np.sqrt(n - sx**2 / xx)
    l10, l11 = -l00 * sx / xx, 2.0 / np.sqrt(xx)
    b = np.column_stack((l00 + l10 * x, l11 * x))
    offset = 0.3 - 0.6 * x

    def value(u):
        eta = offset + np.einsum("ij,j->i", b, u)
        return np.sum(y * eta - np.logaddexp(0.0, eta)) + np.log(l00 * l11)

    def gradient(u):
        eta = offset + np.einsum("ij,j->i", b, u)
        return np.einsum("ij,i->j", b, y - expit(eta))

    return value, gradient


def replay(model, arrays, kernel, step_size):
    """Recompute every transition in float64, preserving rejection self-loops."""
    d = _dimension(model)
    _check_target(model, arrays)
    if kernel not in ("rwm", "mala") or not np.isfinite(step_size) or step_size <= 0:
        raise ValueError("invalid kernel or step")
    noise, logu, directions = (arrays[k] for k in ("noise", "log_uniform", "directions"))
    if (
        noise.ndim != 3
        or not 1 <= noise.shape[1] <= 1536
        or noise.shape != (4, noise.shape[1], d)
        or directions.shape != noise.shape
        or logu.shape != noise.shape[:2]
        or arrays["initial"].shape != (4, d)
        or np.any(logu > 0)
        or not np.isin(directions, [-1.0, 1.0]).all()
        or any(
            x.dtype != np.float64 or not np.isfinite(x).all()
            for x in (noise, logu, directions, arrays["initial"])
        )
    ):
        raise ValueError("invalid four-chain input arrays")
    if model in _GAUSSIANS:
        x, y = arrays["design"], arrays["response"]
        diag, b = np.linspace(2.0, 10.0, d), np.linspace(-1.0, 1.0, d)
        cross = np.einsum("ni,nj->ij", x, x)
        for actual, expected in (
            (cross, np.diag(diag)),
            (np.einsum("ij,i->j", x, y), b),
            (np.sum(y**2), 1.0 + np.sum(b**2 / diag)),
        ):
            if not np.allclose(actual, expected, rtol=1e-11, atol=1e-11):
                raise ValueError("dense data disagree with analytic sufficient statistics")
    reference, grad = _oracle(model, arrays)
    oracle = Model({}, d, None, reference, grad, np.asarray, [])
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        paths = [
            numpy_reference(oracle, kernel, arrays["initial"][c], noise[c], logu[c], step_size)
            for c in range(4)
        ]
    return tuple(np.stack(column) for column in zip(*paths))


def torch_model(model, arrays, device):
    """A sampler-compatible model in u. Keep the dense likelihood in the timed path."""
    import torch

    d = _dimension(model)
    keys = _check_target(model, arrays)
    destination = torch.device(device)

    def tensor(a):
        return torch.tensor(a, dtype=torch.float64, device=destination)

    jac = float(log_abs_det(model, arrays))
    if model in _GAUSSIANS:
        x, y = tensor(arrays["design"]), tensor(arrays["response"])
        y2 = torch.dot(y, y)

        def density(u):
            q = u / (7.0**0.5)
            residual = x @ q - y
            return -0.5 * (residual.square().sum() - y2 + q.square().sum()) + jac

    elif model in _HIERARCHICAL:
        k = tensor(np.r_[0.05, 0.10, np.full(128, 0.50)])
        n, y = tensor(arrays["trials"]), tensor(arrays["successes"])

        def density(u):
            q = k * u
            eta = q[0] + q[1].exp() * q[2:]
            zero = torch.zeros_like(eta)
            return (
                -(y * torch.logaddexp(zero, -eta) + (n - y) * torch.logaddexp(zero, eta)).sum()
                - 0.5 * ((q[0] / 2.0).square() + q[1:].square().sum())
                + jac
            )

    else:
        x, y = tensor(arrays["x"]), tensor(arrays["switched"])
        center, factor = tensor([0.3, -0.6]), tensor(_wells_factor(arrays))

        def density(u):
            q = center + factor @ u
            eta = q[0] + q[1] * x
            return -torch.logaddexp(torch.zeros_like(eta), (1.0 - 2.0 * y) * eta).sum() + jac

    digests = {k: hashlib.sha256(np.ascontiguousarray(arrays[k]).tobytes()).hexdigest() for k in keys}
    spec = dict(
        kind=model,
        coordinate_id="first-use-v2.1-u-" + model,
        dimension=d,
        data_sha256=digests,
        scope="synthetic_development",
    )
    ref, grad = _oracle(model, arrays)
    target = Model(
        spec, d, density, ref, grad, np.asarray, [f"u{i + 1}" for i in range(d)], backend="torch"
    )
    target.device = destination
    target.constrain_device = lambda u: u
    return target
