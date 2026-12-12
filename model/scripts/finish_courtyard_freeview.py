"""Finish the four requested site areas in the editable Blender scene."""
import math,sys,tempfile
from pathlib import Path
import bpy
from mathutils import Vector
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from courtyard_mesh import M,mat
from courtyard_wall_repairs import build_walls
from courtyard_shelter_repair import build_shelters
from courtyard_resident_sedans import replace_cars
from courtyard_lamp_support import seat_lamps
from courtyard_planting_detail import detailed_planting

scene=bpy.context.scene
cache=Path(tempfile.gettempdir())/'zhiyan-reference-detail'
root=scene.objects['场地 · 独立地块']
M.update({m.name:m for m in bpy.data.materials})
road=M['沥青 · 补丁与裂纹']
bs=road.node_tree.nodes.get('Principled BSDF')
for slot,file in [('Base Color','final-asphalt.jpg'),('Roughness','final-asphalt-r.jpg'),('Normal','final-asphalt-n.jpg')]:
    node=bs.inputs[slot].links[0].from_node
    if slot=='Normal':
        node.inputs['Strength'].default_value=.59
        node=node.inputs['Color'].links[0].from_node
    im=bpy.data.images.load(str(cache/file),check_existing=True)
    if slot!='Base Color':im.colorspace_settings.name='Non-Color'
    im.pack();node.image=im
replace_cars(root)
build_walls(cache,root)
build_shelters(cache,root)
seat_lamps(scene)
detailed_planting(root)
island=scene.objects['中央圆角岛 18.5 × 11.5 m']
floor=mat('棚下地坪 · 旧水泥分缝与轮迹','999183',.87,0,cache/'island-floor.jpg',cache/'island-floor-n.jpg',cache/'island-floor-r.jpg')
island.data.materials[0]=floor
uv=island.data.uv_layers.active
for loop in island.data.loops:
    v=island.matrix_world@island.data.vertices[loop.vertex_index].co
    uv.data[loop.index].uv=(.5+v.x/18.5,.5+v.y/11.5)

def camera(name,pos,target,lens):
    cam=bpy.data.cameras.new(name);cam.lens=lens
    obj=bpy.data.objects.new(name,cam)
    bpy.data.collections['展示相机与日光'].objects.link(obj)
    obj.location=pos
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    return obj
camera('精修 · 两车入位',(-47.0,-32.7,7.1),(-41.82,-25.9,.62),39)
camera('精修 · 沿棚看两轮车',(-10.8,-1.03,2.07),(-.92,-2.66,1.04),32)
camera('精修 · 菜园侧旧墙面',(-8.4,-36.0,2.80),(-13.29,-32.87,1.22),48)
scene.objects['细节 · 墙顶叶层与墙根'].name='细节 · 菜园围墙与墙脚'
scene.objects['细节 · 健身场与爬山虎'].name='细节 · 健身场与旧围墙'
scene['参考图复核']='整场自由浏览。内外院墙为裸露旧墙，棚下地坪、两轮车、路灯与绿化均可编辑。'
hero=scene.objects['参考图二 · 入口鸟瞰']
scene.camera=hero
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type!='VIEW_3D':continue
        sp=a.spaces.active
        sp.use_local_camera=False;sp.lock_camera=False;sp.lock_object=None
        sp.lens=54;sp.clip_start=.07;sp.clip_end=1200
        rv=sp.region_3d;rv.view_perspective='PERSP';rv.view_location=(0,0,3.3)
        rv.view_rotation=hero.rotation_euler.to_quaternion();rv.view_distance=157
        rv.lock_rotation=False;sp.overlay.show_overlays=False
        sp.shading.type='RENDERED';sp.shading.use_scene_world_render=True;sp.shading.use_scene_lights_render=True
scene.cycles.preview_samples=8;scene.cycles.use_preview_denoising=True
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='CUDA';prefs.get_devices()
if any(d.type=='CUDA' for d in prefs.devices):
    for d in prefs.devices:d.use=d.type=='CUDA'
    scene.cycles.device='GPU'
scene.render.filepath='//../images/小区场景_全区自由浏览精修_入口鸟瞰.png'
bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=None
bpy.context.preferences.filepaths.save_version=0
bpy.ops.outliner.orphans_purge(do_recursive=True);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(here.parent/'小区场景_全区自由浏览精修.blend'),compress=True)
print('FINISHED',len(scene.objects),flush=True)
