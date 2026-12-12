from pathlib import Path
import sys,bpy as B,mathutils
D=B.data;S=B.context.scene
base=Path(__file__).resolve().parent
out=base.parents[1]/'厨房火灾'
pic=base.parents[2]/'images'/'厨房火灾'/'终版验收'/'餐区降噪'
pic.mkdir(parents=True,exist_ok=True)
def shot(n,eye,center,lens,index=1,samples=1,w=1152):
    c=S.camera;c.location=eye;c.rotation_euler=(mathutils.Vector(center)-c.location).to_track_quat('-Z','Y').to_euler()
    c.data.lens=lens;c.data.shift_y=0;c.data.dof.use_dof=False
    S.frame_set(index)
    S.render.use_persistent_data=True
    S.eevee.taa_render_samples=samples
    S.render.resolution_x=w;S.render.resolution_y=int(w*.6);S.render.resolution_percentage=100
    S.render.filepath=str(pic/(n+'.png'))
    B.ops.render.render(write_still=True)
def dining(tag,samples=1):
    shot(tag,(1.007,-2.758,1.123),(-1.124,-2.596,.997),24.6,1,samples)
    shot(tag+'细看',(.127,-2.962,1.277),(-1.133,-3.307,1.153),38,1,samples,936)
if 'before5' in sys.argv:
    print('props',[(i.name, i.parent.active_material.name) for i in list(o for o in S.objects if o.name.startswith('露木'))[:6]],flush=True)
    from collections import Counter
    print(Counter((a.parent.active_material.name,len(a.parent.data.polygons),len(a.parent.data.materials),a.parent.data.users) for a in S.objects if a.name.startswith('露木')),flush=True)
    print('wood material',[(a.name,a.type) for a in D.materials['红木'].node_tree.nodes],flush=True)
    dining('原始单帧')
