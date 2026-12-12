# 在 Blender 自带 glTF 导出器的求值网格、材质和层级上写入局部关键帧。
# 仅采样已有刚体轨道，避免每扇门都额外生成 961 个静态帧。
import bpy,struct,json,math
import numpy as np
from mathutils import Euler
from pathlib import Path
M=Path(__file__).resolve().parents[2];path=M/'消防车精修.glb'
sc=bpy.context.scene;sc.frame_set(1)
if '写实' in Path(bpy.data.filepath).stem:path=M/'消防车写实.glb'
# 输出通用 PBR 和物理透射。仅预览使用的实时分支不进入 GLB。
for mat in bpy.data.materials:
 if not mat.node_tree:continue
 for nd in list(mat.node_tree.nodes):
  if nd.type=='OUTPUT_MATERIAL' and nd.target=='EEVEE':mat.node_tree.nodes.remove(nd)
 for nd in mat.node_tree.nodes:
  if nd.type=='OUTPUT_MATERIAL':nd.is_active_output=True

bpy.ops.object.select_all(action='DESELECT')
root=bpy.data.objects['消防车｜行驶中心']
assets=[root,*root.children_recursive]
for ob in assets:ob.select_set(True)
bpy.context.view_layer.objects.active=root
fp=M/'制作'/'近景精修'/'几何暂存.glb'
bpy.ops.export_scene.gltf(filepath=str(fp),export_format='GLB',use_selection=True,export_animations=False,export_apply=True,export_yup=True,export_texcoords=True,export_normals=True,export_materials='EXPORT',export_image_format='AUTO',export_cameras=False,export_lights=False)
raw=fp.read_bytes()
n=struct.unpack_from('<I',raw,12)[0]
js=json.loads(raw[20:20+n]);buf=bytearray(raw[28+n:])
byname={v.get('name'):i for i,v in enumerate(js['nodes'])}
animation={'name':'出车、转向、倒车、开舱、举升与复位','samplers':[],'channels':[]}
def acc(v,d):
 a=np.asarray(v,dtype='<f4')
 no=len(js['bufferViews'])
 js['bufferViews'].append({'buffer':0,'byteLength':a.nbytes,'byteOffset':len(buf)})
 buf.extend(a.tobytes())
 ent={'componentType':5126,'count':len(a),'type':d,'bufferView':no}
 if d=='SCALAR':ent.update(min=[float(a.min())],max=[float(a.max())])
 js['accessors'].append(ent)
 return len(js['accessors'])-1
cache={}
for ob in assets:
 if not ob.animation_data or not ob.animation_data.action:continue
 ni=byname[ob.name];node=js['nodes'][ni];assert 'matrix' not in node
 ac=ob.animation_data.action
 curves={f.data_path+str(f.array_index):f for f in ac.layers[0].strips[0].channelbags[0].fcurves}
 for key,slot in [('location','translation'),('scale','scale'),('rotation_euler','rotation')]:
  if key+'0' not in curves:continue
  f=[curves[key+str(k)] for k in range(3)]
  frames=tuple(sorted({round(p.co[0]) for fc in f for p in fc.keyframe_points}))
  rows=[]
  for t in frames:
   x,y,z=[c.evaluate(t) for c in f]
   if slot=='rotation':
    q=Euler((x,y,z)).to_quaternion()
    v=[q.x,q.z,-q.y,q.w]
    if rows and sum(a*b for a,b in zip(rows[-1],v))<0:v=[-a for a in v]
   elif slot=='scale':v=[x,z,y]
   else:v=[x,z,-y]
   rows.append(v)
  if np.max(np.ptp(rows,axis=0))<1e-7:continue
  if frames not in cache:cache[frames]=acc([(t-1)/sc.render.fps for t in frames],'SCALAR')
  no=len(animation['samplers'])
  animation['samplers'].append({'input':cache[frames],'output':acc(rows,'VEC4' if slot=='rotation' else 'VEC3'),'interpolation':'LINEAR'})
  animation['channels'].append({'sampler':no,'target':{'node':ni,'path':slot}})
js['animations']=[animation];js['buffers'][0]['byteLength']=len(buf)
js['extras']={'帧率':sc.render.fps,'帧标记':{m.name:m.frame for m in sc.timeline_markers}}
j=json.dumps(js,ensure_ascii=False,separators=(',',':')).encode('utf8')
j+=b' '*((-len(j))%4)
with path.open('wb') as f:
 f.write(struct.pack('<4sIII4s',b'glTF',2,28+len(j)+len(buf),len(j),b'JSON'));f.write(j)
 f.write(struct.pack('<I4s',len(buf),b'BIN\0'));f.write(buf)
print('导出完成',path.stat().st_size,'节点',len(js['nodes']),'动画通道',len(animation['channels']),'内嵌贴图',len(js.get('images',[])))
fp.unlink()
