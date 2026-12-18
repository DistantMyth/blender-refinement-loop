import argparse
import json
import random
import shutil
import sys
from pathlib import Path
from core import BOUNDS, DEFAULT, TARGET, Store, RunLock, atomic_json, digest, eligible, failed, validate
from model import Model
from rendering import Renderer, exclusive_renderer

def load_config(path):
    cfg = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if 'description_file' in cfg:
        brief_path=Path(cfg['description_file'])
        if not brief_path.is_absolute(): brief_path=Path(path).resolve().parent/brief_path
        cfg['description']=brief_path.read_text(encoding='utf-8-sig')
    if 'description' in cfg:
        from brief import validate_description
        cfg['description']=validate_description(cfg['description'])
    if cfg.get('loop_mode','fresh') not in ('fresh','compare'):
        raise ValueError('loop_mode must be fresh or compare')
    from asset_profiles import configure
    configure(cfg.get('asset', 'chair'))
    if cfg.get('asset') == 'gada' and cfg.get('renderer') == 'mock':
        raise ValueError('Gada requires a real Blender renderer')
    if cfg.get('provider') not in ('mock', 'hydrogen','local'):
        raise ValueError('provider must be hydrogen, local, or mock')
    if cfg.get('provider')=='local':
        from local_model import local_endpoint
        local_endpoint(cfg)
    if cfg['provider'] == 'mock' and cfg.get('renderer') != 'mock':
        # Mock proposal oracle is allowed with Blender to test transport and saved meshes.
        print('Mock agents: parameter oracle, not a visual quality benchmark.', flush=True)
    return cfg

@exclusive_renderer
def initialize(root, config, reference=None):
    store = Store(root)
    if (store.root/'state.json').exists():
        raise ValueError('Run exists; use run to resume')
    renderer = Renderer(config)
    # Render files first, commit state only after success.
    renderer.build(DEFAULT, store.root/'revisions/000000')
    ref = store.root/'reference'
    if reference:
        from PIL import Image
        ref.mkdir(exist_ok=True)
        with Image.open(reference) as image:
            image.convert('RGB').save(ref/'reference_view.png')
    else:
        renderer.build(TARGET, ref)
        renderer.restore(store.root/'revisions/000000/scene.blend')
    state = store.initialize()
    state['synthetic_reference'] = reference is None
    state['mock_renderer'] = config.get('renderer') == 'mock'
    state['provider'] = config['provider']
    state['asset'] = config.get('asset', 'chair')
    store.save(state)
    from brief import description_for,save_description
    save_description(store,description_for(config,store))
    store.event('initialized', synthetic_reference=reference is None, mock=state['mock_renderer'])
    print('Created run:', store.root, flush=True)

def confidence(value):
    return type(value) in (int, float) and 0 <= value <= 1

