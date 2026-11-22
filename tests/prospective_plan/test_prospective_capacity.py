from pathlib import Path
import sys

import pytest


sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/prospective_plan'))
import prospective_capacity as capacity


def actual_schema(root):
    file = root/'measurement.json'
    file.write_text('{}',encoding='utf-8')
    link = dict(file=file.name,sha256=capacity.digest(file))
    resources = {key:dict(conservative=80 if key=='windows_hours' else 40,confirmed_available=100,
                          confirmation=link,usage_evidence=link) for key in capacity.RESOURCES}
    limits = dict(observed_peak_bytes=4,supported_limit_bytes=8,observation=link)
    volumes = [dict(volume_id='windows-work-archive',roles=['windows_disk','archive'],confirmed_available_bytes=100,
                    additional_simultaneous_bytes=2,simultaneous_usage_evidence=link,confirmation=link),
               dict(volume_id='mac-receiving',roles=['mac_disk'],confirmed_available_bytes=100,
                    additional_simultaneous_bytes=0,simultaneous_usage_evidence=link,confirmation=link)]
    return dict(identity=capacity.IDENTITY,evidence_kind='actual',decisions_sha256=capacity.digest(capacity.DESIGN),
                resources=resources,volumes=volumes,single_task=dict(ram=limits.copy(),vram=limits.copy()))


def test_report_applies_eighty_percent_and_individual_volume_constraints(tmp_path):
    data = actual_schema(tmp_path)
    result = capacity.evaluate(tmp_path,data)
    assert result['status']=='passed'
    assert result['resources']['windows_hours']['within_80_percent'] is True
    assert result['volume_peaks'][0]['peak_bytes']==82
    data['volumes'][0]['additional_simultaneous_bytes']=21
    result = capacity.evaluate(tmp_path,data)
    assert result['status']=='exceeded' and result['volume_peaks'][0]['peak_bytes']==101
    assert result['resources']['archive']['within_80_percent'] is True


def test_observed_free_space_cannot_fill_unconfirmed_budget(tmp_path):
    data = actual_schema(tmp_path)
    item = data['resources']['mac_disk']
    item['physical_observation'] = item['confirmation']
    item.update(confirmed_available=None,confirmation=None,conservative=None,usage_evidence=None)
    result = capacity.evaluate(tmp_path,data)
    assert result['status']=='pending'
    assert result['resources']['mac_disk']['available'] is None
    assert result['resources']['mac_disk']['within_80_percent'] is None
    assert result['volume_peaks'][1]['peak_bytes'] is None


def test_amount_and_external_hash_must_actually_bind(tmp_path):
    data = actual_schema(tmp_path)
    data['resources']['archive']['confirmation'] = None
    with pytest.raises(ValueError,match='require supporting evidence'):
        capacity.evaluate(tmp_path,data)
    data = actual_schema(tmp_path)
    (tmp_path/'measurement.json').write_text('changed',encoding='utf-8')
    with pytest.raises(ValueError,match='SHA-256 differs'):
        capacity.evaluate(tmp_path,data)
