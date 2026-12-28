"""Build only the exercise props. Run in a dedicated Blender background process."""
from pathlib import Path
import argparse
import sys
import math

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geometry import ROOT, material, contact_shading
from assets import ASSETS

MODELS = ROOT/"model/incidents"
PREVIEWS = ROOT/"model/images/incidents"
WEB = ROOT/"frontend/public/assets/incidents"


def bounds(objects):
    points = [obj.matrix_world @ V(c) for obj in objects if obj.type=="MESH" for c in obj.bound_box]
    return [V(f(p[i] for p in points) for i in range(3)) for f in (min, max)]


def studio(group, name):
    scene = bpy.context.scene
    lo, hi = bounds(group.objects)
    centre = (lo+hi)/2
    span = max(hi-lo)
    scene.world = bpy.data.worlds.new('Overcast sky')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get('Background').inputs[0].default_value = (.48,.56,.68,1)
    scene.world.node_tree.nodes.get('Background').inputs[1].default_value = .43
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 14
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.render.resolution_x, scene.render.resolution_y = 1120, 800
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = 'AgX - Medium High Contrast'
    lamp_set = bpy.data.collections.new('Studio • excluded from GLB')
    scene.collection.children.link(lamp_set)
    def new(label, data, pos, point):
        o = bpy.data.objects.new(label, data)
        lamp_set.objects.link(o)
        o.location = pos
        o.rotation_euler = (point-o.location).to_track_quat('-Z','Y').to_euler()
        return o
    for label, xyz, power, color, w, h in [
            ('Key',(-.64,-.89,1.51),45,(1,.87,.72),1.25,.94),
            ('Rim',(.5,1.24,1.15),52,(.79,.86,1),.94,.25),
            ('Fill',(1,-.6,.63),18,(1,.94,.85),1,.82)]:
        data = bpy.data.lights.new(label,'AREA')
        data.energy, data.color, data.shape = power*span*span,color,'RECTANGLE'
        data.size, data.size_y = w*span,h*span
        new(label,data,centre+V(xyz)*span,centre)
    floor = bpy.data.meshes.new('Matte studio base')
    s = span*20
    floor.from_pydata([(-s,-s,0),(s,-s,0),(s,s,0),(-s,s,0)],[],[(0,1,2,3)])
    floor.materials.append(material('Mid grey',(.21,.23,.23)))
    floor_obj = bpy.data.objects.new('Ground',floor)
    lamp_set.objects.link(floor_obj)
    data = bpy.data.cameras.new('Overview')
    data.type = 'ORTHO'
    cam = new('Overview',data,centre+V((.79,-1.68,1.13))*span,centre)
    scene.camera = cam
    def framecam(target, angle, size):
        cam.location = target + V(angle)*span
        cam.rotation_euler = (target-cam.location).to_track_quat('-Z','Y').to_euler()
        data.ortho_scale = span*size
        bpy.context.view_layer.update()
    def view(key):
        if key == 'detail':
            pos = {'power':(-.56,-.25,5.93),'barricade':(.96,-.1,.89),'collapse':(-4.83,.6,3.45),'burnout':(1.2,0,.29)}[name]
            framecam(V(pos), (.8,-1.23,.69),.61 if name!='power' else .57)
        elif key == 'front':
            framecam(centre, (.025,-2,.5),1.84 if name=='power' else 1.25)
        else:
            framecam(centre,(.79,-1.68,1.13),1.75 if name=='power' else 1.36)
    view('overview')
    return view


def verify(name, sizes):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(WEB/(name+'.glb')))
    objects = [o for o in bpy.context.scene.objects if o.type=='MESH']
    assert objects and not any(o.type in {'LIGHT','CAMERA'} for o in bpy.context.scene.objects)
    lo, hi = bounds(objects)
    assert max(abs(a-b) for a,b in zip(hi-lo,sizes))<.01,(hi-lo,sizes)
    assert all(o.data.materials and o.data.uv_layers for o in objects)
    if name in ('collapse','burnout'):
        assert all(o.data.color_attributes for o in objects), 'Missing contact colours'
    for image in bpy.data.images:
        assert min(image.size) > 0 and image.has_data, image.name
    if name != 'barricade':
        assert len(bpy.data.images)>=2
    faces = sum(len(o.data.polygons) for o in objects)
    print('VALIDATED',name,[round(x,3) for x in hi-lo], 'objects',len(objects),'triangles', faces,
          'images',len(bpy.data.images),'materials',len(bpy.data.materials), flush=True)


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument('--only',choices=ASSETS)
    parser.add_argument('--render',action='store_true')
    parser.add_argument('--verify',action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    assert bpy.app.background, 'Use Blender in background mode to keep your current scene intact'
    for path in (MODELS,PREVIEWS,WEB):
        path.mkdir(exist_ok=True,parents=True)
    for name, build in ASSETS.items():
        if args.only and name != args.only:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version = 0
        bpy.context.scene.unit_settings.system = 'METRIC'
        group = build()
        bake = name in ('collapse','burnout')
        if bake:
            contact_shading(group, 1.6 if name=='collapse' else .5)
        lo, hi = bounds(group.objects)
        for obj in group.objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = group.objects[0]
        bpy.ops.export_scene.gltf(filepath=str(WEB/(name+'.glb')), export_format='GLB',
            use_selection=True, export_yup=True, export_animations=False,
            export_cameras=False, export_lights=False, export_image_format='AUTO',
            export_vertex_color='ACTIVE' if bake else 'MATERIAL',
            export_texcoords=True, export_materials='EXPORT', export_normals=True)
        view = studio(group,name)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(MODELS/(name+'.blend')), compress=True)
        if args.render:
            for key in ('overview','front','detail'):
                view(key)
                bpy.context.scene.render.filepath = str(PREVIEWS/f'{name}-{key}.png')
                bpy.ops.render.render(write_still=True)
            if name == 'barricade':
                view('overview')
                scene = bpy.context.scene
                bpy.data.objects['Ground'].hide_render = True
                scene.render.film_transparent = True
                scene.camera.data.ortho_scale = 3.05
                scene.render.resolution_x, scene.render.resolution_y = 480, 360
                scene.render.filepath = str(WEB/'barricade.png')
                bpy.ops.render.render(write_still=True)
        if args.verify:
            verify(name,hi-lo)


if __name__=='__main__':
    run()
