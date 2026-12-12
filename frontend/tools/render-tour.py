"""Run with Blender -b --disable-autoexec -P tools/render-tour.py. Never saves the source .blend."""
from pathlib import Path
from shutil import copyfile
from math import pi
import bpy
from mathutils import Vector

frontend = Path(__file__).resolve().parents[1]
models = frontend.parent / 'model'
dest = frontend / 'public/assets/blender/renders'
dest.mkdir(parents=True, exist_ok=True)
images = frontend.parent / 'images'
copyfile(images / '小区场景_全区自由浏览_设施精修_岗亭玻璃与路面_保安亭.png', dest / 'gate.png')
bpy.ops.wm.open_mainfile(filepath=str(models / '小区场景_全区自由浏览_设施精修_岗亭玻璃与路面.blend'),
                         load_ui=False, use_scripts=False)
scene = bpy.context.scene


def assembly(path, prefix):
    group = bpy.data.collections.new(path.stem)
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        dst.collections = [name for name in src.collections if not name.startswith(prefix)]
    for collection in dst.collections:
        group.children.link(collection)
    return group


def place(group, name, x, y, angle, origin):
    obj = bpy.data.objects.new(name, None)
    obj.instance_type = 'COLLECTION'
    obj.instance_collection = group
    obj.rotation_euler.z = angle
    obj.location = Vector((x,y,.014)) - obj.rotation_euler.to_matrix() @ Vector((origin,0,0))
    scene.collection.objects.link(obj)
    return obj


truck = assembly(models / '消防车/消防车.blend', '棚拍')
patrol = assembly(models / '无人小区巡检火情通知车/无人小区巡检火情通知车.blend', '90')
scene.frame_set(1)
prefs = bpy.context.preferences.addons['cycles'].preferences
# CPU rendering keeps the browser's GPU memory available while exporting.
scene.cycles.device = 'CPU'
scene.cycles.samples = 64
scene.render.image_settings.file_format = 'PNG'
scene.render.resolution_percentage = 100
scene.render.use_persistent_data = True


def render(camera, name):
    if name in ('truck','west','patrol'):
        scene.cycles.samples = 32
    scene.camera = camera
    # Vite should never index a partially written file while Blender holds a lock.
    tmp = frontend / 'node_modules/.cache/blender-tour' / (name + '.png')
    tmp.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(tmp)
    bpy.ops.render.render(write_still=True)
    tmp.replace(dest / tmp.name)


# Colour pass for the fixed orthographic view. Vehicles are composited at runtime.
render(scene.objects['参考图二 · 入口鸟瞰'], 'site')
place(truck, '南侧专用位', 23.4, -42.4, pi, 3.7745)
place(truck, '西侧专用位', -42.4, 23.4, pi/2, 3.7745)
place(patrol, '环岛巡检', -6, 9.35, pi, 0)
scene.frame_set(1)
render(scene.objects['参考图二 · 入口鸟瞰'], 'overview')
render(scene.objects['参考图三 · 长楼侧鸟瞰'], 'east')
for name, location, target, lens in (
    ('truck', (34,-54,5), (23.4,-42.4,1.9), 39),
    ('west', (-54,12,6), (-42.4,23.4,1.9), 39),
    ('patrol', (-1.7,4.6,2.35), (-6,9.35,1), 40),
):
    camera = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    scene.collection.objects.link(camera)
    camera.location = location
    camera.rotation_euler = (Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.lens = lens
    render(camera, name)
