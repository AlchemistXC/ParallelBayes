import json
from pathlib import Path
import sys

import pytest


sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/prospective_plan'))
from qualification_resource_evidence import summarize_job


def test_original_observation_does_not_equate_rss_commit_or_vram(tmp_path):
    started = tmp_path/'job-intent.json'
    started.write_text(json.dumps({'name':'native'}),encoding='utf-8')
    final = dict(job_name='native',active_processes=0,hard_job_commit_limit_bytes=800,job_cpu_seconds=1.,
                 kernel_peak_job_commit_bytes=1024)
    terminal = tmp_path/'finished.json'
    terminal.write_text(json.dumps(dict(exit_code=0,error=None,job_final=final)),encoding='utf-8')
    points = [dict(job_name='native',sampled_rss_bytes=20,kernel_peak_job_commit_bytes=100,disk_free_bytes=2000),
              dict(job_name='native',sampled_rss_bytes=60,kernel_peak_job_commit_bytes=200,disk_free_bytes=1000)]
    (tmp_path/'ownership.ndjson').write_text(''.join(json.dumps(x)+'\n' for x in points),encoding='utf-8')
    proof = summarize_job(tmp_path)
    assert proof['observed_sampled_process_set_rss_peak_bytes']==60
    assert proof['raw_peak_job_memory_counter_bytes']==1024
    assert not proof['memory_poll_is_hard_bound'] and not proof['raw_job_counter_is_vram']
    assert not proof['raw_job_counter_is_certified_successful_commit_peak']
    final['active_processes']=1
    terminal.write_text(json.dumps(dict(exit_code=0,error=None,job_final=final)),encoding='utf-8')
    with pytest.raises(ValueError,match='closed native Job'):
        summarize_job(tmp_path)
