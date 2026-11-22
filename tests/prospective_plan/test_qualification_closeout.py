from pathlib import Path
import sys

import pytest


sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/prospective_plan'))
import qualification_closeout as closeout


def test_closeout_rejects_live_native_job_without_writing(tmp_path,monkeypatch):
    monkeypatch.setattr(closeout,'snapshot',lambda *a,**kw: {'batches':[{'native_job':{'active':1}}]})
    destination = tmp_path/'report'
    with pytest.raises(ValueError,match='still has active'):
        closeout.closeout(tmp_path,destination)
    assert not destination.exists()


def test_replay_links_preserve_the_early_and_later_paths(tmp_path):
    root = tmp_path/'output'
    assert closeout.replay_path(1,root/'archived/first_block')==root/'archived/first-block-replay.json'
    assert closeout.replay_path(2,root/'gaussian-corner-02-results-01')==root/'gaussian-corner-02-execution-01/replay.json'
    assert (closeout.replay_path(31,root/'longest-qualification-campaign-01/batch-31/results') ==
            root/'longest-qualification-campaign-01/batch-31/replay.json')
