"""Start the upstream add-on without installing it into user preferences."""
import importlib.util
import os
import sys
spec = importlib.util.spec_from_file_location('chair_upstream_blender_mcp', os.environ['CHAIR_ADDON_PATH'])
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
module.register()
original_setting = module.addon_setting
module.addon_setting = lambda name, default=None: int(os.environ.get('CHAIR_MCP_PORT', '9877')) if name == 'port' else original_setting(name, default)
# Server startup API is verified against pinned mcp-for-blender 2.6.7.
import bpy
bpy.ops.blendermcp.start_server()
