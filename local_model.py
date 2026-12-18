"""Stateless vision requests to a loopback OpenAI-compatible llama.cpp server."""
import base64
import io
import json
import time
import urllib.request
import urllib.error
from urllib.parse import urlparse
from PIL import Image
from core import BOUNDS

def object_schema(properties,required=None):
    return dict(type='object',properties=properties,required=required or list(properties),additionalProperties=False)

def response_schema(role):
    text=dict(type='string',minLength=1)
    target=dict(type='string',enum=list(BOUNDS))
    issue=dict(type=['string','null'],enum=[*BOUNDS,None])
    if role=='scene_scrutiny':
        return object_schema(dict(focus=dict(type=['string','null']),evidence=text,confidence=dict(type='number',minimum=0,maximum=1)))
    if role=='scene_improver':
        from scene_ops import KINDS,MATERIALS
        vector=dict(type='array',minItems=3,maxItems=3,items=dict(type='number'))
        obj=object_schema(dict(id=dict(type='string',pattern='^[a-z][a-z0-9_]{0,31}$'),
            kind=dict(type='string',enum=list(KINDS)),location=vector,rotation=vector,dimensions=vector,
            material=dict(type='string',enum=list(MATERIALS)),profile=dict(type='array',maxItems=16,
                items=dict(type='array',minItems=2,maxItems=2,items=dict(type='number')))))
        return object_schema(dict(base_revision=dict(type='integer'),summary=text,operations=dict(type='array',minItems=1,maxItems=3,
            items=object_schema(dict(action=dict(type='string',enum=['add','replace','remove']),object=obj,reason=text,expected_effect=text)))))
    proposal=object_schema(dict(base_revision=dict(type='integer'),issue_id=target,
        operations=dict(type='array',minItems=1,maxItems=3,items=object_schema(dict(
            type=dict(type='string',const='set_parameter'),target=target,value=dict(type='number'))))))
    if role in ('scrutiny','critic'):
        return object_schema(dict(issue_id=issue,evidence=text,confidence=dict(type='number',minimum=0,maximum=1)))
    if role=='improver':
        return object_schema(dict(proposal=proposal,summary=text,change_notes=dict(type='array',minItems=1,maxItems=3,
            items=object_schema(dict(target=target,reason=text,expected_effect=text)))))
    if role=='editor':return proposal
    if role=='probe':return object_schema(dict(color=text,word=text))
    if role=='supervisor':return object_schema(dict(next_issue=issue,reason=text))
    if role=='reviewer':return object_schema(dict(winner=dict(type='string',enum=['A','B','tie']),
        confidence=dict(type='number',minimum=0,maximum=1),regression=dict(type='boolean'),evidence=text))
    raise ValueError('Unsupported local role: '+role)

def local_endpoint(config):
    base=config.get('api_base','http://127.0.0.1:8080/v1').rstrip('/')
    parsed=urlparse(base)
    if parsed.scheme!='http' or parsed.hostname not in ('localhost','127.0.0.1','::1') or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('Local provider requires an HTTP loopback endpoint without credentials/query')
    return base+'/chat/completions'

def prepare_request(config,role,prompt,images,context=None):
    edge=config.get('image_max_edge',512)
    if type(edge) is not int or not 224<=edge<=1024:raise ValueError('image_max_edge must be 224..1024')
    content=[dict(type='text',text=prompt)]
    sizes={}
    for label,path in images:
        with Image.open(path) as original:
            image=original.convert('RGB')
            image.thumbnail((edge,edge),Image.Resampling.LANCZOS)
            sizes[label]=list(image.size)
            buffer=io.BytesIO(); image.save(buffer,format='PNG')
        content.append(dict(type='text',text='Attached image: '+label+'.png'))
        content.append(dict(type='image_url',image_url=dict(url='data:image/png;base64,'+base64.b64encode(buffer.getvalue()).decode())))
    schema=response_schema(role)
    if context is not None and type(context.get('revision')) is int:
        if role in ('scene_improver','editor'):
            schema['properties']['base_revision']['const']=context['revision']
        elif role=='improver':
            schema['properties']['proposal']['properties']['base_revision']['const']=context['revision']
    if role=='scene_improver' and context and context.get('available_primitives'):
        schema['properties']['operations']['items']['properties']['object']['properties']['kind']['enum']=context['available_primitives']
    # Exactly one current user message. No conversation ID, prior assistant
    # responses, tools, or file paths are transmitted to the local model.
    request=dict(model=config['model'],messages=[dict(role='user',content=content)],stream=False,
        temperature=config.get('temperature',.1),max_tokens=config.get('max_tokens',1536),
        cache_prompt=False,response_format=dict(type='json_schema',json_schema=dict(name=role+'_response',strict=True,schema=schema)))
    return request,sizes

def ask_local(config,role,prompt,images,context=None):
    endpoint=local_endpoint(config)
    payload,sizes=prepare_request(config,role,prompt,images,context)
    started=time.perf_counter()
    request=urllib.request.Request(endpoint,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    # Bypass configured HTTP proxies: the endpoint must stay on this computer.
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request,timeout=config.get('model_timeout',300)) as response:
            result=json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'Local model HTTP {exc.code}: '+exc.read(3000).decode(errors='replace')) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError('Local model unavailable: '+str(exc.reason)) from exc
    if result.get('error'):raise RuntimeError('Local model error: '+str(result['error']))
    choice=result['choices'][0]
    if choice.get('finish_reason')=='length':raise ValueError('Local response reached max_tokens; no edit was applied')
    text=choice['message'].get('content')
    if not isinstance(text,str):raise ValueError('Local model returned no text')
    return text,dict(elapsed_seconds=round(time.perf_counter()-started,3),usage=result.get('usage',{}),
        timings=result.get('timings',{}),image_sizes=sizes,endpoint=endpoint,server_model=result.get('model'))
