import copy
import pytest
from scene_ops import apply_operations

def obj(identifier='part'):
    return dict(id=identifier,kind='sphere',location=[0,0,3],rotation=[0,0,0],dimensions=[1,1,1],material='iron',profile=[])

def response(objects):
    return dict(base_revision=0,summary='Create chosen geometry',operations=[dict(action='add',object=o,reason='Match the reference',expected_effect='Visible new geometry') for o in objects])

def test_model_builds_from_empty_scene():
    original={'objects':[]}
    scene,changes=apply_operations(original,response([obj('a'),obj('b'),obj('c')]),0)
    assert original=={'objects':[]} and len(scene['objects'])==3 and len(changes)==3
    assert all(c['before'] is None for c in changes)
    with pytest.raises(ValueError):apply_operations(original,response([obj('a'),obj('b'),obj('c'),obj('d')]),0)

@pytest.mark.parametrize('field,value',[('kind','execute_python'),('material','custom_script'),('dimensions',[1,0,1]),('location',[0,0,float('nan')]),('id','../file'),('profile',[[0,.1],[1,.5]])])
def test_invalid_geometry_rejected(field,value):
    part=obj();part[field]=value
    with pytest.raises(ValueError):apply_operations({'objects':[]},response([part]),0)

def test_lathe_profile_is_model_authored_and_bounded():
    part=obj();part['kind']='lathe';part['profile']=[[0,.2],[.5,.5],[1,.2]]
    scene,_=apply_operations({'objects':[]},response([part]),0)
    assert scene['objects'][0]['profile']==part['profile']
    part['profile']=[[.5,.2],[0,.5]]
    with pytest.raises(ValueError):apply_operations({'objects':[]},response([part]),0)

def test_duplicate_and_stale_scene_edits_blocked():
    with pytest.raises(ValueError):apply_operations({'objects':[]},response([obj(),obj()]),0)
    with pytest.raises(ValueError):apply_operations({'objects':[]},response([obj()]),1)
