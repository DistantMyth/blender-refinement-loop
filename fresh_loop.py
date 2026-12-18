"""Memoryless scrutiny -> bounded improvement -> new memoryless scrutiny.

The operator decides when to stop. Model quality judgments never accept, reject,
or finish this loop. Invalid operations and render failures remain blocked.
"""
import json
import shutil
import time
from pathlib import Path
from core import BOUNDS, Store, RunLock, atomic_json, digest, eligible, failed, validate
from model import Model
from rendering import Renderer, exclusive_renderer

def image_inputs(store, state):
    current = store.root/Path(state['checkpoint']).parent
    return [('reference',store.root/'reference/reference_view.png'),
            ('current',current/'reference_view.png'),('current_side',current/'side_view.png')]

def scrutinize(model, store, state):
    # Deliberately no revision, iteration, history, changes, comparisons, or
    # previous-agent prose. Only the current scene and original reference.
    context = dict(params=dict(state['params']), bounds=dict(BOUNDS), eligible=list(BOUNDS))
    scrutiny = model.ask('scrutiny', context, image_inputs(store,state))
    if scrutiny.get('issue_id') not in (None,*BOUNDS):
        raise ValueError('Scrutiny selected an unknown parameter')
    confidence = scrutiny.get('confidence')
    if type(confidence) not in (int,float) or not 0<=confidence<=1:
        raise ValueError('Invalid scrutiny confidence')
    if not isinstance(scrutiny.get('evidence'),str) or not scrutiny['evidence'].strip():
        raise ValueError('Scrutiny must state concrete evidence')
    record = dict(revision=state['revision'],response=scrutiny)
    atomic_json(store.root/'latest-scrutiny.json',record)
    store.event('fresh_scrutiny',**record)
    return scrutiny

def unpack_edits(response, state, issue):
    if not isinstance(response,dict) or set(response)!={'proposal','change_notes','summary'}:
        raise ValueError('Improver must return proposal, change_notes, and summary')
    proposal=response['proposal']
    params=validate(proposal,state['revision'],state['params'])
    if proposal['issue_id']!=issue:
        raise ValueError('Improver changed selected issue')
    notes=response['change_notes']
    targets={op['target'] for op in proposal['operations']}
    if not isinstance(notes,list) or len(notes)!=len(targets):
        raise ValueError('Exactly one explanatory note per operation required')
    seen=set()
    for note in notes:
        if not isinstance(note,dict) or set(note)!={'target','reason','expected_effect'}:
            raise ValueError('Each change note needs target, reason, expected_effect')
        if note['target'] not in targets or note['target'] in seen:
            raise ValueError('Change notes do not match operations')
        if any(not isinstance(note[k],str) or not note[k].strip() for k in ('reason','expected_effect')):
            raise ValueError('Explanatory notes cannot be empty')
        seen.add(note['target'])
    if not isinstance(response['summary'],str) or not response['summary'].strip():
        raise ValueError('Improver summary cannot be empty')
    changes=[dict(target=n['target'],before=state['params'][n['target']],after=params[n['target']],
                  reason=n['reason'],expected_effect=n['expected_effect']) for n in notes]
    return params,changes

def write_report(candidate, attempt, before_revision, revision, response, changes):
    report=dict(attempt=attempt,from_revision=before_revision,to_revision=revision,
                improver_summary=response['summary'],applied_changes=changes,
                verified='Parameter values were applied by trusted code and rendered successfully.',
                visual_improvement='Not asserted; the next fresh scrutiny independently assesses the current scene.')
    atomic_json(candidate/'changes.json',report)
    lines=[f'# Applied changes — revision {revision}', '',response['summary'],'',
           '| Parameter | Before | After | Reason | Expected effect |',
           '| --- | ---: | ---: | --- | --- |']
    clean=lambda s:str(s).replace('|','/').replace('\n',' ')
    for c in changes:
        lines.append('| '+' | '.join(clean(c[k]) for k in ('target','before','after','reason','expected_effect'))+' |')
    lines += ['',report['verified'],report['visual_improvement'],'']
    (candidate/'changes.md').write_text('\n'.join(lines),encoding='utf-8')
    return report

