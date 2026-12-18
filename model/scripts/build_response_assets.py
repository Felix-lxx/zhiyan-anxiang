"""Run using Blender in background mode. Optional asset names follow --."""
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from response_parts import MODEL, project_uv  # noqa: E402

ROOT = MODEL / 'workbench-response'
ROOT.mkdir(exist_ok=True)


def export(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.
    if name == 'ambulance':
        from response_ambulance import ambulance
        ambulance()
    elif name in ('gatenorth', 'gatesouth'):
        from response_gate import gate
        gate(name == 'gatenorth')
    else:
        raise ValueError(name)
    for obj in scene.objects:
        if obj.type == 'MESH':
            project_uv(obj.data)
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version = 0
    # Bake system font outlines so the project is portable without distributing font files.
    for obj in list(scene.objects):
        if obj.type == 'FONT':
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.convert(target='MESH')
            project_uv(obj.data)
    for image in bpy.data.images:
        if image.source=='FILE' and image.users and not image.packed_file:
            image.pack()
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / f'{name}.blend'), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(ROOT / f'{name}.glb'), export_format='GLB',
                             export_apply=True, export_yup=True, export_animations=False,
                             export_extras=True, export_image_format='AUTO', export_cameras=False)


requested = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
for asset in requested or ('ambulance', 'gatenorth', 'gatesouth'):
    export(asset)
