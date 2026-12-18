"""Counted generic geometry operations for model-authored scenes."""
import copy,math,re

KINDS=('sphere','cylinder','cone','cube','torus','lathe')
MATERIALS=('gold','iron','ruby','emerald','leather','wood','neutral')
FIELDS={'id','kind','location','rotation','dimensions','material','profile'}

def vector(value,name,low,high):
    if not isinstance(value,list) or len(value)!=3:
        raise ValueError(name+' must have three numbers')
    if any(type(v) not in (int,float) or not math.isfinite(v) or not low<=v<=high for v in value):
        raise ValueError(name+' is outside its numeric bounds')

def validate_object(obj):
    if not isinstance(obj,dict) or set(obj)!=FIELDS:raise ValueError('Object fields do not match schema')
    if not isinstance(obj['id'],str) or not re.fullmatch('[a-z][a-z0-9_]{0,31}',obj['id']):raise ValueError('Invalid object ID')
    if obj['kind'] not in KINDS or obj['material'] not in MATERIALS:raise ValueError('Unknown primitive/material')
    vector(obj['location'],'location',-3,7)
    if not 0<=obj['location'][2]<=7:raise ValueError('Object center Z must be 0..7')
    if any(abs(v)>2.5 for v in obj['location'][:2]):raise ValueError('Object center X/Y must be -2.5..2.5')
    vector(obj['rotation'],'rotation',-360,360)
    vector(obj['dimensions'],'dimensions',.015,6.5)
    profile=obj['profile']
    if obj['kind']=='lathe':
        if not isinstance(profile,list) or not 2<=len(profile)<=16:raise ValueError('Lathe needs 2..16 profile points')
        previous=-float('inf')
        for point in profile:
            if not isinstance(point,list) or len(point)!=2 or any(type(x) not in (int,float) or not math.isfinite(x) for x in point):raise ValueError('Invalid lathe point')
            z,r=point
            if not 0<=z<=1 or not 0<=r<=1 or z<=previous:raise ValueError('Lathe heights must increase in 0..1; radii are 0..1')
            previous=z
        if max(p[1] for p in profile)<=0:raise ValueError('Lathe radii cannot all be zero')
    elif profile!=[]:raise ValueError('Only lathe objects may have a profile')

def apply_operations(scene,response,revision):
    if not isinstance(response,dict) or set(response)!={'base_revision','operations','summary'}:raise ValueError('Scene response fields do not match')
    if type(response['base_revision']) is not int or response['base_revision']!=revision:raise ValueError('Stale scene revision')
    if not isinstance(response['summary'],str) or not response['summary'].strip():raise ValueError('Summary required')
    operations=response['operations']
    if not isinstance(operations,list) or not 1<=len(operations)<=3:raise ValueError('One to three object operations allowed')
    objects={o['id']:copy.deepcopy(o) for o in scene['objects']}
    touched=set();changes=[]
    for op in operations:
        if not isinstance(op,dict) or set(op)!={'action','object','reason','expected_effect'}:raise ValueError('Invalid scene operation')
        if any(not isinstance(op[k],str) or not op[k].strip() for k in ('reason','expected_effect')):raise ValueError('Every operation needs an explanation')
        obj=op['object'];validate_object(obj);identifier=obj['id'];action=op['action']
        if identifier in touched:raise ValueError('Only one operation per object in a round')
        touched.add(identifier);before=copy.deepcopy(objects.get(identifier))
        if action=='add':
            if identifier in objects:raise ValueError('Object ID already exists')
            objects[identifier]=copy.deepcopy(obj)
        elif action=='replace':
            if identifier not in objects or obj==objects[identifier]:raise ValueError('Replacement must change an existing object')
            objects[identifier]=copy.deepcopy(obj)
        elif action=='remove':
            if identifier not in objects:raise ValueError('Cannot remove unknown object')
            del objects[identifier]
        else:raise ValueError('Unknown scene action')
        changes.append(dict(action=action,id=identifier,before=before,after=copy.deepcopy(objects.get(identifier)),reason=op['reason'],expected_effect=op['expected_effect']))
    if len(objects)>24:raise ValueError('This small-model scene is limited to 24 objects; refine existing objects instead')
    return dict(objects=list(objects.values())),changes
