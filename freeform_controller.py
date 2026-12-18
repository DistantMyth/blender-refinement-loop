"""From-empty-scene local-model construction using counted generic primitives."""
import argparse,json,shutil,sys
from pathlib import Path
from core import Store,RunLock,atomic_json,digest
from brief import save_description
from model import Model
from rendering import Renderer,exclusive_renderer
from scene_ops import apply_operations,KINDS,MATERIALS

def config_for(path):
    config=json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if config.get('provider')!='local':raise ValueError('This from-scratch experiment requires the local provider')
    from local_model import local_endpoint
    local_endpoint(config)
    config['asset']='freeform'
    return config

def images_for(store,state):
    folder=store.root/Path(state['checkpoint']).parent
    return [('reference',store.root/'reference/reference_view.png'),('current',folder/'reference_view.png'),('current_side',folder/'side_view.png')]

@exclusive_renderer
def initialize_empty(root,config,reference,description):
    from PIL import Image
    store=Store(root)
    with RunLock(store.root):
        if (store.root/'state.json').exists():raise ValueError('Run already exists; resume it instead')
        empty={'objects':[]};Renderer(config).build(empty,store.root/'revisions/000000')
        (store.root/'reference').mkdir(exist_ok=True)
        with Image.open(reference) as image:image.convert('RGB').save(store.root/'reference/reference_view.png')
        state=store.initialize(empty)
        state.update(provider='local',asset='freeform',mock_renderer=False,synthetic_reference=False,creation='empty_scene',loop_mode='fresh')
        store.save(state);save_description(store,description)
        store.event('empty_scene_initialized',asset_objects=0,template='none',tools=list(KINDS))
    print('Initialized empty scene: zero asset objects; no preset geometry.')

def write_changes(folder,revision,response,changes):
    report=dict(revision=revision,summary=response['summary'],applied_changes=changes)
    atomic_json(folder/'changes.json',report)
    lines=[f'# Model-authored changes — revision {revision}','',response['summary'],'']
    for change in changes:
        lines += [f"## {change['action']}: {change['id']}",'',change['reason'],'',
            'Expected visible effect: '+change['expected_effect'],'','Controller-applied object specification:','',
            '```json',json.dumps(change['after'],indent=2),'```','']
    (folder/'changes.md').write_text('\n'.join(lines),encoding='utf-8')
    return report

@exclusive_renderer
def run(root,config,iterations):
    store=Store(root);renderer=Renderer(config);model=Model(config,store)
    with RunLock(store.root):
        state=store.load()
        if state.get('asset')!='freeform':raise ValueError('This run is not a model-authored freeform scene')
        renderer.restore(store.root/state['checkpoint'])
        state['status']='running';store.save(state);count=0
        try:
            while not (store.root/'STOP').exists():
                # Only the current geometry and fixed tool vocabulary are sent.
                primitives=list(KINDS) if config.get('allow_lathe',False) else [k for k in KINDS if k!='lathe']
                context=dict(current_objects=state['params']['objects'],available_primitives=primitives,available_materials=list(MATERIALS))
                scrutiny=model.ask('scene_scrutiny',context,images_for(store,state))
                if type(scrutiny.get('confidence')) not in (int,float) or not 0<=scrutiny['confidence']<=1:
                    raise ValueError('Invalid scene scrutiny confidence')
                atomic_json(store.root/'latest-scrutiny.json',dict(revision=state['revision'],response=scrutiny))
                store.event('fresh_scene_scrutiny',revision=state['revision'],response=scrutiny)
                if (store.root/'STOP').exists():break
                if iterations is not None and count>=iterations:
                    state['status']='paused_budget';break
                count+=1;state['attempt']+=1;store.save(state)
                if not scrutiny.get('focus') or scrutiny['confidence']<.6:continue
                response=model.ask('scene_improver',{**context,'revision':state['revision'],'scrutiny':scrutiny},images_for(store,state))
                if (store.root/'STOP').exists():break
                candidate=store.root/'candidates'/f"{state['attempt']:06d}"
                candidate.mkdir(parents=True,exist_ok=False);atomic_json(candidate/'improver-response.json',response)
                try:
                    scene,changes=apply_operations(state['params'],response,state['revision'])
                    fingerprint=digest(scene)
                    if fingerprint in state['seen']:raise ValueError('Repeated scene state blocked')
                except ValueError as exc:
                    store.event('proposal_rejected',attempt=state['attempt'],reason=str(exc))
                    print(f"Attempt {state['attempt']}: blocked: {exc}",flush=True);continue
                state['seen'].append(fingerprint);store.save(state)
                renderer.build(scene,candidate)
                if (store.root/'STOP').exists():renderer.restore(store.root/state['checkpoint']);break
                revision=max(int(p.name) for p in (store.root/'revisions').iterdir() if p.is_dir() and p.name.isdigit())+1
                report=write_changes(candidate,revision,response,changes)
                target=store.root/'revisions'/f'{revision:06d}';shutil.copytree(candidate,target)
                state.update(params=scene,revision=revision,checkpoint=f'revisions/{revision:06d}/scene.blend')
                store.save(state);atomic_json(store.root/'latest-changes.json',report)
                shutil.copyfile(target/'changes.md',store.root/'latest-changes.md')
                store.event('applied_scene_changes',revision=revision,operations=changes)
                print(f"Revision {revision}: {len(scene['objects'])} model-authored objects; "+', '.join(c['action']+' '+c['id'] for c in changes),flush=True)
            else:state['status']='stopped'
            if (store.root/'STOP').exists():state['status']='stopped'
        except (Exception,KeyboardInterrupt) as exc:
            state=store.load();state['status']='paused_error' if isinstance(exc,Exception) else 'stopped'
            store.event('paused',error=str(exc))
            try:renderer.restore(store.root/state['checkpoint'])
            except Exception as restore_error:store.event('restore_failed',error=str(restore_error))
            store.save(state);raise
        finally:store.save(state)
    return state

def main():
    parser=argparse.ArgumentParser(description='Local model creates a scene from scratch; no asset template')
    parser.add_argument('--config',default='config.local.json')
    sub=parser.add_subparsers(dest='command',required=True)
    init=sub.add_parser('init');init.add_argument('--run',required=True);init.add_argument('--reference',required=True);init.add_argument('--description-file',required=True)
    loop=sub.add_parser('run');loop.add_argument('--run',required=True);loop.add_argument('--iterations',type=int)
    for command in ('status','stop','clear-stop'):
        arg=sub.add_parser(command);arg.add_argument('--run',required=True)
    args=parser.parse_args()
    if args.command=='status':print(json.dumps(Store(args.run).load(),indent=2));return
    if args.command in ('stop','clear-stop'):
        flag=Path(args.run)/'STOP'
        if args.command=='stop':flag.touch()
        else:flag.unlink(missing_ok=True)
        return
    config=config_for(args.config)
    if args.command=='init':initialize_empty(args.run,config,args.reference,Path(args.description_file).read_text(encoding='utf-8-sig'))
    else:
        if args.iterations is not None and args.iterations<1:parser.error('--iterations must be positive')
        run(args.run,config,args.iterations)

if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:sys.exit(130)
    except Exception as exc:print('ERROR: '+str(exc),file=sys.stderr);sys.exit(1)