@exclusive_renderer
def compare_run(root, config, iterations):
    store = Store(root)
    renderer, model = Renderer(config), Model(config, store)
    with RunLock(store.root):
        state = store.load()
        if state.get('asset', 'chair') != config.get('asset', 'chair'):
            raise ValueError('Asset type differs from saved run')
        if state['mock_renderer'] != (config.get('renderer') == 'mock') or state['provider'] != config['provider']:
            raise ValueError('Cannot change mock/live mode within a run; initialize a new run')
        # Recover committed state, including after a crash during a candidate render.
        renderer.restore(store.root/state['checkpoint'])
        state['status'] = 'running'
        store.save(state)
        try:
            for _ in range(iterations):
                if (store.root/'STOP').exists():
                    state['status'] = 'stopped'
                    break
                state['attempt'] += 1
                state['status'] = 'running'
                store.save(state)  # Attempt IDs are never reused after a crash.
                choices = eligible(state)
                if not choices:
                    store.event('cooldown_wait', attempt=state['attempt'])
                    continue
                current = store.root/Path(state['checkpoint']).parent
                images = [('reference', store.root/'reference/reference_view.png'),
                          ('current', current/'reference_view.png'), ('current_side', current/'side_view.png')]
                common = dict(params=state['params'], revision=state['revision'],
                              attempt=state['attempt'], eligible=choices, bounds=BOUNDS)
                forced = None
                if state['rejects'] >= 3:
                    state['supervisor_count'] += 1
                    log = (store.root/'history.jsonl').read_text(encoding='utf-8').splitlines()[-15:]
                    supervision = model.ask('supervisor', {**common, 'last_issue': state.get('last_issue'),
                        'failures':state['failures'], 'cooldown':state['cooldown'], 'history':log}, images)
                    forced = supervision.get('next_issue')
                    if forced not in choices or forced == state.get('last_issue'):
                        forced = next((k for k in choices if k != state.get('last_issue')), None)
                    store.event('supervisor', attempt=state['attempt'], selected=forced, advice=supervision)
                    state['rejects'] = 0
                critique = model.ask('critic', {**common, 'eligible': [forced] if forced else choices}, images)
                issue = critique.get('issue_id')
                if issue is None:
                    state['rejects'] += 1
                    store.event('no_action', attempt=state['attempt'], critique=critique)
                    store.save(state)
                    continue
                if issue not in choices or (forced and issue != forced):
                    state['rejects'] += 1
                    store.event('critic_rejected', issue=issue, reason='Unknown or cooling-down issue')
                    store.save(state)
                    continue
                if not confidence(critique.get('confidence')):
                    raise ValueError('Invalid critic confidence')
                state['last_issue'] = issue
                if critique['confidence'] < 0.6:
                    failed(state, issue)
                    store.event('uncertain', issue=issue, critique=critique)
                    store.save(state)
                    continue
                proposal = model.ask('editor', {**common, 'issue_id':issue, 'critique':critique}, images)
                candidate = store.root/'candidates'/f"{state['attempt']:06d}"
                candidate.mkdir(parents=True, exist_ok=False)
                atomic_json(candidate/'proposal.json', proposal)
                try:
                    params = validate(proposal, state['revision'], state['params'])
                    if proposal['issue_id'] != issue:
                        raise ValueError('Editor changed selected issue')
                    fingerprint = digest(params)
                    if fingerprint in state['seen']:
                        raise ValueError('Previously tested state: oscillation or duplicate')
                except ValueError as exc:
                    failed(state, issue)
                    store.event('proposal_rejected', issue=issue, reason=str(exc), attempt=state['attempt'])
                    store.save(state)
                    print(f"Attempt {state['attempt']}: rejected proposal: {exc}", flush=True)
                    continue
                state['seen'].append(fingerprint)
                store.save(state)
                renderer.build(params, candidate)
                # Stop can never commit an unreviewed candidate.
                if (store.root/'STOP').exists():
                    renderer.restore(store.root/state['checkpoint'])
                    state['status'] = 'stopped'
                    break
                candidate_is_a = bool(random.SystemRandom().getrandbits(1))
                a, b = (candidate, current) if candidate_is_a else (current, candidate)
                context = {}
                if config['provider'] == 'mock':
                    context = {'_A': params if candidate_is_a else state['params'],
                               '_B': state['params'] if candidate_is_a else params}
                review = model.ask('reviewer', context, [
                    ('reference', store.root/'reference/reference_view.png'),
                    ('A', a/'reference_view.png'), ('B', b/'reference_view.png'),
                    ('A_side', a/'side_view.png'), ('B_side', b/'side_view.png')])
                if review.get('winner') not in ('A', 'B', 'tie') or not confidence(review.get('confidence')) or type(review.get('regression')) is not bool:
                    raise ValueError('Invalid reviewer response')
                atomic_json(candidate/'review.json', {'candidate_label': 'A' if candidate_is_a else 'B', **review})
                accepted = (review['winner'] == ('A' if candidate_is_a else 'B')
                            and review['confidence'] >= 0.7 and not review['regression'])
                if (store.root/'STOP').exists():
                    accepted = False
                if accepted:
                    rev = state['revision'] + 1
                    dest = store.root/'revisions'/f'{rev:06d}'
                    # A crash before pointer commit can leave an orphan; preserve it under a unique name.
                    if dest.exists():
                        dest.rename(dest.with_name(dest.name+f"-orphan-{state['attempt']}"))
                    shutil.copytree(candidate, dest)
                    state.update(revision=rev, params=params, checkpoint=f'revisions/{rev:06d}/scene.blend', rejects=0)
                    state['failures'][issue] = 0
                    store.save(state)  # Atomic commit point.
                    store.event('accepted', attempt=state['attempt'], issue=issue, revision=rev, review=review)
                else:
                    renderer.restore(store.root/state['checkpoint'])
                    failed(state, issue)
                    store.save(state)
                    store.event('rolled_back', attempt=state['attempt'], issue=issue, review=review)
                print(f"Attempt {state['attempt']}: {'accepted' if accepted else 'rolled back'}; revision {state['revision']}; issue {issue}", flush=True)
            else:
                state['status'] = 'paused_budget'
        except (Exception, KeyboardInterrupt) as exc:
            state = store.load()  # The disk pointer is authoritative even if commit/event was interrupted.
            state['status'] = 'paused_error' if isinstance(exc, Exception) else 'stopped'
            store.event('paused', error=str(exc), error_type=type(exc).__name__)
            try:
                renderer.restore(store.root/state['checkpoint'])
            except Exception as restore_error:
                store.event('restore_failed', error=str(restore_error))
            store.save(state)
            raise
        finally:
            store.save(state)
        return state

