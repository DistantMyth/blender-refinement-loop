import json
from pathlib import Path
import pytest
from PIL import Image
from local_model import local_endpoint,prepare_request,response_schema
from controller import initialize
from fork_run import fork_run
from core import Store
from brief import description_for

def test_local_request_has_native_images_and_no_history(tmp_path):
    path=tmp_path/'image.png'; Image.new('RGB',(1086,1448),'blue').save(path)
    config=dict(model='local-test',image_max_edge=512)
    request,sizes=prepare_request(config,'scrutiny','Shared description and current scene',[('reference',path),('current',path)])
    assert len(request['messages'])==1
    content=request['messages'][0]['content']
    image_items=[x for x in content if x['type']=='image_url']
    assert len(image_items)==2 and all(x['image_url']['url'].startswith('data:image/png;base64,') for x in image_items)
    assert sizes['reference']==[384,512]
    assert 'tools' not in request and request['cache_prompt'] is False
    assert request['response_format']['type']=='json_schema'
    assert str(path) not in json.dumps(request)

@pytest.mark.parametrize('url',['https://api.example.com/v1','http://192.168.1.3:8080/v1','http://user:secret@localhost/v1','http://localhost/v1?remote=true'])
def test_local_provider_rejects_remote_endpoints(url):
    with pytest.raises(ValueError):local_endpoint(dict(api_base=url))

def test_schemas_cover_all_roles():
    from jsonschema.validators import Draft202012Validator
    for role in ('scrutiny','improver','probe','critic','editor','reviewer','supervisor','scene_scrutiny','scene_improver'):
        schema=response_schema(role)
        Draft202012Validator.check_schema(schema)
    assert response_schema('improver')['properties']['proposal']['properties']['operations']['maxItems']==3

def test_revision_metadata_is_constrained_not_guessed():
    for role in ('improver','scene_improver','editor'):
        request,_=prepare_request(dict(model='test'),role,'prompt',[],dict(revision=7))
        schema=request['response_format']['json_schema']['schema']
        if role=='improver':schema=schema['properties']['proposal']
        assert schema['properties']['base_revision']['const']==7

def test_fork_preserves_committed_scene_and_brief(tmp_path):
    source=tmp_path/'source';target=tmp_path/'target'
    cfg=dict(provider='mock',renderer='mock',description='A specific chair to preserve.')
    initialize(source,cfg)
    before=Store(source).load()
    fork_run(source,target,cfg)
    after=Store(source).load(); forked=Store(target).load()
    assert before==after
    assert (source/before['checkpoint']).read_bytes()==(target/forked['checkpoint']).read_bytes()
    assert forked['params']==before['params']
    assert description_for(cfg,Store(target))=='A specific chair to preserve.'
    with pytest.raises(ValueError):fork_run(source,target,cfg)