@exclusive_renderer
def fresh_run(root, config, iterations=None):
    store=Store(root); renderer=Renderer(config); model=Model(config,store)
    with RunLock(store.root):
        state=store.load()
        if state.get('asset','chair')!=config.get('asset','chair') or state['provider']!=config['provider'] or state['mock_renderer']!=(config.get('renderer')=='mock'):
            raise ValueError('Saved run asset/provider/render mode differs from config')
        renderer.restore(store.root/state['checkpoint'])
        if state.get('loop_mode')!='fresh':
            atomic_json(store.root/'state-before-fresh-mode.json',state)
            accepted=[]
            for path in (store.root/'revisions').glob('[0-9]*/parameters.json'):
                accepted.append(digest(json.loads(path.read_text(encoding='utf-8'))))
            # Old visual ties are not technical failures. They may be tried
            # again under the operator-controlled policy; accepted cycles stay blocked.
            state.update(seen=list(dict.fromkeys(accepted+[digest(state['params'])])),failures={},cooldown={},rejects=0)
            store.event('mode_changed',to='fresh',preserved_revision=state['revision'])
        store.event('fresh_loop_started',starting_revision=state['revision'],budget=iterations)
        state.update(status='running',loop_mode='fresh'); store.save(state)
        count=0
        try:
            while not (store.root/'STOP').exists():
                scrutiny=scrutinize(model,store,state)
                if (store.root/'STOP').exists(): break
                # An optional operator budget ends AFTER fresh scrutiny of the
                # last applied scene, never because an agent declared it done.
                if iterations is not None and count>=iterations:
                    state['status']='paused_budget'; break
                count+=1; state['attempt']+=1; store.save(state)
                issue=scrutiny.get('issue_id')
                if issue is None or scrutiny['confidence']<.6:
                    store.event('no_action',attempt=state['attempt'],scrutiny=scrutiny)
                    store.save(state)
                    time.sleep(config.get('cycle_delay',1)); continue
                if issue not in eligible(state):
                    store.event('cooldown_skipped',attempt=state['attempt'],issue=issue)
                    time.sleep(config.get('cycle_delay',1)); continue
                state['last_issue']=issue
                response=model.ask('improver',dict(params=dict(state['params']),revision=state['revision'],
                    attempt=state['attempt'],bounds=dict(BOUNDS),issue_id=issue,scrutiny=scrutiny),image_inputs(store,state))
                if (store.root/'STOP').exists(): break
                candidate=store.root/'candidates'/f"{state['attempt']:06d}"
                candidate.mkdir(parents=True,exist_ok=False)
                atomic_json(candidate/'improver-response.json',response)
                try:
                    params,changes=unpack_edits(response,state,issue)
                    fingerprint=digest(params)
                    if fingerprint in state['seen']:
                        raise ValueError('Previously tested parameter state; duplicate/oscillation blocked')
                except ValueError as exc:
                    failed(state,issue); store.save(state)
                    store.event('proposal_rejected',attempt=state['attempt'],issue=issue,reason=str(exc))
                    print(f"Attempt {state['attempt']}: blocked invalid proposal: {exc}",flush=True)
                    continue
                state['seen'].append(fingerprint); store.save(state)
                renderer.build(params,candidate)
                if (store.root/'STOP').exists():
                    renderer.restore(store.root/state['checkpoint']); break
                old=state['revision']
                existing=[int(p.name) for p in (store.root/'revisions').iterdir() if p.is_dir() and p.name.isdigit()]
                revision=max(existing+[old])+1
                report=write_report(candidate,state['attempt'],old,revision,response,changes)
                dest=store.root/'revisions'/f'{revision:06d}'
                shutil.copytree(candidate,dest)
                state.update(revision=revision,params=params,checkpoint=f'revisions/{revision:06d}/scene.blend',rejects=0)
                state['failures'][issue]=0
                store.save(state)
                atomic_json(store.root/'latest-changes.json',report)
                shutil.copyfile(dest/'changes.md',store.root/'latest-changes.md')
                store.event('applied',attempt=state['attempt'],revision=revision,changes=changes)
                print(f"Attempt {state['attempt']}: applied revision {revision}",flush=True)
                for c in changes: print(f"  {c['target']}: {c['before']} -> {c['after']} — {c['reason']}",flush=True)
            else:
                state['status']='stopped'
            if (store.root/'STOP').exists(): state['status']='stopped'
        except (Exception,KeyboardInterrupt) as exc:
            state=store.load(); state['status']='paused_error' if isinstance(exc,Exception) else 'stopped'
            store.event('paused',error=str(exc),error_type=type(exc).__name__)
            try: renderer.restore(store.root/state['checkpoint'])
            except Exception as restore_error: store.event('restore_failed',error=str(restore_error))
            store.save(state); raise
        finally:
            store.save(state)
        return state

@exclusive_renderer
def restore_revision(root,config,revision):
    store=Store(root)
    with RunLock(store.root):
        state=store.load(); folder=store.root/'revisions'/f'{revision:06d}'
        if revision<0 or not (folder/'scene.blend').is_file(): raise ValueError('Unknown saved revision')
        params=json.loads((folder/'parameters.json').read_text(encoding='utf-8'))
        Renderer(config).restore(folder/'scene.blend')
        old=state['revision']; state.update(revision=revision,params=params,
            checkpoint=f'revisions/{revision:06d}/scene.blend',status='paused_operator_restore')
        store.save(state); store.event('operator_restore',from_revision=old,to_revision=revision)
        print(f'Restored revision {revision}; all later revisions remain saved.')
