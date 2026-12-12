from pathlib import Path
import bpy,bmesh,sys,math,json,time
from mathutils import Vector as V,Matrix
import numpy as np
D=Path(__file__).resolve().parent;M=D.parents[1];T=M/'贴图'/'近景精修'
sc=bpy.context.scene;sc.frame_set(1)
material=bpy.data.materials
dst=M.parents[1]/'images'/'消防车'/'近景精修';dst.mkdir(exist_ok=True)
log=lambda *x:print(*x,flush=True)
def dup(a,b):
 m=material[a].copy();m.name=b;return m
dup('胎','胎肩');dup('镀铬','光杯')
for o in sc.objects:
 if o.type!='MESH':continue
 if '轮组' in o.name and o.active_material.name=='胎' and o.modifiers and o.modifiers[0].width>.00125:o.active_material=material['胎肩']
 if '主灯和转向灯' in o.name and o.active_material.name=='镀铬':o.active_material=material['光杯']
for img in list(bpy.data.images):
 if img.source=='FILE' and img.name.endswith('.png'):bpy.data.images.remove(img)
spec=json.loads((T/'表面配置.json').read_text(encoding='utf8'))
def live_glass(mat,base,glass):
 # 仅实时预览分支降低多层透明面排序成本，离线仍用物理透射
 n=mat.node_tree.nodes;connect=mat.node_tree.links.new
 out=n.new('ShaderNodeOutputMaterial');out.target='EEVEE';out.location=(860,-410);out.label='实时透光'
 vis=n.new('ShaderNodeBsdfTransparent');vis.location=(0,-420)
 vis.inputs[0].default_value=(.80,.867,.88,1) if glass else (.953,.967,.978,1)
 refl=n.new('ShaderNodeBsdfAnisotropic');refl.location=(0,-630)
 refl.inputs['Color'].default_value=(.70,.81,.85,1) if glass else (.88,.935,1,1)
 refl.inputs['Roughness'].default_value=.025 if glass else .016
 mix=n.new('ShaderNodeMixShader');mix.location=(590,-400)
 fr=n.new('ShaderNodeFresnel');fr.location=(50,-900);fr.inputs[0].default_value=1.49 if glass else 1.4
 fac=n.new('ShaderNodeMath');fac.operation='MULTIPLY_ADD';fac.location=(330,-720)
 fac.inputs[1].default_value=1.08 if glass else .88;fac.inputs[2].default_value=.132 if glass else .083
 connect(fr.outputs[0],fac.inputs[0]);connect(fac.outputs[0],mix.inputs[0])
 connect(vis.outputs[0],mix.inputs[1]);connect(refl.outputs[0],mix.inputs[2]);connect(mix.outputs[0],out.inputs[0])
 mat.surface_render_method='BLENDED';mat.use_transparency_overlap=False;mat.use_backface_culling=True
 mat.use_transparent_shadow=False
def load_maps(name,col,rough,met,kind,L,num,coat):
 m=material[name];n=m.node_tree.nodes;connect=m.node_tree.links.new
 bs=n.get('Principled BSDF');out=n.get('Material Output')
 for a in list(n):
  if a not in [bs,out]:n.remove(a)
 bs.location=(20,230);out.location=(420,230)
 bs.inputs['Coat Weight'].default_value=coat;bs.inputs['Coat Roughness'].default_value=.082 if kind=='漆' else .14
 bs.inputs['Metallic'].default_value=met;bs.inputs['Roughness'].default_value=rough
 if kind=='漆':bs.inputs['Coat IOR'].default_value=1.49
 if kind in ('拉丝','钢','卷帘'):bs.inputs.get('Anisotropic IOR Level',bs.inputs.get('Anisotropic')).default_value=.27
 if name=='风挡':
  bs.inputs['Transmission Weight'].default_value=1;bs.inputs['IOR'].default_value=1.485
 if name=='灯罩':
  bs.inputs['Transmission Weight'].default_value=1;bs.inputs['IOR'].default_value=1.49
 if name=='反光黄':
  bs.inputs['Emission Color'].default_value=(1,.724,.001,1);bs.inputs['Emission Strength'].default_value=.131
 if name=='琥珀':bs.inputs['Emission Strength'].default_value=.17
 if name=='警蓝':bs.inputs['Emission Strength'].default_value=.11
 if name=='座':bs.inputs['Sheen Weight'].default_value=.127
 def tex(k,y):
  p=T/(name+k+'.png');im=bpy.data.images.load(str(p));im.colorspace_settings.name='sRGB' if k=='底色' else 'Non-Color'
  im.pack();node=n.new('ShaderNodeTexImage');node.location=(-790,y);node.image=im;node.label=name+' · '+k;node.width=240
  return node.outputs[0]
 connect(tex('底色',525),bs.inputs['Base Color'])
 cr=n.new('ShaderNodeSeparateColor');cr.location=(-400,158)
 connect(tex('粗糙金属',136),cr.inputs[0]);connect(cr.outputs[1],bs.inputs['Roughness']);connect(cr.outputs[2],bs.inputs['Metallic'])
 nm=n.new('ShaderNodeNormalMap');nm.location=(-360,-250);connect(tex('法线',-288),nm.inputs[1]);connect(nm.outputs[0],bs.inputs['Normal'])
 if name in ('风挡','灯罩'):live_glass(m,bs,name=='风挡')
 if name=='消防红':bs.inputs['Coat Roughness'].default_value=.105
 m['平铺长度米']=L
