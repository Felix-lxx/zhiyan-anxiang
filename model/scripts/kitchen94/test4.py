import bpy as B
from pathlib import Path
import sys, numpy as np
p=Path(__file__).resolve().parents[3]/'images'/'厨房火灾'/'终版验收'/'门廊精修'
D=B.data
print('tabs',[(w.name,[a.spaces.active.shading.type for scr in w.screens for a in scr.areas if a.type=='VIEW_3D']) for w in D.workspaces])
for s in D.scenes:
    print('loaded',s.name,s.render.engine,s.frame_preview_start,s.frame_preview_end,s.render.fps,'lights',len([o for o in s.objects if o.type=='LIGHT']))
    assert len([o for o in s.objects if o.type=='LIGHT'])==8
    assert s.render.fps==24 and s.frame_preview_end==288
    print('FIRE',[(o.name,tuple(o.location)) for o in s.objects if o.name.startswith(('火光','油烟0','火焰体积'))])
    assert not any(t.source=='MOVIE' for t in D.images)
    assert s.sequence_editor is None or len(s.sequence_editor.strips)==0
    vals=[]
    B.context.window.scene=s
    for frame in [1,2,74,211,288,289]:
        s.frame_set(frame)
        pose=[q for a in s.objects if a.name.startswith(('火焰体积','油烟0','火光')) for q in (*a.location,*a.scale)]
        phase=[n.inputs[0].default_value%1.0 for m in D.materials if m.name.startswith(('火焰体积','油烟0')) for n in m.node_tree.nodes if n.type=='MATH' and n.operation=='FRACT']
        vals.append(pose+phase)
    print('POSE',len(pose),len(phase),'end delta',np.max(np.abs(np.subtract(vals[0],vals[-1]))))
    assert vals[0]==vals[-1] and vals[0]!=vals[1]
    s.frame_set(1)
s=D.scenes[1] if 'cycles' in sys.argv else D.scenes[0]
B.context.window.scene=s
s.render.use_persistent_data=True;s.render.resolution_percentage=100
def render(name,w,h,i):
    s.frame_set(i)
    s.render.resolution_x=w;s.render.resolution_y=h
    s.render.filepath=str(p/(name+'.png'))
    B.ops.render.render(write_still=True,scene=s.name)
if 'cycles' in sys.argv:
    s.cycles.samples=14
    s.cycles.volume_step_rate=2.34
    render('精修全景',1360,1020,31)
    s.camera=D.objects['02 • 炉火'];s.cycles.samples=9
    for i in [1,289]:render('火焰衔接%03d'%i,668,501,i)
    s.cycles.samples=18
    from mathutils import Vector
    for name,loc,pt,mm,w,h in [('衣帽与木门',(-.093,-2.367,1.474),(-1.073,.11,1.397),52,960,1180),('入户',(.89,-2.407,1.304),(.04,-4.827,1.09),42,820,1112),('衣架',(-.844,-.543,1.612),(-1.177,.421,1.531),38,870,990),('从餐桌看',(.052,-4.695,1.088),(-1.02,-.21,1.357),91,800,994)]:
        cam=s.camera;cam.location=loc;cam.data.lens=mm
        cam.rotation_euler=(Vector(pt)-cam.location).to_track_quat('-Z','Y').to_euler()
        render(name,w,h,76)
if 'ee' in sys.argv:
    s.eevee.taa_render_samples=9
    for i in [1,25,118,289]:render('EEVEE检查%03d'%i,800,600,i)
