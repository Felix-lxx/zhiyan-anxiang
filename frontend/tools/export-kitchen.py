"""Use Blender -b --disable-autoexec -P tools/export-kitchen.py. The source stays unchanged."""
from pathlib import Path
import sys
import bpy

frontend = Path(__file__).resolve().parents[1]
source = frontend.parent / 'model/厨房火灾/南巷厨房_1994_餐区降噪.blend'
cache = frontend / 'node_modules/.cache/blender-tour'
cache.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
scene = bpy.context.scene
if '--render' in sys.argv or '--plates' in sys.argv:
    (frontend / 'public/assets/blender/renders').mkdir(parents=True, exist_ok=True)
    plates = '--plates' in sys.argv
    if plates:
        # The animated WebGL volume will occupy the wok in the colour pass.
        for collection in scene.collection.children:
            if collection.name.startswith(('08 ', '09 ', '09b')):
                collection.hide_render = True
        for obj in scene.objects:
            if obj.name.startswith('火光'):
                obj.hide_render = False
    scene.frame_set(77)
    scene.render.resolution_x = 2400
    scene.render.resolution_y = 1440
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.use_persistent_data = True
    for view, name in [('01 • 全景', 'kitchen'), ('02 • 炉火', 'stove'), ('03 • 餐区', 'table')]:
        scene.camera = scene.objects[view]
        if plates and name == 'table':
            continue
        png = cache / (name + ('-room.png' if plates else '.png'))
        scene.render.filepath = str(png)
        bpy.ops.render.render(write_still=True)
        png.replace(frontend / 'public/assets/blender/renders' / png.name)
else:
    scene.frame_set(1)
    # glTF cannot encode Mix Shader or two-layer paint. Keep the EEVEE
    # Principled branch and transport the chip colour and mask on UV1.
    # The WebGL shader recombines them with the timber sampled on UV0.
    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        tree = mat.node_tree
        if mat.name.startswith('绿萝叶'):
            output = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.target == 'EEVEE')
            for n in list(tree.nodes):
                if n.type == 'OUTPUT_MATERIAL' and n != output:
                    tree.nodes.remove(n)
            output.target = 'ALL'
            output.is_active_output = True
        if mat.name.startswith('旧红木 · 实色磨损'):
            main = tree.nodes['Principled BSDF']
            timber = tree.nodes['Image Texture']
            chips = tree.nodes['Image Texture.002']
            tree.links.new(timber.outputs['Color'], main.inputs['Base Color'])
            tree.links.new(chips.outputs['Color'], main.inputs['Emission Color'])
            tree.links.new(chips.outputs['Alpha'], main.inputs['Roughness'])
            main.inputs['Emission Strength'].default_value = 1
    for collection in scene.collection.children:
        print('COLLECTION',collection.name,collection.hide_viewport,collection.hide_render,flush=True)
        if collection.name.startswith(('08 ', '09 ')):
            collection.hide_render = True
        if collection.name.startswith('09b'):
            collection.hide_render = False
            collection.hide_viewport = False
    for layer in bpy.context.view_layer.layer_collection.children:
        if layer.name.startswith('09b'):
            layer.exclude = False
            layer.hide_viewport = False
    bpy.ops.export_scene.gltf(filepath=str(cache / 'kitchen.glb'), export_format='GLB',
                              export_cameras=False, export_lights=False, use_renderable=True,
                              export_animations=True, export_animation_mode='SCENE',
                              export_frame_range=True,export_apply=True,
                              export_texcoords=True,export_materials='EXPORT')