for row in spec:load_maps(*row)
log('表面装配完成',len(spec))
# 同一钣金面的展开固定在收拢姿态。轮辋与胎壁以轮心为纹理原点。
def uv_layout(o):
 me=o.data;m=o.active_material
 if not m or '平铺长度米' not in m:return
 nv=len(me.vertices);nf=len(me.polygons);nl=len(me.loops)
 p=np.empty(nv*3,'f');me.vertices.foreach_get('co',p);p=p.reshape(-1,3)
 q=np.empty(nf*3,'f');me.polygons.foreach_get('normal',q);q=q.reshape(-1,3)
 h=np.empty(nf,'i');me.polygons.foreach_get('loop_total',h)
 ix=np.empty(nl,'i');me.loops.foreach_get('vertex_index',ix)
 if '轮组' in o.name and m.name in ('胎','冲压钢圈'):
  uv=p[ix][:,[0,2]]/m['平铺长度米']+.5
 else:
  w=np.array(o.matrix_world,dtype='f')[:3]
  co=(p@w[:,:3].T+w[:,3])[ix]/m['平铺长度米']
  order=np.repeat(np.argmax(abs(q@w[:,:3].T),axis=1),h)
  uv=np.stack([np.where(order==0,co[:,1],co[:,0]),np.where(order==2,co[:,1],co[:,2])],axis=1)
 me.uv_layers.active.data.foreach_set('uv',np.ascontiguousarray(uv,dtype='f').ravel());me.update()
for ob in sc.objects:
 if ob.type=='MESH':uv_layout(ob)
log('米制 UV 完成')
def consolidate():
 # 每片帘片的止水条、拉手和饰带随相同空物体运动，按材质槽保留可分离的原有网格
 dg=bpy.context.evaluated_depsgraph_get()
 col=bpy.data.collections['四 可卷收百叶']
 jobs=[(p,list(p.children)) for p in col.objects if p.type=='EMPTY' and '帘片' in p.name]
 dead=[]
 for parent,parts in jobs:
  if len(parts)<2:continue
  bm=bmesh.new();slots=[]
  for part in parts:
   src=part.evaluated_get(dg).data
   slot=part.active_material
   if slot not in slots:slots.append(slot)
   nv=len(bm.verts);nf=len(bm.faces);bm.from_mesh(src)
   bm.faces.ensure_lookup_table()
   for i in range(nf,len(bm.faces)):bm.faces[i].material_index=slots.index(slot)
   dead.append(part)
  me=bpy.data.meshes.new(parent.name+'组件')
  for m in slots:me.materials.append(m)
  bm.to_mesh(me);bm.free();me.update()
  o=bpy.data.objects.new(me.name,me);col.objects.link(o);o.parent=parent
 bpy.data.batch_remove(ids=dead)
 for m in list(bpy.data.meshes):
  if not m.users:bpy.data.meshes.remove(m)
 log('帘片合批',len(jobs),len(dead))
consolidate()
exec(compile((D/'平滑重采样.py').read_text(encoding='utf-8-sig'),'平滑重采样.py','exec'))
log('运动曲线',sc.render.fps,sc.frame_end)
exec(compile((D/'实时影棚.py').read_text(encoding='utf-8-sig'),'实时影棚.py','exec'))
