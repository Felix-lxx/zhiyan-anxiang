"""在保存好的场景中按摄影机名输出验收图。"""
from pathlib import Path
import os,bpy,math
sc=bpy.context.scene
base=Path(__file__).resolve().parents[1]
folder=base.parents[1]/'images'/base.name
proof=os.environ.get('FP06_PROOF','')=='1'
if proof:folder=Path(os.environ['TEMP'])/'fp06_rebuild'
folder.mkdir(exist_ok=True)
cameras=[('全貌 · 左前三分之四','全貌_左前三分之四'),('全貌 · 右后三分之四','全貌_右后三分之四'),
         ('近景 · 云台与火情广播','近景_巡检云台与广播'),('近景 · 前轮与防撞总成','近景_越野前轮与绞盘'),
         ('近景 · 扩音器折弯托架','近景_扩音器与托架'),('近景 · 车首喷雾器','近景_消防喷枪与机盖'),
         ('近景 · 双目云台','近景_多目巡检云台'),('底盘 · 前悬与传动','底盘_前悬与传动'),
         ('底盘 · 正投影','底盘_仰视'),('近景 · 轮胎与减振','近景_轮胎与减振'),('车头 · 参考近景','车头_翼板与前灯'),('局部 · 前悬与雾灯','车头_前悬与雾灯'),('局部 · 左前大灯','车头_双透镜大灯'),('车头 · 正面装配','车头_正面装配')]
if os.environ.get('FP06_SINGLE'):cameras=[cameras[int(i)] for i in os.environ['FP06_SINGLE'].split(',')]
sc.cycles.device='CPU'
sc.render.threads_mode='FIXED'
sc.render.threads=24
sc.cycles.samples=12 if proof else 32
sc.cycles.max_bounces=5
sc.cycles.diffuse_bounces=2
sc.cycles.glossy_bounces=3
sc.cycles.adaptive_threshold=.10 if proof else .049
sc.render.resolution_percentage=54 if proof else 100
for cam,filename in cameras:
    is_under=cam.startswith('底盘')
    for o in sc.objects:
        if o.name=='影棚地台':o.hide_render=is_under
        if o.name in ('柔光板 · 底盘','底盘 · 后桥侧光'):o.hide_render=not is_under
    sc.camera=bpy.data.objects[cam]
    sc.render.resolution_x=1672 if cam.startswith('全貌') else 1320
    sc.render.resolution_y=941 if cam.startswith('全貌') else 875
    if cam.startswith('车头'):sc.render.resolution_x,sc.render.resolution_y=1603,1393
    if cam=='局部 · 前悬与雾灯':sc.render.resolution_x,sc.render.resolution_y=1113,1350
    if cam=='底盘 · 正投影':
        sc.camera.data.type='ORTHO';sc.camera.data.ortho_scale=4.30
        sc.camera.rotation_euler=(math.pi,0,0)
    sc.render.filepath=str(folder/(filename+'.png'))
    if not proof:sc.cycles.samples=26 if cam.startswith(("车头 · 参考","局部","全貌 · 左前")) else 16
    factor=sc.render.resolution_percentage*.01
    span=13 if cam.startswith('全貌') else (81 if cam.startswith('局部') else (23 if cam.startswith('车头') else 19))
    for j in (0,1):
        halo=sc.compositing_node_group.nodes.get('光学柔化'+str(j))
        if halo:halo.inputs['Size'].default_value=(span*factor*(1+j*1.6),)*2
    bpy.ops.render.render(write_still=True)
    print('RENDER_DONE',filename,flush=True)
