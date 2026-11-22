import json
from pathlib import Path
import sys

import pytest


sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/prospective_plan'))
from qualification_progress import ledger_snapshot, locations, snapshot
from qualification_batches import batches
import qualification_progress as progress


def test_reads_only_complete_appends_and_separates_unknown_cost(tmp_path):
    ledger = tmp_path/'ledger.jsonl'
    row = dict(task_id='one', attempt=1, elapsed_seconds=3., status='failed', reason='preserved')
    ledger.write_bytes(json.dumps(row).encode()+b'\n{"task_id":')
    state = ledger_snapshot(ledger,{'one','two'})
    assert state['unterminated_tail'] and state['elapsed']==3
    assert set(state['rows'])=={'one'}
    assert ledger_snapshot(tmp_path/'missing',{'one'})['elapsed'] is None
    with pytest.raises(ValueError,match='Unexpected task'):
        ledger_snapshot(ledger,{'two'})


def test_all_880_rows_are_kept_even_with_an_unsealed_attempt(tmp_path):
    _,folder,_ = list(locations(tmp_path))[1]
    folder.mkdir(parents=True)
    keys = batches()[1]['task_ids']
    row = dict(task_id=keys[0],attempt=1,elapsed_seconds=2.,status='completed',reason='')
    (folder/'qualification_ledger.jsonl').write_bytes(json.dumps(row).encode()+b'\n')
    (folder/('attempt-'+keys[1])).mkdir()
    report = snapshot(tmp_path)
    assert report['counts']==dict(completed=1,attempt_without_ledger_terminal=1,not_started=878)
    assert report['tasks'][keys[0]]['first_terminal']=='completed'
    assert len(report['batches'])==31 and report['formal_held_out_calls']==0


def test_retries_observation_when_terminal_append_arrives_between_reads(tmp_path,monkeypatch):
    ledger=tmp_path/'qualification_ledger.jsonl'
    ledger.touch()
    calls=[]
    def advance(owner, observe):
        calls.append(True)
        if len(calls)==1:
            row=dict(task_id='one',attempt=1,status='completed',elapsed_seconds=2.,reason='')
            ledger.write_text(json.dumps(row)+'\n',encoding='utf-8')
        return None
    monkeypatch.setattr(progress,'native_observation',advance)
    original,native,folders,stable=progress.observe_batch(tmp_path,None,{'one'},True)
    assert stable and len(calls)==2 and original['rows']['one'][0]['status']=='completed'
