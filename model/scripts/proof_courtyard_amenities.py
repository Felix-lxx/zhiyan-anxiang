"""Render the free-view scene and the local inspection angles from the delivered file."""
from pathlib import Path
import sys,bpy
from mathutils import Vector
base=Path(bpy.data.filepath);output=base.parents[1]/'images';output.mkdir(exist_ok=True)
sc=bpy.context.scene
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='CUDA';prefs.get_devices()
if any(d.type=='CUDA' for d in prefs.devices):
    for d in prefs.devices:d.use=d.type=='CUDA'
    sc.cycles.device='GPU'
sc.cycles.samples=22;sc.cycles.use_denoising=True
shots=[('验收 · 棚面与柱基','双棚全貌',51),('验收 · 柱脚与棚下车辆','车棚柱脚',47),('验收 · 楼门2','单元门厅',48),('验收 · 消火栓与长椅','消火栓和座椅',48),('验收 · 压顶2','围墙压顶',48),('验收 · 公告栏与桌椅','公示栏',51),('验收 · 庭院道路','道路磨耗',50),('参考图二 · 入口鸟瞰','全景鸟瞰',73),('参考图一 · 总平面','总平面',67),('参考图三 · 长楼侧鸟瞰','长楼侧鸟瞰',65)]
shots=[('对照 · 旧绿漆单元门','绿漆单元门正面',80),('对照 · 铸铁消防栓','铸铁消防栓正面',80)]+shots
if '--' in sys.argv:
    wanted=sys.argv[sys.argv.index('--')+1:]
    if wanted:shots=[r for r in shots if r[1] in wanted]
for name,suffix,pct in shots:
    sc.camera=sc.objects[name];sc.render.resolution_percentage=pct
    if name.startswith('对照'):
        sc.render.resolution_x=820;sc.render.resolution_y=1340;sc.render.resolution_percentage=100;sc.cycles.samples=48
    else:
        sc.render.resolution_x=2720;sc.render.resolution_y=1530;sc.cycles.samples=22
    sc.render.filepath=str(output/(base.stem+'_'+suffix+'.png'))
    bpy.ops.render.render(write_still=True);print('WROTE',suffix,flush=True)
