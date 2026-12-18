import json
import copy
import pytest
from core import Store, DEFAULT
from controller import initialize,run
from fresh_loop import unpack_edits,restore_revision
from model import Model

def response():
    return dict(proposal=dict(base_revision=0,issue_id='seat_width',operations=[
        dict(type='set_parameter',target='seat_width',value=1.1)]),summary='Narrow the seat',
        change_notes=[dict(target='seat_width',reason='Seat too wide',expected_effect='Narrower silhouette')])

def test_change_report_is_authoritative():
    state=dict(revision=0,params=dict(DEFAULT))
    params,changes=unpack_edits(response(),state,'seat_width')
    assert changes[0]['before']==1.35 and changes[0]['after']==params['seat_width']==1.1
    bad=response(); bad['change_notes'][0]['target']='seat_depth'
    with pytest.raises(ValueError): unpack_edits(bad,state,'seat_width')
    bad=response(); bad['change_notes']=[]
    with pytest.raises(ValueError): unpack_edits(bad,state,'seat_width')

def test_fresh_scrutiny_has_no_history_and_no_quality_gate(tmp_path,monkeypatch):
    cfg=dict(provider='mock',renderer='mock',cycle_delay=0)
    initialize(tmp_path,cfg)
    calls=[]; original=Model.ask
    def spy(self,role,context,images=()):
        calls.append((role,copy.deepcopy(context),[x[0] for x in images]))
        assert role not in ('reviewer','supervisor','critic','editor')
        return original(self,role,context,images)
    monkeypatch.setattr(Model,'ask',spy)
    state=run(tmp_path,cfg,4)
    # Fourth mock edit deliberately worsens geometry. No model quality gate
    # can undo it; it remains inspectable for the operator to restore.
    assert state['revision']==4 and state['status']=='paused_budget'
    assert [x[0] for x in calls]==['scrutiny','improver']*4+['scrutiny']
    for role,context,labels in calls:
        if role=='scrutiny':
            assert set(context)=={'params','bounds','eligible'}
            assert labels==['reference','current','current_side']
    report=json.loads((tmp_path/'latest-changes.json').read_text())
    assert report['to_revision']==4 and report['applied_changes']
    assert (tmp_path/'latest-changes.md').is_file()
    audit=json.loads((tmp_path/'latest-scrutiny.json').read_text())
    assert audit['revision']==4
    restore_revision(tmp_path,cfg,3)
    assert Store(tmp_path).load()['revision']==3
    assert (tmp_path/'revisions/000004/scene.blend').exists()

def test_until_stopped_has_no_agent_completion(tmp_path,monkeypatch):
    cfg=dict(provider='mock',renderer='mock',cycle_delay=0)
    initialize(tmp_path,cfg)
    count=0; original=Model.ask
    def stop_on_third_scrutiny(self,role,context,images=()):
        nonlocal count
        result=original(self,role,context,images)
        if role=='scrutiny':
            count+=1
            if count==3: (tmp_path/'STOP').touch()
        return result
    monkeypatch.setattr(Model,'ask',stop_on_third_scrutiny)
    state=run(tmp_path,cfg,None)
    assert state['status']=='stopped' and state['revision']==2

def test_resume_preserves_existing_scene_and_candidates(tmp_path):
    cfg=dict(provider='mock',renderer='mock',cycle_delay=0)
    initialize(tmp_path,cfg)
    old_checkpoint=(tmp_path/'revisions/000000/scene.blend').read_bytes()
    state=run(tmp_path,cfg,1)
    assert (tmp_path/'revisions/000000/scene.blend').read_bytes()==old_checkpoint
    saved=dict(state['params'])
    state=run(tmp_path,cfg,1)
    assert state['revision']==2
    assert (tmp_path/'candidates/000001/changes.json').exists()
    assert (tmp_path/'state-before-fresh-mode.json').exists()
