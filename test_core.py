import copy
import json
import pytest
from core import DEFAULT, BOUNDS, Store, RunLock, digest, eligible, failed, validate
from controller import initialize, run

def proposal(**kw):
    value = dict(base_revision=0, issue_id='seat_width', operations=[dict(type='set_parameter', target='seat_width', value=1.1)])
    value.update(kw)
    return value

def test_bounded_update():
    assert validate(proposal(), 0, DEFAULT)['seat_width'] == 1.1
    assert DEFAULT['seat_width'] == 1.35

@pytest.mark.parametrize('bad', [
    proposal(base_revision=1), proposal(base_revision=True), proposal(extra='code'),
    proposal(issue_id='unknown'), proposal(operations=[]),
    proposal(operations=[dict(type='set_parameter',target='seat_width',value=1.1)]*4),
    proposal(operations=[dict(type='execute',target='seat_width',value=1.1)]),
    proposal(operations=[dict(type='set_parameter',target='seat_width',value=float('nan'))]),
    proposal(operations=[dict(type='set_parameter',target='seat_width',value=True)]),
    proposal(operations=[dict(type='set_parameter',target='seat_width',value=0.5)]),
    proposal(operations=[dict(type='set_parameter',target='seat_width',value=1.35)]),
    proposal(operations=[dict(type='set_parameter',target='seat_width',value=1.1)]*2),
    proposal(operations=[dict(type='set_parameter',target='seat_depth',value=0.9)]),
])
def test_invalid_proposals(bad):
    with pytest.raises(ValueError): validate(bad, 0, DEFAULT)

def test_cooldown(tmp_path):
    s = Store(tmp_path).initialize()
    s['attempt'] = 3
    for _ in range(3): failed(s, 'seat_width')
    assert 'seat_width' not in eligible(s)
    s['attempt'] = 8
    assert 'seat_width' in eligible(s)

def test_lock(tmp_path):
    with RunLock(tmp_path):
        with pytest.raises(RuntimeError):
            with RunLock(tmp_path): pass
    with RunLock(tmp_path): pass

def test_mcp_port_locked_across_runs(tmp_path):
    import tempfile
    from pathlib import Path
    port = 19877
    lockdir = Path(tempfile.gettempdir())/f'chair-refiner-mcp-{port}'
    lockdir.mkdir(exist_ok=True)
    with RunLock(lockdir):
        with pytest.raises(RuntimeError):
            initialize(tmp_path, dict(provider='mock', renderer='mcp', blender_port=port))
    assert not (tmp_path/'state.json').exists()

def test_loop_rollback_resume_stop(tmp_path):
    cfg = dict(provider='mock', renderer='mock', loop_mode='compare')
    initialize(tmp_path, cfg)
    s = run(tmp_path, cfg, 8)
    events = [json.loads(x) for x in (tmp_path/'history.jsonl').read_text().splitlines()]
    assert any(x['kind']=='accepted' for x in events)
    assert any(x['kind']=='rolled_back' for x in events)
    assert (tmp_path/s['checkpoint']).is_file()
    assert s['attempt'] == 8
    (tmp_path/'STOP').touch()
    stopped = run(tmp_path, cfg, 5)
    assert stopped['attempt'] == 8 and stopped['status']=='stopped'
    (tmp_path/'STOP').unlink()
    resumed = run(tmp_path, cfg, 1)
    assert resumed['attempt'] == 9

def test_duplicate_detected(tmp_path, monkeypatch):
    from model import Model
    cfg = dict(provider='mock', renderer='mock', loop_mode='compare')
    initialize(tmp_path, cfg)
    original = Model.mock
    def repeating(self, role, c):
        if role=='critic': return dict(issue_id='seat_width', confidence=1, evidence='test')
        if role=='editor': return proposal(base_revision=c['revision'])
        if role=='reviewer': return dict(winner='tie',confidence=1,regression=False,evidence='test')
        return original(self, role, c)
    monkeypatch.setattr(Model, 'mock', repeating)
    s = run(tmp_path,cfg,5)
    events = [json.loads(x) for x in (tmp_path/'history.jsonl').read_text().splitlines()]
    assert any(x['kind']=='proposal_rejected' and 'Previously tested' in x['reason'] for x in events)
    assert any(x['kind']=='supervisor' for x in events)
    assert s['revision'] == 0

def test_render_failure_restores_committed_pointer(tmp_path, monkeypatch):
    from rendering import Renderer
    cfg = dict(provider='mock', renderer='mock', loop_mode='compare')
    initialize(tmp_path,cfg)
    def crash(*args): raise RuntimeError('simulated render failure')
    monkeypatch.setattr(Renderer, 'build', crash)
    with pytest.raises(RuntimeError): run(tmp_path,cfg,1)
    s=Store(tmp_path).load()
    assert s['revision']==0 and s['params']==DEFAULT and s['status']=='paused_error'
