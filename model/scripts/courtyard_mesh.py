from pathlib import Path
import bpy,math,random
from mathutils import Vector
T=Path(__file__).parent
M={}
def rgb(h):
 return tuple(((int(h[i:i+2],16)/255+.055)/1.055)**2.4 if int(h[i:i+2],16)>10 else int(h[i:i+2],16)/3294.6 for i in (0,2,4))
def mat(name,h,rough=.75,metal=0,tex=None,normal=None,rt=None):
 m=bpy.data.materials.new(name);m.diffuse_color=(*rgb(h),1);m.use_nodes=True
 nt=m.node_tree;b=nt.nodes.get('Principled BSDF');b.inputs['Base Color'].default_value=m.diffuse_color;b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal
 for src,slot in [(tex,'Base Color'),(normal,'Normal'),(rt,'Roughness')]:
  if not src:continue
  im=bpy.data.images.load(str(src),check_existing=True);im.colorspace_settings.name='sRGB' if slot=='Base Color' else 'Non-Color';im.pack()
  node=nt.nodes.new('ShaderNodeTexImage');node.image=im
  if slot=='Normal':
   if name in ('沥青 · 补丁与裂纹','旧水泥方砖','草皮'):
    fine=nt.nodes.new('ShaderNodeUVMap');fine.uv_map='细部';nt.links.new(fine.outputs[0],node.inputs['Vector'])
   nm=nt.nodes.new('ShaderNodeNormalMap');nm.inputs['Strength'].default_value=.32;nt.links.new(node.outputs[0],nm.inputs['Color']);nt.links.new(nm.outputs[0],b.inputs[slot])
  else:nt.links.new(node.outputs[0],b.inputs[slot])
  if slot=='Base Color':nt.nodes.active=node
 M[name]=m;return m
def coll(name,parent=None):
 c=bpy.data.collections.new(name);(parent or bpy.context.scene.collection).children.link(c);return c
class Batch:
 def __init__(self):self.v=[];self.f=[];self.m=[];self.uv=[];self.sm=[]
 def face(self,p,m,uv=None,smooth=False):
  a=len(self.v);p=[tuple(q) for q in p]
  if uv is None:
   normal=(Vector(p[1])-Vector(p[0])).cross(Vector(p[2])-Vector(p[0]));axis=max(range(3),key=lambda a:abs(normal[a]));uv=[(q[(axis+1)%3],q[(axis+2)%3]) for q in p]
   if m in ('沥青 · 补丁与裂纹','旧水泥方砖','草皮'):uv=[((q[0]+44.4)/88.8,(q[1]+44.4)/88.8) for q in p]
   elif m=='镀锌折板' and axis==2:uv=[(q[0]/7.2,(q[1]+1.80+(2.95 if q[1]<0 else -2.95))/3.60) for q in p]
   elif m in ('路标黄','路标白'):uv=[(q[0]/2.7,q[1]/2.7) for q in p]
   elif m=='旧漆钢构' and axis!=2:uv=[((q[0]+q[1])*.47,max(.003,min(.994,(q[2]-.14)/3.15))) for q in p]
  self.v.extend(p);self.f.append(tuple(range(a,a+len(p))));self.m.append(m);self.uv.extend(uv);self.sm.append(smooth)
 def box(self,c,size,m):
  x,y,z=c;dx,dy,dz=(s*.5 for s in size)
  v=[(x+dx*i,y+dy*j,z+dz*k) for k in (-1,1) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
  for ix in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:self.face([v[i] for i in ix],m)
 def beam(self,p,q,w,h,m):
  a,b=Vector(p),Vector(q);d=(b-a).normalized()
  s=d.cross(Vector((0,0,1)))
  if s.length<.001:s=d.cross(Vector((0,1,0)))
  s=s.normalized()*w/2;t=d.cross(s).normalized()*h/2
  ends=[[v-s-t,v+s-t,v+s+t,v-s+t] for v in (a,b)]
  self.face(list(reversed(ends[0])),m);self.face(ends[1],m)
  for i in range(4):self.face([ends[0][i],ends[0][(i+1)%4],ends[1][(i+1)%4],ends[1][i]],m)
 def tube(self,pts,r,m,n=9):
  pts=[Vector(p) for p in pts];rings=[]
  for i,p in enumerate(pts):
   tangent=(pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)]).normalized()
   if i==0:side=tangent.cross(Vector((0,0,1)) if abs(tangent.z)<.88 else Vector((0,1,0))).normalized()
   else:side=(side-tangent*side.dot(tangent)).normalized()
   second=tangent.cross(side);radius=r[i] if isinstance(r,(list,tuple)) else r
   rings.append([p+radius*(side*math.cos(j*math.tau/n)+second*math.sin(j*math.tau/n)) for j in range(n)])
  self.face(list(reversed(rings[0])),m);self.face(rings[-1],m)
  for a,b in zip(rings,rings[1:]):
   for j in range(n):
    k=(j+1)%n;self.face([a[j],a[k],b[k],b[j]],m,smooth=True)
 def ell(self,c,rad,m,n=14,k=8):
  x,y,z=c;dx,dy,dz=rad
  def pt(i,j):
   a=math.tau*j/n;v=-math.pi/2+math.pi*i/k;return (x+dx*math.cos(v)*math.cos(a),y+dy*math.cos(v)*math.sin(a),z+dz*math.sin(v))
  for i in range(k):
   for j in range(n):
    p=[pt(i,j),pt(i,j+1),pt(i+1,j+1),pt(i+1,j)];self.face(p[1:] if i==0 else (p[:3] if i==k-1 else p),m,smooth=True)
 def build(self,name,collection):
  if not self.f:return
  me=bpy.data.meshes.new(name);me.from_pydata(self.v,[],self.f);me.update()
  mats=list(dict.fromkeys(self.m));lookup={s:i for i,s in enumerate(mats)}
  for s in mats:me.materials.append(M[s])
  me.polygons.foreach_set('material_index',[lookup[m] for m in self.m]);me.polygons.foreach_set('use_smooth',self.sm)
  uv=me.uv_layers.new();uv.data.foreach_set('uv',[s for p in self.uv for s in p])
  if any(k in mats for k in ('沥青 · 补丁与裂纹','旧水泥方砖','草皮')):
   uv.name='场地';uv2=me.uv_layers.new(name='细部');uv2.data.foreach_set('uv',[f for u,v,z in self.v for f in (u/3.4,v/3.4)]);me.uv_layers.active_index=0;uv.active_render=True
  ob=bpy.data.objects.new(name,me);collection.objects.link(ob);return ob
def instance(source,name,coll,x,y,z=0,angle=0,scale=1):
 o=bpy.data.objects.new(name,source.data if hasattr(source,'data') else source);coll.objects.link(o);o.location=(x,y,z);o.rotation_euler.z=angle
 o.scale=(scale,)*3 if isinstance(scale,(int,float)) else scale;return o
def template(batch,name):
 c=bpy.data.collections.new(name+'源');return batch.build(name,c)
