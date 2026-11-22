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
from logistic_proxy_inputs import declaration, frame, prepare, reference, verify, verify_input, write
from logistic_adapter import build
from logistic_first_use import check_manifest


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
