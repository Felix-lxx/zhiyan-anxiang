import bpy,bmesh,sys,math,json
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree as Tree
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent;M=D.parents[1]
new='写实' in sys.argv or '写实' in Path(bpy.data.filepath).stem
sc=bpy.context.scene
objs=bpy.data.objects
def boxes(o):
 p=np.array([o.matrix_world@V(v) for v in o.bound_box]);return p.min(0),p.max(0)
def bvh(o,d):
 ob=o.evaluated_get(d);data=ob.data
 return Tree.FromPolygons([o.matrix_world@v.co for v in data.vertices],[list(p.vertices) for p in data.polygons])
def contact(moving,against,d):
 obs=list(set(moving+against));bounds={o:boxes(o) for o in obs};trees={};pairs=[]
 for a in moving:
  lo,hi=bounds[a]
  for b in against:
   l,h=bounds[b]
   if np.any(l>=hi) or np.any(lo>=h):continue
   for o in [a,b]:
    if o not in trees:trees[o]=bvh(o,d)
   if trees[a].overlap(trees[b]):pairs.append((a.name,b.name))
 return pairs
def audit(imported=False):
 sc=bpy.context.scene;sc.frame_set(0 if imported else 1)
 ml=[o for o in sc.objects if o.type=='MESH' and not o.name.startswith('地面')]
 d=bpy.context.evaluated_depsgraph_get()
 bounds=np.array([boxes(o) for o in ml]);lo=bounds[:,0].min(0);hi=bounds[:,1].max(0)
 rep={'版本':bpy.app.version_string,'几何物件':len(ml),'尺寸':(hi-lo).round(5).tolist(),'最低最高点':[lo.tolist(),hi.tolist()],'三角面':0,'非流形边':{},'异常体积':[],'无展开':[],'退化三角':{},'动画节点':0,'采样':{},'贴图数':len([i for i in bpy.data.images if i.source=='FILE']),'缺图':[i.name for i in bpy.data.images if i.source=='FILE' and not i.packed_file and not Path(bpy.path.abspath(i.filepath)).is_file()]}
 for o in ml:
  me=o.evaluated_get(d).data
  rep['三角面']+=len(me.loop_triangles)
  if not me.uv_layers:rep['无展开'].append(o.name)
  if imported:continue
  bm=bmesh.new();bm.from_mesh(me)
  n=sum(not e.is_manifold for e in bm.edges)
  if n:rep['非流形边'][o.name]=n
  if bm.calc_volume(signed=True)<=0:rep['异常体积'].append(o.name)
  n=sum(t.area<1e-12 for t in me.loop_triangles)
  if n:rep['退化三角'][o.name]=n
  bm.free()
 rep['动画节点']=sum(bool(o.animation_data) for o in sc.objects)
 print('统计',str(rep)[:700],flush=True)
 for old in [1,55,78,149,218,316,456,493,507,553,610,703,766,961]:
  # GLB 的 0 秒对应工程第 1 帧
  t=int(1.5+(old-1)*sc.render.fps/24)
  sc.frame_set(t-1 if imported else t)
  record={}
  for name in ['消防车｜行驶中心','左1转向节','右1转向节','左2转向节','左1滚动','左卷盘舱帘片01','救援吊篮调平','转台回转','左3.912落脚']:
   ob=sc.objects.get(name)
   if ob:record[name]=[round(v,5) for v in [*ob.matrix_world.translation,*ob.matrix_world.to_euler()]]
  rep['采样'][t]=record
  if imported:continue
  if old in (1,55,78,149):
   moving=[o for o in ml if o.name.startswith(('左1轮组','右1轮组','左2轮组','右2轮组')) and o.active_material.name in ('胎','胎肩')]
   rest=[o for o in ml if any(j in o.name for j in ('轮眉','轮罩','踏步','钢板簧','纵梁','驾驶室骨架','横拉杆','挡泥','导槽'))]
   pairs=contact(moving,rest,d)
   rep.setdefault('前轮抽查',{})[t]=pairs
   print('前轮',t,str(pairs)[:300],flush=True)
  if old in (1,493,507,553):
   moving=[o for o in ml if o.parent and '帘片' in o.parent.name]
   rest=[o for o in ml if '内舱' in o.name]
   pairs=contact(moving,rest,d);rep.setdefault('帘片与舱内抽查',{})[t]=pairs
   print('舱',t,len(pairs),str(pairs)[:220],flush=True)
  if old in (1,703,766):
   moving=[o for o in ml if '吊篮' in o.name or '桁架' in o.name]
   rest=[o for o in ml if '驾驶室骨架' in o.name or '操作台' in o.name or '顶灯座' in o.name or '上装承载梁' in o.name]
   pairs=contact(moving,rest,d);rep.setdefault('梯架抽查',{})[t]=pairs
   print('云梯',t,str(pairs)[:300],flush=True)
 sc.frame_set(1)
 (D/('重导检查.json' if imported else '工程检查.json')).write_text(json.dumps(rep,ensure_ascii=False,indent=1),encoding='utf-8')
 return rep
if '重导' in sys.argv:
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.context.scene.render.fps=60
 bpy.ops.import_scene.gltf(filepath=str(M/'消防车精修.glb'))
 r=audit(True)
else:audit()
