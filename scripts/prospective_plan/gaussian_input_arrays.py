"""Construct and verify the saved dense Gaussian design and actual random arrays."""

from pathlib import Path
import sys

import numpy as np

from audit_qualification import file_hash
from first_use_policy import DISCARD


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prospective_torch"))
from nuts_long import save_arrays


ASSET_NAMES = ("target.npz", "probe.npz", "tape.npz")


def write(folder, dimension, rows, retained, seed):
    """Create the three actual arrays in a fresh directory and return the file hashes."""
    folder.mkdir(parents=True)
    initial_rng, probe_rng, tape_rng = map(np.random.default_rng, np.random.SeedSequence(seed).spawn(3))
    diagonal = np.linspace(2., 10., dimension)
    linear = np.linspace(-1., 1., dimension)
    phase = np.pi * (np.arange(rows) + .5) / rows
    basis = np.cos(phase[:, None] * np.arange(1, dimension + 1)[None, :]) * np.sqrt(2 / rows)
    design = basis * np.sqrt(diagonal)
    response = np.einsum("ij,j->i", basis, linear / np.sqrt(diagonal))
    response += np.cos(phase * (dimension + 1)) * np.sqrt(2 / rows)
    initial = initial_rng.normal(0, .08, (4, dimension))
    save_arrays(folder / "target.npz", design=design, response=response, initial=initial)
    for name, rng, length in (("probe.npz", probe_rng, 64), ("tape.npz", tape_rng, retained + DISCARD)):
        shape = (4, length, dimension)
        save_arrays(folder / name, noise=rng.standard_normal(shape),
                    log_uniform=np.log(1 - rng.random(shape[:2])),
                    directions=np.where(rng.integers(0, 2, size=shape) == 1, 1., -1.))
    return {name: file_hash(folder / name) for name in sorted(ASSET_NAMES)}


def check(folder, dimension, rows, retained, assets):
    """Verify file identity and the locked sufficient statistics without random generation."""
    if set(assets) != set(ASSET_NAMES):
        raise ValueError("Wrong Gaussian input asset frame")
    paths = {name: folder / name for name in ASSET_NAMES}
    for name, path in paths.items():
        if not path.resolve(strict=True).is_relative_to(folder.resolve()) or file_hash(path) != assets[name]:
            raise ValueError(f"Gaussian input checksum differs: {path}")
    with np.load(paths["target.npz"], allow_pickle=False) as arrays:
        design, response, initial = (arrays[name] for name in ("design", "response", "initial"))
    shapes = [(design, (rows, dimension)), (response, (rows,)), (initial, (4, dimension))]
    if any(a.shape != shape or a.dtype != np.float64 or not np.isfinite(a).all() for a, shape in shapes):
        raise ValueError("Unexpected Gaussian design, response or initial coordinates")
    diagonal = np.linspace(2., 10., dimension)
    linear = np.linspace(-1., 1., dimension)
    residuals = dict(gram=float(np.abs(design.T @ design - np.diag(diagonal)).max()),
                     cross=float(np.abs(design.T @ response - linear).max()),
                     response=float(abs(response @ response - (np.sum(linear**2 / diagonal) + 1))))
    if max(residuals.values()) > 1e-8:
        raise ValueError("The fixed Gaussian sufficient statistics differ")
    for name, length in (("probe.npz", 64), ("tape.npz", retained + DISCARD)):
        shape = (4, length, dimension)
        with np.load(paths[name], allow_pickle=False) as arrays:
            if set(arrays.files) != {"noise", "log_uniform", "directions"}:
                raise ValueError(f"Unexpected random array names in {name}")
            noise, logu, directions = (arrays[key] for key in ("noise", "log_uniform", "directions"))
        shapes = [(noise, shape), (logu, shape[:2]), (directions, shape)]
        if (any(a.shape != s or a.dtype != np.float64 or not np.isfinite(a).all() for a, s in shapes)
                or np.any(logu > 0) or not np.all(np.abs(directions) == 1)):
            raise ValueError(f"The actual random arrays differ from the planned frame: {name}")
    return residuals
