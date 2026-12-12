"""在空场景中只导入 GLB 车辆，然后从工程追加摄影棚，生成可比对的预览小样。"""
import bpy,os
from pathlib import Path
base=Path(__file__).resolve().parents[1];name=base.name
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene;s.render.fps=24
bpy.ops.import_scene.gltf(filepath=str(base/(name+'.glb')))
with bpy.data.libraries.load(str(base/(name+'.blend'))) as (src,dst):
    dst.collections=[next(n for n in src.collections if n.startswith('90'))];dst.worlds=['中性柔光环境']
s.collection.children.link(dst.collections[0]);s.world=dst.worlds[0];s.camera=bpy.data.objects['全貌 · 左前三分之四'];s.frame_set(1)
s.render.engine='CYCLES';s.cycles.samples=18;s.cycles.use_denoising=True;s.render.threads_mode='FIXED';s.render.threads=10
s.render.resolution_x=1672;s.render.resolution_y=941;s.render.resolution_percentage=54
s.view_settings.view_transform='Khronos PBR Neutral';s.view_settings.look='None';s.render.image_settings.color_mode='RGB'
s.render.filepath=str(Path(os.environ['TEMP'])/'fp06_proofs'/'重导GLB材质.png')
bpy.ops.render.render(write_still=True)



# 由 GLB 的实际动画帧定位摄影棚，保留双主销角度、车轮滚动及车身运动。
from mathutils import Vector
import math
out=base.parents[1]/'images'/name
body=next(o for o in s.objects if o.name.startswith('整车控制'))
rig=[o for o in s.objects if '主销转向' in o.name]
cam=bpy.data.objects['车头 · 正面装配']
cam.location=(-6.5,-1.42,.68)
cam.rotation_euler=(Vector((-1.41,0,.608))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.lens=73
s.camera=cam
s.render.resolution_x=1280;s.render.resolution_y=800;s.render.resolution_percentage=100
s.cycles.samples=18;s.cycles.max_bounces=5;s.cycles.adaptive_threshold=.055
s.frame_set(1);bpy.context.view_layer.update()
inv=body.matrix_world.inverted()
poses={o:inv@o.matrix_world.copy() for o in dst.collections[0].objects if o.type in ('CAMERA','LIGHT')}
for frame,direction in [(145,'左转'),(307,'右转')]:
    s.frame_set(frame)
    for o,local in poses.items():o.matrix_world=body.matrix_world@local
    bpy.context.view_layer.update()
    print('STEER',frame,direction,[(p.name,round(math.degrees(p.matrix_local.to_euler().z),2)) for p in rig],flush=True)
    s.render.filepath=str(out/('GLB复核_'+direction+'前轮.png'))
    bpy.ops.render.render(write_still=True)
