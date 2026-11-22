"""Keep logistic development, qualification and candidate inputs separate."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest
import torch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts/prospective_plan"))
from audit_qualification import file_hash
from first_use_calibration import calibrate
from first_use_policy import WINDOWS
from logistic_proxy_inputs import declaration, frame, prepare, reference, verify, verify_input, write
from logistic_adapter import build
from logistic_first_use import check_manifest
from replay_early_gaussian import verify_logistic_delivery


def test_logistic_input_roles_and_real_worker_assignment(tmp_path):
    root = tmp_path/"qualification"
    prepare(root)
    signed = {path:file_hash(path) for path in root.rglob("*") if path.is_file()}
    report = verify(root)
    assert (report["sealed_inputs"],report["planned_tasks"],report["new_sampling_calls"]) == (3,48,0)
    assert signed == {path:file_hash(path) for path in signed}
    rep = root/"replicate-1"
    manifest = json.loads((rep/"manifest.json").read_bytes())
    planned = frame()[manifest["batch"]][0]
    command = SimpleNamespace(qualification_task=planned["task_id"],device=planned["device"],
                             kernel=planned["kernel"],arm=planned["arm"],preprobe_window=False)
    check_manifest(command,manifest)
    with pytest.raises(ValueError,match="sealed logistic qualification"):
        check_manifest(command,json.loads((root/"replicate-2/manifest.json").read_bytes()))
    fit = tmp_path/"fit"
    write(fit,"fit",1)
    assert verify_input(fit,"fit",1)["tape.npz"] != manifest["files"]["tape.npz"]
    with pytest.raises(ValueError,match="outside the synthetic"):
        check_manifest(command,dict(manifest,scope="formal_candidate"))
    assert len({tuple(declaration(role,1)["seed_address"]) for role in
                ("fit","calibration","qualification")}) == 3


def test_proxy_torch_target_and_numpy_oracle_use_the_same_locked_coordinates(tmp_path):
    folder = tmp_path/"development"
    write(folder,"fit",1)
    with np.load(folder/"target.npz",allow_pickle=False) as arrays:
        target = dict(arrays)
    model = build(target["trials"],target["successes"],"cpu")
    oracle = reference(target)
    q = torch.as_tensor(target["initial"][0],dtype=torch.float64)
    direction = torch.as_tensor(np.linspace(-1.,1.,130),dtype=torch.float64)
    grad, jvp = torch.func.jvp(torch.func.grad(model.log_density),(q,),(direction,))
    input_, v = q.numpy(), direction.numpy()
    h = 1e-5
    expected = (oracle.gradient_reference(input_+h*v)-oracle.gradient_reference(input_-h*v))/(2*h)
    assert float(model.log_density(q)) == pytest.approx(oracle.reference(input_),abs=1e-8)
    np.testing.assert_allclose(grad.numpy(),oracle.gradient_reference(input_),rtol=1e-8,atol=1e-8)
    np.testing.assert_allclose(jvp.numpy(),expected,rtol=1e-6,atol=1e-6)


def test_logistic_calibration_has_its_own_domain_and_keeps_failed_windows():
    trial = {w:1.2 for w in WINDOWS}
    seen = {w:1.1 for w in WINDOWS}
    seen[64] = None
    rows = [dict(input_sha256=f"{i:064x}",dimension=130,rows=128,predicted=trial,observed=seen)
            for i in range(1,10)]
    with pytest.raises(ValueError,match="only development dimensions"):
        calibrate(rows,fit_input_sha256s=["a"*64],model_sha256="b"*64)
    result = calibrate(rows,fit_input_sha256s=["a"*64],model_sha256="b"*64,input_domain="logistic_proxy")
    assert result["input_domain"]=="logistic_proxy"
    assert len(result["failed_observations"])==9
    assert result["threshold_infinite"]


def test_r_transport_checks_all_proxy_variables_and_raw_path(tmp_path):
    folder = tmp_path/"r-diagnostics"
    folder.mkdir()
    samples = np.zeros((4,2,130),dtype=np.float64)
    values = np.concatenate((samples,np.ones((4,2,1)),np.full((4,2,1),.5)),axis=-1)
    raw = folder/"draws.f64"
    raw.write_bytes(values.astype("<f8").tobytes(order="F"))
    raw.with_suffix(".f64.roundtrip").write_bytes(raw.read_bytes())
    posterior = folder/"posterior.json"
    variables = ["mu","log_tau",*(f"z_{i+1}" for i in range(128)),"tau","mean_group_probability"]
    posterior.write_text(json.dumps(dict(results=dict(joint=[dict(variable=name) for name in variables]))),
                         encoding="utf-8")
    (tmp_path/"result.json").write_text(json.dumps(dict(delivery=dict(roundtrip_sha256=file_hash(raw),
        diagnostics_sha256=file_hash(posterior)))),encoding="utf-8")
    assert verify_logistic_delivery(tmp_path,samples)==132
    samples[0,0,0] = .1
    with pytest.raises(ValueError,match="differs from the preserved path"):
        verify_logistic_delivery(tmp_path,samples)
