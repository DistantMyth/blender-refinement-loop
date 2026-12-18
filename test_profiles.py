import json
import pytest
import core
from asset_profiles import configure, GADA_BOUNDS, GADA_DEFAULT
from controller import load_config

def test_gada_profile_enforces_budget_and_restores_chair():
    try:
        configure('gada')
        assert set(core.BOUNDS)==set(GADA_DEFAULT)
        proposal=dict(base_revision=0,issue_id='head_radius',operations=[dict(type='set_parameter',target='head_radius',value=1.05)])
        assert core.validate(proposal,0,core.DEFAULT)['head_radius']==1.05
        proposal['operations'][0]['value']=2
        with pytest.raises(ValueError): core.validate(proposal,0,core.DEFAULT)
    finally:
        configure('chair')
    assert 'seat_width' in core.BOUNDS and 'head_radius' not in core.BOUNDS

def test_unknown_asset_rejected():
    with pytest.raises(ValueError): configure('../../arbitrary.py')

def test_gada_mock_renderer_rejected(tmp_path):
    file=tmp_path/'config.json'
    file.write_text(json.dumps(dict(asset='gada',provider='hydrogen',renderer='mock')))
    try:
        with pytest.raises(ValueError): load_config(file)
    finally:
        configure('chair')
