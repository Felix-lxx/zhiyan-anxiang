"""Render the two requested revisions in their actual courtyard lighting."""
import bpy
from pathlib import Path
s=bpy.context.scene;file=Path(bpy.data.filepath);dst=file.parents[1]/'images'
p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type='CUDA';p.get_devices()
if any(d.type=='CUDA' for d in p.devices):
    for d in p.devices:d.use=d.type=='CUDA'
    s.cycles.device='GPU'
s.cycles.samples=22;s.cycles.use_denoising=True;s.render.resolution_percentage=100
for name,label,w,h in [('验收 · 漫步机踏板和轴承','漫步机',1120,720),('验收 · 球台边角和网架','乒乓球台',1120,720),('验收 · 健身区全貌','健身区',1392,880),('对照 · 旧绿漆单元门','单元门',820,1340),('参考图二 · 入口鸟瞰','全景',1640,922)]:
    s.camera=s.objects[name];s.render.resolution_x=w;s.render.resolution_y=h
    s.render.filepath=str(dst/(file.stem+'_'+label+'.png'));bpy.ops.render.render(write_still=True);print('WROTE',label,flush=True)