def run(root, config, iterations=None):
    if config.get('loop_mode', 'fresh') == 'compare':
        if iterations is None:
            raise ValueError('Comparison mode requires an explicit iteration budget')
        return compare_run(root, config, iterations)
    from fresh_loop import fresh_run
    return fresh_run(root, config, iterations)

def main():
    p = argparse.ArgumentParser(description='Bounded asset refinement using Hydrogen and Blender MCP')
    p.add_argument('--config', default='config.json')
    sub = p.add_subparsers(dest='command', required=True)
    init = sub.add_parser('init'); init.add_argument('--run', required=True); init.add_argument('--reference')
    brief_args=init.add_mutually_exclusive_group()
    brief_args.add_argument('--description'); brief_args.add_argument('--description-file')
    describe=sub.add_parser('set-description'); describe.add_argument('--run',required=True)
    brief_args=describe.add_mutually_exclusive_group(required=True)
    brief_args.add_argument('--description'); brief_args.add_argument('--description-file')
    loop = sub.add_parser('run'); loop.add_argument('--run', required=True)
    budget = loop.add_mutually_exclusive_group()
    budget.add_argument('--iterations', type=int)
    budget.add_argument('--until-stopped', action='store_true')
    restore = sub.add_parser('restore'); restore.add_argument('--run', required=True); restore.add_argument('--revision', type=int, required=True)
    fork=sub.add_parser('fork'); fork.add_argument('--source-run',required=True); fork.add_argument('--run',required=True)
    for name in ('status', 'stop', 'clear-stop'):
        s = sub.add_parser(name); s.add_argument('--run', required=True)
    sub.add_parser('probe')
    args = p.parse_args()
    if args.command == 'status':
        print(json.dumps(Store(args.run).load(), indent=2)); return
    if args.command in ('stop', 'clear-stop'):
        flag = Path(args.run)/'STOP'
        if args.command == 'stop': flag.touch()
        else: flag.unlink(missing_ok=True)
        return
    supplied_description=getattr(args,'description',None)
    if getattr(args,'description_file',None):
        supplied_description=Path(args.description_file).read_text(encoding='utf-8-sig')
    if args.command=='set-description':
        from brief import set_description
        set_description(args.run,supplied_description)
        return
    cfg = load_config(args.config)
    if supplied_description is not None:
        from brief import validate_description
        cfg['description']=validate_description(supplied_description)
    if args.command == 'init': initialize(args.run, cfg, args.reference)
    elif args.command == 'run':
        if args.iterations is not None and args.iterations < 1: p.error('--iterations must be positive')
        run(args.run, cfg, args.iterations)
    elif args.command == 'restore':
        from fresh_loop import restore_revision
        restore_revision(args.run, cfg, args.revision)
    elif args.command=='fork':
        from fork_run import fork_run
        fork_run(args.source_run,args.run,cfg)
    elif args.command == 'probe':
        from PIL import Image, ImageDraw, ImageFont
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            image = Image.new('RGB', (384,384), '#2452bc')
            draw = ImageDraw.Draw(image)
            try: font = ImageFont.truetype('arial.ttf', 64)
            except OSError: font = ImageFont.load_default(size=64)
            draw.text((40, 140), 'CHAIR', fill='white', font=font)
            path = Path(temp)/'probe.png'; image.save(path)
            answer = Model(cfg, Store(Path(temp)/'log')).ask('probe', {}, [('diagnostic',path)])
            print(json.dumps(answer, indent=2))
            if str(answer.get('word','')).upper() != 'CHAIR' or 'blue' not in str(answer.get('color','')).lower():
                raise RuntimeError('Vision probe failed; do not start refinement')

if __name__ == '__main__':
    try: main()
    except KeyboardInterrupt: sys.exit(130)
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr); sys.exit(1)
