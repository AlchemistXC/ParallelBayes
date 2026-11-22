import hashlib
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'scripts/prospective_plan'), str(ROOT/'scripts/prospective_torch')]
import project_longest_policy as longest
from longest_first_use import assigned
from qualification_inventory import tasks
from run_longest_qualification import planned


def pair(model):
    keys = [dict(model=model, device=device, kernel=kernel, arm=arm)
            for device,kernel in longest.COMBINATIONS for arm in longest.ARMS]
    original = [dict(row, retained=1024, tape_sha256=hashlib.sha256(b'one').hexdigest()) for row in keys]
    newer = [dict(row, retained=4096, tape_sha256=hashlib.sha256(b'two').hexdigest()) for row in keys]
    clocks = {'diagnostic_delivery': {'point': 100.}, 'sampling_and_fallback': 200.}
    estimate = [dict(row, clock_components=clocks) for row in keys]
    common = dict(target_retained=16384, discard=512, new_sampling_calls=0, estimates=estimate)
    return (dict(common, revision='1024_anchor', observations=original),
            dict(common, revision='with_measured_4096', observations=original + newer))


def test_projection_keeps_measured_revisions_and_disclaims_unvalidated_bounds(tmp_path, monkeypatch):
    model = 'ode_fast'
    before, after = pair(model)
    first, second = tmp_path/'first.json', tmp_path/'updated.json'
    longest.save(first, before)
    after['prior_forecast_sha256'] = longest.file_hash(first)
    longest.save(second, after)
    cal = tmp_path/'actual'
    bindings = {}
    for dev, kernel in longest.COMBINATIONS:
        cell = cal/'campaign'/f'{dev}-{kernel}'
        cell.mkdir(parents=True)
        common = dict(model=model, device=dev, kernel=kernel, retained=4096)
        fit = cell/'fit.json'
        longest.save(fit, dict(common, cost=dict(shared_seconds=2.)))
        longest.save(cell/'calibration.json', dict(common, real_windows_calls=True,
                         fit_input_sha256s=['a'*64], calibration_input_sha256s=['b'*64],
                         model_sha256=longest.file_hash(fit)))
        bindings[f'{dev}-{kernel}'] = longest.file_hash(cell/'calibration.json')
    monkeypatch.setattr(longest,'calibration_binding',lambda *args: {'cells': bindings})
    output = tmp_path/'sealed'
    longest.projection(first,second,cal,output,None,model)
    assert longest.verify(output,first,second,model)['native_calls'] == 0
    projection = longest.json_read(output/'cpu-mala/calibration.json')
    assert projection['threshold_infinite'] is True and projection['nominal_marginal_coverage'] is None
    assert longest.json_read(output/'cpu-mala/fit.json')['cost']['delivery_fixed_seconds'] == 100.
    with pytest.raises(ValueError, match='anchors must preserve'):
        # Preserve the actual original; change only the evidence presented to the validator.
        longest.observations_match(before,dict(after,observations=before['observations']*2),model,
                                   longest.file_hash(first))


def test_worker_accepts_only_its_prespecified_longest_arm():
    row = next(row for row in tasks() if row['model']=='gaussian_d8_m256' and row['stage']=='longest')
    args = SimpleNamespace(qualification_task=row['task_id'], preprobe_window=False, arm=row['arm'],
                           kernel=row['kernel'], device=row['device'])
    manifest = dict(scope='gaussian_qualification', model=row['model'], retained=16384,
                    replicate=row['replicate'], task_ids=[row['task_id']])
    assigned(args, manifest)
    with pytest.raises(ValueError, match='assigned worker|requested worker'):
        assigned(args, dict(manifest,replicate=row['replicate'] + 1))
    with pytest.raises(ValueError, match='outside the frozen'):
        assigned(args, dict(manifest,scope='formal'))


def test_longest_dispatch_covers_all_six_blocks_and_three_models():
    blocks = [planned(b) for b in range(26,32)]
    assert [len(rows) for _,rows,_ in blocks] == [8,8,8,16,16,16]
    assert set(model for _,_,model in blocks) == set(longest.MODELS)
    assert len({row['task_id'] for _, rows, _ in blocks for row in rows}) == 72
    with pytest.raises(ValueError, match='Only the six'):
        planned(25)
