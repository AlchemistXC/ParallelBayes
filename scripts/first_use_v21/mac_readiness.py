"""Read-only target checks for v2.1. No formal sampler or v1 execution gate."""

import argparse
import csv
import hashlib
from importlib.metadata import version
import io
import json
import os
from pathlib import Path
import sys

import numpy as np
from scipy.special import expit

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "r-package/inst/python")]
from examples.external_wells import load_wells, make_wells, propriety_certificate
from scripts.analysis.report_w1_enclosure import render, PROTOCOL_SHA
from scripts.prospective_reference.audit_candidate import audit

WELLS_REFERENCE = ROOT / "benchmark/analysis/outputs/w1-reference-enclosure-v1"
WELLS_PROTOCOL = ROOT / "benchmark/protocols/w1-reference-enclosure-v1.json"
CANDIDATE = "4e58045a83f54b45da942edc8845227fc65f199eb7403400175678c85af00ca3"
TRANSFER = "281d00e3ea05071c30ca208f08ac00319ca7e02e01955ae14f6a61d23a0096f4"
LOCK = ROOT / "docs/prospective-first-use-v1/mac-environment/requirements-arm64.lock"


def bound(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Digest mismatch: {path.name}")
    return raw


def save(path, result):
    with path.open("x", encoding="utf-8") as f:
        json.dump(result, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")


def verify_intervals(reference=WELLS_REFERENCE):
    """Check the exact endpoints before validating the printed decimals."""
    protocol = json.loads(bound(WELLS_PROTOCOL, PROTOCOL_SHA))
    for path, sha in protocol["source_files"].items():
        bound(ROOT / path, sha)
    source = reference / "source"
    summary_sha = "d2a1b675be99e19c9e59c57407451098eb157bedbb4664c5e50b397bf9498b32"
    summary = json.loads(bound(source / "SUMMARY.json", summary_sha))
    audited_sha = "228481183a493d902747a76e2d0127b1b664e99df74cfccfad18d9e89c8a011c"
    bound(reference / "audit/audit.json", audited_sha)
    # render checks the rational endpoints against both stored binary balls.
    name = "reference-intervals.csv"
    csv_text = render(source, reference / "audit")[name]
    csv_sha = "12153f910b64e4147c8e32a5c945347011556555f9ac0d498b5a5ffab342f925"
    if bound(reference / "report" / name, csv_sha) != csv_text.encode():
        raise ValueError("Wells interval projection differs")
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    gates = ("gauss2_met", "simpson_met", "intersection_met")
    if [row["function"] for row in rows] != protocol["functions"] or any(
        row[key] != "True" for row in rows for key in gates
    ):
        raise ValueError("Wells interval coverage differs")
    return dict(
        target_id=summary["target_id"],
        protocol_sha256=PROTOCOL_SHA,
        audit_sha256=audited_sha,
        summary_sha256=summary_sha,
        intervals_sha256=csv_sha,
        functions=protocol["functions"],
        verified_source_files=len(protocol["source_files"]),
    )


def verify_wells(upstream):
    """Bind complete data and flat-prior target to the audited seven functions."""
    intervals = verify_intervals()
    protocol = json.loads(bound(WELLS_PROTOCOL, PROTOCOL_SHA))
    data = load_wells(upstream)  # verifies all eight upstream identities
    target = make_wells(data)
    certificate = propriety_certificate(data)
    if (
        target.target_id != protocol["target_id"]
        or intervals["target_id"] != target.target_id
        or data["N"] != 3020
        or not certificate["certified"]
    ):
        raise ValueError("Wells target identity or integrability check failed")
    # Independent expressions in original coordinates, including the intercept.
    x = np.asarray(data["dist"]) / 100.0
    y = np.asarray(data["switched"])
    errors = []
    for a, b in ((0.0, 0.0), (0.3, -0.6), (-1.0, 2.0), (1.5, -2.0)):
        q = np.array([a, b])
        eta = a + b * x
        density = (y * eta).sum() - np.logaddexp(0.0, eta).sum()
        r = y - expit(eta)
        errors.append(
            [
                abs(target.reference(q) - density),
                np.max(np.abs(target.gradient_reference(q) - [r.sum(), (r * x).sum()])),
            ]
        )
    if not np.isfinite(errors).all() or np.max(errors) > 1.0e-8:
        raise ValueError("Wells point check failed")
    return dict(
        **intervals,
        observations=data["N"],
        upstream_files=len(
            json.loads((ROOT / "models/external/wells/source-manifest.json").read_text())["files"]
        ),
        duplicate_distances=certificate["duplicate_outcome_distances"],
        max_density_and_gradient_errors=np.max(errors, axis=0).tolist(),
        passed=True,
    )


def verify_logistic(inputs, archive, output):
    """Check the existing candidate and its initial states, without sampling."""
    os.environ["JAX_PLATFORMS"] = "cpu"
    os.environ["JAX_ENABLE_X64"] = "true"
    import jax
    from scripts.prospective_reference.models import Logistic

    if jax.default_backend() != "cpu" or not jax.config.jax_enable_x64:
        raise ValueError("CPU float64 required")
    meta = json.loads(bound(inputs / "manifest.json", CANDIDATE))
    for name in ("data", "initials"):
        bound(inputs / f"{name}.npz", meta[f"{name}_sha256"])
    with np.load(inputs / "data.npz", allow_pickle=False) as inp:
        model = Logistic(inp["trials"], inp["successes"])
    with np.load(inputs / "initials.npz", allow_pickle=False) as inp:
        starts = inp["logistic"]
    value_gradient = jax.jit(jax.value_and_grad(model.log_density))
    functions = jax.jit(model.functions)
    zero = np.zeros(130)
    base = float(value_gradient(zero)[0]) - model.oracle(zero, zero)[0]
    rows = []
    for chain, q in enumerate(starts, 1):
        value, grad = value_gradient(q)
        expected, d, _ = model.oracle(q, zero)
        tau = np.exp(q[1])
        ref = [q[0], tau, expit(q[0] + tau * q[2:]).mean()]
        np.testing.assert_allclose(np.asarray(functions(q)), ref, rtol=1e-12, atol=1e-12)
        delta = float(abs(float(value) - expected - base))
        ratio = float(np.max(np.abs(np.asarray(grad) - d)) / 1.0e-7)
        if not (0 <= delta <= 1.0e-8 and 0 <= ratio <= 1.0):
            raise ValueError(f"Candidate preflight failed at chain {chain}")
        rows.append(dict(chain=chain, finite=True, density_delta_error=delta, gradient_max_ratio=ratio))
    fresh = output / "logistic-preflight.json"
    save(
        fresh,
        dict(
            scope="candidate-only preflight",
            inputs_manifest_sha256=CANDIDATE,
            data_sha256=meta["data_sha256"],
            initials_sha256=meta["initials_sha256"],
            checks={"logistic": dict(rows=rows, passed=True)},
            formal_sampling_started=False,
        ),
    )
    checked = audit(inputs, archive, TRANSFER, fresh, model="logistic")
    save(output / "logistic-audit.json", checked)
    return dict(
        manifest_sha256=CANDIDATE,
        archive_sha256=TRANSFER,
        strata=checked["strata"]["logistic"],
        max_gradient_abs_error=max(r["gradient_max_ratio"] for r in rows) * 1.0e-7,
        max_density_delta_error=max(r["density_delta_error"] for r in rows),
        function_checks=3 * len(rows),
        passed=True,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("wells", "candidate", "archive", "output"):
        p.add_argument("--" + key, required=True, type=Path)
    args = p.parse_args()
    lock = bound(LOCK, "1dac2989a0df1d97394e0be42325ea4fdb4544c9ad22d34a541da5ea2ae2d016")
    versions = {}
    for line in lock.decode().splitlines():
        package, expected = line.split()[0].split("==")
        versions[package] = version(package)
        if versions[package] != expected:
            raise ValueError(f"Unexpected version of {package}")
    args.output.mkdir()
    wells = verify_wells(args.wells)
    logistic = verify_logistic(args.candidate, args.archive, args.output)
    save(
        args.output / "checks.json",
        dict(
            study="prospective-first-use-v2.1",
            wells=wells,
            logistic=logistic,
            python=sys.version.split()[0],
            packages=versions,
            formal_sampling_started=False,
            scope="Static Mac checks only, no study release",
        ),
    )


if __name__ == "__main__":
    main()
