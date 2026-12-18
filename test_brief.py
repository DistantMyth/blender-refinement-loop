import json
import pytest
from brief import description_for,set_description,validate_description
from controller import initialize,load_config,run
from core import Store
from model import Model

def test_description_pinned_and_update_preserves_scene(tmp_path):
    config=dict(provider='mock',renderer='mock',description='A sturdy oak chair.')
    initialize(tmp_path,config)
    before=Store(tmp_path).load()
    checkpoint=tmp_path/before['checkpoint']; original=checkpoint.read_bytes()
    assert description_for(dict(description='Changed config'),Store(tmp_path))=='A sturdy oak chair.'
    set_description(tmp_path,'A weathered wooden throne with a straight back.')
    assert Store(tmp_path).load()==before
    assert checkpoint.read_bytes()==original
    assert description_for(config,Store(tmp_path)).startswith('A weathered')

def test_every_agent_receives_description(tmp_path,monkeypatch):
    cfg=dict(provider='mock',renderer='mock',description='A specific test chair.')
    initialize(tmp_path,cfg)
    seen=[]
    def record(self,role,context):
        seen.append((role,context)); return {}
    monkeypatch.setattr(Model,'mock',record)
    model=Model(cfg,Store(tmp_path))
    for role in ('scrutiny','improver','critic','editor','reviewer','supervisor','probe'):
        model.ask(role,{'example':'value'})
    assert len(seen)==7
    assert all(c['project_description']=='A specific test chair.' for _,c in seen)
    assert all(set(c)=={'example','project_description'} for _,c in seen)

def test_description_file_relative_to_config_and_bom(tmp_path):
    (tmp_path/'goal.txt').write_text('A chair with a tall back.',encoding='utf-8-sig')
    (tmp_path/'config.json').write_text(json.dumps(dict(provider='mock',renderer='mock',description_file='goal.txt')),encoding='utf-8-sig')
    assert load_config(tmp_path/'config.json')['description']=='A chair with a tall back.'

@pytest.mark.parametrize('text',['','  ',None,12,'x'*20001])
def test_invalid_description(text):
    with pytest.raises(ValueError): validate_description(text)
