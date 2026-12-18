"""Trusted rendering backends: official MCP, Blender executable, and labeled mock."""
import asyncio
import json
import os
import subprocess
from contextlib import AsyncExitStack
from contextlib import nullcontext
from functools import wraps
import tempfile
from pathlib import Path
from core import atomic_json

SCRIPT = Path(__file__).with_name('chair_scene.py').resolve()

def exclusive_renderer(function):
    @wraps(function)
    def wrapped(root, config, *args, **kwargs):
        from core import RunLock
        if config.get('renderer') == 'mcp':
            lockdir = Path(tempfile.gettempdir())/('chair-refiner-mcp-'+str(config.get('blender_port', 9877)))
            lockdir.mkdir(exist_ok=True)
            lock = RunLock(lockdir)
        else:
            lock = nullcontext()
        with lock:
            return function(root, config, *args, **kwargs)
    return wrapped

class Renderer:
    def __init__(self, config):
        self.config = config
        self.mode = config.get('renderer', 'mcp')

    def build(self, params, out):
        script = Path(__file__).with_name({'chair':'chair_scene.py','gada':'gada_scene.py','freeform':'freeform_scene.py'}[self.config.get('asset','chair')]).resolve()
        out = Path(out).resolve()
        out.mkdir(parents=True, exist_ok=True)
        atomic_json(out/'parameters.json', params)
        if self.mode == 'mock':
            from PIL import Image, ImageDraw
            for name in ('reference_view', 'side_view'):
                im = Image.new('RGB', (384, 384), '#e5e8eb')
                d = ImageDraw.Draw(im)
                w, h, bh = params['seat_width']*100, params['seat_height']*100, params['back_height']*100
                x, y = 192-w/2, 320-h
                d.rectangle((x, y, x+w, y+params['seat_thickness']*100), fill='#985d31')
                for lx in (x, x+w-params['leg_thickness']*100):
                    d.rectangle((lx, y, lx+params['leg_thickness']*100, 320), fill='#784722')
                d.rectangle((192-params['back_width']*50, y-bh, 192+params['back_width']*50, y-bh+8), fill='#985d31')
                for lx in (192-params['back_width']*50, 192+params['back_width']*50-8):
                    d.rectangle((lx, y-bh, lx+8, y), fill='#985d31')
                d.text((10, 10), 'MOCK - policy testing only', fill='black')
                im.save(out/(name+'.png'))
            (out/'scene.blend').write_text('MOCK PLACEHOLDER; NOT A BLENDER FILE')
            atomic_json(out/'validation.json', {'valid': True, 'mock': True})
        elif self.mode == 'blender':
            cmd = [self.config['blender_exe'], '--background', '--factory-startup',
                   '--python', str(script), '--', str(out/'parameters.json'), str(out)]
            with (out/'blender.log').open('w', encoding='utf-8') as log:
                subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True,
                               timeout=self.config.get('render_timeout', 600))
        elif self.mode == 'mcp':
            source = script.read_text(encoding='utf-8').split("if __name__ == '__main__':")[0]
            # Both source and interpolation are controller-owned, never model text.
            code = source + '\nbuild(' + repr(params) + ', ' + repr(str(out)) + ')\n'
            asyncio.run(self._mcp(code, out/'mcp.log'))
        else:
            raise ValueError('Unknown renderer')
        for name in ('scene.blend', 'reference_view.png', 'side_view.png', 'validation.json'):
            if not (out/name).is_file():
                raise RuntimeError('Render missing '+name)
        if json.loads((out/'validation.json').read_text())['valid'] is not True:
            raise RuntimeError('Invalid scene')

    async def _mcp(self, code, log_path):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        import datetime
        cfg = self.config
        command = cfg['mcp_command']
        env = dict(os.environ, BLENDER_HOST='localhost',
                   BLENDER_PORT=str(cfg.get('blender_port', 9877)), BLENDERMCP_NO_UPDATE_CHECK='1',
                   BLENDER_MCP_DISABLE_TELEMETRY='1')
        async with AsyncExitStack() as stack:
            errlog = stack.enter_context(Path(log_path).open('a', encoding='utf-8'))
            streams = await stack.enter_async_context(stdio_client(StdioServerParameters(command=command[0], args=command[1:], env=env), errlog=errlog))
            session = await stack.enter_async_context(ClientSession(*streams, read_timeout_seconds=datetime.timedelta(seconds=cfg.get('render_timeout', 600))))
            await session.initialize()
            result = await session.call_tool('execute_blender_code', {'code': code,
                'user_prompt': 'Build and refine the reference asset using bounded parameter changes and saved revisions.'})
            text = '\n'.join(getattr(c, 'text', '') for c in result.content)
            if result.isError or 'Error executing code' in text or 'Rejected by safe mode' in text:
                raise RuntimeError(text)

    def restore(self, checkpoint):
        if self.mode == 'mcp':
            checkpoint = Path(checkpoint).resolve()
            asyncio.run(self._mcp('import bpy\nbpy.ops.wm.open_mainfile(filepath='+repr(str(checkpoint))+')', checkpoint.parents[2]/'mcp-restore.log'))
        # Background Blender is isolated per candidate; no persistent scene to undo.
