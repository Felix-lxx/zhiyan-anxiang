"""Render native sources for fit/finish checks. Blender -b -P ... -- [views]."""
from math import radians
from pathlib import Path
import os
import sys

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
DEST = Path(os.environ.get('RESPONSE_RENDERS', ROOT / 'images' / '联合演练'))
DEST.mkdir(parents=True, exist_ok=True)
DRAFT = os.environ.get('RESPONSE_DRAFT') == '1'
VIEWS = {
    'van': ('ambulance',(-6.71,7.33,3.99),(0,.14,1.34),55),
    'front': ('ambulance',(.112,8.731,1.711),(0,1.23,1.421),48),
    'lamps': ('ambulance',(-1.866,4.562,1.693),(-.421,2.241,1.019),67),
    'street': ('ambulance',(-6.494,6.781,2.38),(0,.132,1.257),57),
    'side': ('ambulance',(10.,-.42,2.47),(0,0,1.43),57),
    'open': ('ambulance',(-2.06,-9.422,2.92),(0,-1.287,1.434),60),
    'lightbar': ('ambulance',(-2.518,1.525,3.596),(0,.122,2.622),63),
    'gatenorth': ('gatenorth',(-6.,-22.,6.1),(.19,0,2.77),46),
    'gatesouth': ('gatesouth',(6.,-22.,6.1),(.21,0,2.77),46),
    'folded': ('gatesouth',(1.877,-6.49,1.97),(5.244,-.78,1.104),63),
    'booth': ('gatenorth',(3.93,-5.739,2.2),(6.14,0,1.458),68),
}


def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()


def area(location, target, size, watts, tint):
    data = bpy.data.lights.new(name='柔光箱',type='AREA')
    data.energy, data.size, data.color = watts, size, tint
    data.shape = 'DISK'
    obj = bpy.data.objects.new(data.name,data)
    bpy.context.collection.objects.link(obj)
    obj.location=location
    aim(obj,target)


def render(view):
    asset, location, target, lens = VIEWS[view]
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'workbench-response' / f'{asset}.blend'))
    van = asset == 'ambulance'
    scene = bpy.context.scene
    if view=='open':
        for hand, side in (('left',-1),('right',1)):
            bpy.data.objects['door-'+hand].rotation_euler.z = radians(82*side)
        area((0,-1.31,2.46),(0,-1.31,0),1.,32,(.87,.93,1))
    if not van:
        area((6.19,.446,2.536),(6.19,.446,.22),1.,56,(1,.851,.615))
    bpy.ops.mesh.primitive_plane_add(size=650,location=(0,0,-.0004))
    mat = bpy.data.materials.new('灰色检验地坪')
    mat.use_nodes = True
    shader = mat.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value=(.158,.191,.204,1)
    shader.inputs['Roughness'].default_value=.643
    bpy.context.object.data.materials.append(mat)
    scene.world = bpy.data.worlds.new('漫射天光')
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes['Background']
    sky.inputs[0].default_value = (.652,.746,.893,1)
    sky.inputs[1].default_value = .559
    if van and not os.environ.get('RESPONSE_UNIFORM_LIGHT'):
        directory = Path(bpy.utils.system_resource('DATAFILES',path='studiolights/world'))
        env = scene.world.node_tree.nodes.new('ShaderNodeTexEnvironment')
        env.image = bpy.data.images.load(str(directory / 'courtyard.exr'))
        # Keep the native studio environment for glass and metal reflections.
        world = scene.world.node_tree
        rays = world.nodes.new('ShaderNodeLightPath')
        mix = world.nodes.new('ShaderNodeMixRGB')
        mix.inputs[2].default_value = (.172, .224, .265, 1)
        world.links.new(rays.outputs['Is Camera Ray'], mix.inputs[0])
        world.links.new(env.outputs[0], mix.inputs[1])
        world.links.new(mix.outputs[0], sky.inputs[0])
        sky.inputs[1].default_value = .716
        area((-2.714,1.712,7.47),(0,0,1),4.628,419,(1.,.94,.848))
        area((3.74,4.85,4.7),(0,0,1),3.13,204,(.958,.991,1.))
        area((2.45,-3.76,4.54),(0,0,1),2.56,473,(.946,.971,1.))
    elif van:
        area((-4.34,4.71,7.47),(0,0,1),5.,808,(1.,.89,.752))
        area((4.67,2.051,3.795),(0,0,1),4.3,517,(.854,.948,1.))
        area((-.1,-5.8,5.259),(0,0,1),3.5,804,(1.,.963,.874))
    else:
        area((-8.33,-6.12,12.13),(0,0,2),6.,3076,(1.,.897,.769))
        area((7.393,-3.55,7.62),(0,0,2),6.,1537,(.857,.924,1.))
        area((4.33,6.6,11.13),(0,0,2),6.,3426,(.852,.918,1.))
    bpy.ops.object.camera_add(location=location)
    camera = bpy.context.object
    camera.data.lens = lens
    scene.camera = camera
    aim(camera,target)
    scene.render.engine='CYCLES'
    prefs=bpy.context.preferences.addons['cycles'].preferences
    for backend in ('CUDA','OPTIX','HIP','METAL','ONEAPI'):
        try:
            prefs.compute_device_type=backend
            prefs.refresh_devices()
        except (TypeError,RuntimeError):
            continue
        if any(d.type==backend for d in prefs.devices):
            for dev in prefs.devices:
                dev.use=dev.type==backend
            scene.cycles.device='GPU'
            break
    scene.cycles.samples = 6 if DRAFT else 40
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 12
    scene.render.resolution_x = 960 if DRAFT else 1920
    scene.render.resolution_y = (540 if DRAFT else 1080) if view.startswith('gate') else (640 if DRAFT else 1280)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format='PNG'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.filepath=str(DEST / f'{view}.png')
    bpy.ops.render.render(write_still=True)


args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
for requested in args or VIEWS:
    render(requested)
