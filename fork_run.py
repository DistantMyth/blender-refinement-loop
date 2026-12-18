"""Fork a committed scene for another model without rebuilding or resetting it."""
import shutil
from core import Store,RunLock
from brief import description_for,save_description

def fork_run(source_root,target_root,config):
    source=Store(source_root); target=Store(target_root)
    if source.root==target.root:raise ValueError('Fork must use a different run folder')
    with RunLock(source.root),RunLock(target.root):
        if (target.root/'state.json').exists():raise ValueError('Target run already exists')
        original=source.load()
        if original.get('asset','chair')!=config.get('asset','chair'):
            raise ValueError('Fork asset must match source')
        if original['mock_renderer']!=(config.get('renderer')=='mock'):
            raise ValueError('Cannot fork between mock and real scenes')
        current=(source.root/original['checkpoint']).parent
        baseline=target.root/'revisions/000000';baseline.mkdir(parents=True,exist_ok=True)
        for name in ('scene.blend','parameters.json','reference_view.png','side_view.png','validation.json'):
            shutil.copyfile(current/name,baseline/name)
        shutil.copytree(source.root/'reference',target.root/'reference',dirs_exist_ok=True)
        state=target.initialize(original['params'])
        state.update(provider=config['provider'],asset=original.get('asset','chair'),
            mock_renderer=original['mock_renderer'],synthetic_reference=original['synthetic_reference'],
            forked_from_revision=original['revision'],forked_from_run=source.root.name)
        target.save(state)
        save_description(target,description_for(config,source))
        target.event('forked',source_run=source.root.name,source_revision=original['revision'])
    print(f"Forked revision {original['revision']} without rebuilding: {target.root}")
