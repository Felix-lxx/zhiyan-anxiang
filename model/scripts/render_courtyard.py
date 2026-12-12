"""Render the three reference cameras and export the assembled mesh from the saved scene."""
import bpy
import sys
import tempfile
from pathlib import Path

scene=bpy.context.scene
base=Path(bpy.data.filepath)
mode=sys.argv[-1]
out=Path(tempfile.gettempdir())/'zhiyan-reference-detail' if mode=='draft' else base.parents[1]/'images'
shots=[('参考图一 · 总平面','总平面'),('参考图二 · 入口鸟瞰','入口鸟瞰'),('参考图三 · 长楼侧鸟瞰','长楼侧鸟瞰')]
if '细节 · 健身场与爬山虎' in scene.objects:
    shots.extend([('细节 · 健身场与爬山虎','活动场与院墙'),('细节 · 停车场与分类桶','车辆与垃圾桶'),('细节 · 墙顶叶层与墙根','爬山虎近景')])
if '旧路面与停车区' in base.stem:
    shots=[shots[i] for i in (4,3,0,1,2,5)]
if mode=='export':
    bpy.ops.object.select_all(action='DESELECT')
    for name in ('场地 · 独立地块','建筑 · 五栋已验收模型'):
        for ob in bpy.data.collections[name].all_objects:
            ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(base.with_suffix('.glb')),use_selection=True,export_format='GLB',export_cameras=False,export_lights=False,export_extras=True,export_animations=False)
else:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='CUDA'
    prefs.get_devices()
    if any(d.type=='CUDA' for d in prefs.devices):
        for d in prefs.devices:d.use=d.type=='CUDA'
        scene.cycles.device='GPU'
    scene.cycles.samples=12 if mode=='draft' else 64
    scene.render.resolution_percentage=43 if mode=='draft' else 100
    for camera,suffix in shots:
        scene.camera=scene.objects[camera]
        scene.render.filepath=str(out/(base.stem+'_'+suffix+'.png'))
        bpy.ops.render.render(write_still=True)
        print('Rendered',suffix,flush=True)
