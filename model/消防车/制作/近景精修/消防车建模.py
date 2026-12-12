# 米制，车头 -X，驾驶员一侧 -Y。几何输入为收拢装配坐标。
import bpy,bmesh,sys,math,os,json,time,shutil
import numpy as np
from math import sin,cos,sqrt,pi,atan2,radians as rad
from mathutils import Vector as V, Matrix,Quaternion
from pathlib import Path
D=Path(__file__).resolve().parent
M=D.parents[1]
I=M.parents[1]/'images'/'消防车'
args=sys.argv[sys.argv.index('--')+1:]
stage=int(args[0]); mode=args[1] if len(args)>1 else '试验'
fine=stage>=2
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.render.fps=24
sc.frame_start=1;sc.frame_end=961
sc.name='四轴云梯消防车'
def collection(name):
 c=bpy.data.collections.new(name);sc.collection.children.link(c);return c
C=collection('整车总控')
piv={None:V((0,0,0))}
def node(name,pos=(0,0,0),par=None):
 o=bpy.data.objects.new(name,None);C.objects.link(o);o.parent=par
 piv[o]=V(pos);o.location=V(pos)-piv[par];o.empty_display_size=.055
 return o
root=node('消防车｜行驶中心',(6.01,0,0))
def sub(n,pos=(0,0,0),par=root):return node(n,pos,par)
mats={};sizes={};imgs={}
def mat(n,col,met=0,rough=.4,tex='',scale=.65,coat=0,trans=0,emit=0):
 m=bpy.data.materials.new(n);mats[n]=m;sizes[n]=scale
 m.use_nodes=True
 bs=m.node_tree.nodes.get('Principled BSDF')
 if stage<5 and n!='棚面':
  g=.06 if n in ('缝','胎','密封','格栅','座','底','橡胶') else (.18 if n in ('框','铸','内饰') else .49)
  col=(g,g,g);rough=.47;met=coat=emit=0;tex=''
  if trans: col=(.33,.36,.38)
 m.diffuse_color=(*col,1)
 for k,v in [('Base Color',(*col,1)),('Metallic',met),('Roughness',rough),('Coat Weight',coat),('Coat Roughness',.115),('Transmission Weight',trans),('IOR',1.48),('Emission Color',(*col,1)),('Emission Strength',emit)]:bs.inputs[k].default_value=v
 if tex:
  nodes=m.node_tree.nodes;link=m.node_tree.links.new
  for j,key in enumerate(['粗糙度','法线']):
   f=tex+key
   if f not in imgs:
    im=bpy.data.images.load(str(M/'贴图'/(f+'.png')));im.colorspace_settings.name='Non-Color';im.pack();imgs[f]=im
   t=nodes.new('ShaderNodeTexImage');t.image=imgs[f];t.location=(-780,180-j*360)
   if j:
    normal=nodes.new('ShaderNodeNormalMap');normal.location=(-420,-200)
    link(t.outputs[0],normal.inputs[1]);link(normal.outputs[0],bs.inputs['Normal'])
   else:link(t.outputs[0],bs.inputs['Roughness'])
 return n
red=mat('消防红',(.337,.006,.008),.37,.23,'烤漆',.48,.41)
wine=mat('暗红',(.26,.007,.009),.35,.28,'烤漆',.6,.38)
white=mat('白漆',(.86,.88,.9),.18,.27,'烤漆',.6,.43)
silver=mat('铝',(.455,.448,.447),.812,.29,'拉丝',.86)
metal=mat('钢',(.28,.295,.31),.84,.32,'拉丝',.72)
mirror=mat("后视镜镀银玻璃",(.801,.839,.861),1,.008,coat=.035)
chrome=mat('镀铬',(.73,.77,.82),.95,.155)
black=mat('框',(.019,.021,.024),.27,.364)
gap=mat('缝',(.003,.004,.006),.13,.48)
seal=mat('密封',(.012,.013,.015),0,.63)
tire=mat('胎',(.023,.022,.021),0,.68,'胎胶',.42)
rub=mat('橡胶',(.019,.018,.017),0,.62,'胎胶',.46)
iron=mat('铸',(.095,.10,.11),.75,.5,'铸件',.43)
base=mat('底',(.031,.036,.043),.56,.42,'铸件',.5)
grid=mat('格栅',(.05,.055,.061),.66,.34)
plate=mat('菱板',(.49,.51,.52),.69,.37,'踏板',.6)
seat=mat('座',(.022,.025,.028),0,.61,'胎胶')
inside=mat('内饰',(.078,.083,.088),.14,.51)
glass=mat('风挡',(.807,.896,.879),.012,.015,trans=.996,coat=.131)
lens=mat('灯罩',(.88,.95,1),.025,.046,trans=.97,coat=.24)
prism=mat('光学纹',(.65,.697,.73),.635,.119,'透镜',.154,.23,.137)
blue=mat('警蓝',(.003,.052,.52),.25,.17,coat=.65,trans=.28,emit=.32)
led=mat('蓝芯',(.061,.27,1),.13,.16,emit=19)
amber=mat('琥珀',(.99,.245,.006),.17,.23,coat=.6,emit=.36)
stop=mat('尾灯',(.62,.003,.003),.2,.19,coat=.55,emit=.14)
gold=mat('反光黄',(.91,.84,.00005),.25,.32,coat=.074,emit=.236)
locker=mat('舱内照明',(1,.92,.83),.03,.28,emit=7.4)
cream=mat('光带',(.94,.96,1),.25,.19,emit=.56)
brass=mat('黄铜',(.50,.29,.07),.74,.26)
hose=mat('胶管',(.34,.009,.006),.02,.53,'胎胶')
floor=mat('棚面',(.77,.78,.8),0,.72)
rim=mat('冲压钢圈',(.526,.498,.464),.807,.256,coat=.155)
darkAl=mat('滑道氧化铝',(.148,.157,.161),.89,.36,'拉丝')
shutterAl=mat('帘片铝',(.463,.47,.463),.62,.32)
B={};G='结构';P=root
def group(n,p=root):
 global G,P
 G=n;P=p
def mesh(v,f,m,b=0,sm=False):
 key=(G,P,m,round(b,6),sm,C)
 if key not in B:B[key]=([],[])
 vs,fs=B[key];l=len(vs)
 vs.extend(v);fs.extend([tuple(i+l for i in face) for face in f])
def loft(rows,m,b=0,closed=False,sm=False):
 v=sum(rows,[]);n=len(rows[0]);l=len(v);f=[]
 for i in range(0,l if closed else l-n,n):
  for j in range(n):
   a=i+j;c=i+(j+1)%n;f.append((a,c,(c+n)%l,(a+n)%l))
 if not closed:f.extend([tuple(reversed(range(n))),tuple(range(l-n,l))])
 mesh(v,f,m,b,sm)
def slab(poly,a,d,m,b=0,axis=1):
 def pt(p,q):
  x,y=p
  return (x,q,y) if axis==1 else (q,x,y) if axis==0 else (x,y,q)
 loft([[pt(p,q) for p in poly] for q in (a,d)],m,b)
def box(pos,dim,m,b=0,rot=None):
 x,y,z=[a*.5 for a in dim]
 def tr(v):return tuple(V(pos)+(rot@V(v) if rot else V(v)))
 loft([[tr((i*x,j*y,k*z)) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]] for k in (-1,1)],m,b)
def beam(a,c,w,h,m,b=.003):
 v=V(c)-V(a);box((V(a)+V(c))/2,(w,h,v.length),m,b,v.to_track_quat('Z','Y'))
X=(1,0,0);Y=(0,1,0);Z=(0,0,1)
def lathe(c,ax,profile,m,n=48,b=0,closed=False,sm=True):
 A=V(ax).normalized();U=V((0,0,1)) if abs(A.z)<.9 else V((1,0,0))
 U=A.cross(U).normalized();W=A.cross(U);O=V(c)
 rays=[U*cos(i*2*pi/n)+W*sin(i*2*pi/n) for i in range(n)]
 loft([[tuple(O+A*t+r*v) for v in rays] for t,r in profile],m,b,closed,sm)
def cyl(c,r,h,m,ax=Z,n=32,b=.002):
 lathe(c,ax,[(-h/2,r),(h/2,r)],m,n,b,False,n>10)
def rod(a,c,r,m,n=16,b=0):
 v=V(c)-V(a);cyl((V(a)+V(c))/2,r,v.length,m,v,n,b)
def tor(c,R,r,m,ax=Z,n=48,q=10):
 lathe(c,ax,[(r*sin(i*2*pi/q),R+r*cos(i*2*pi/q)) for i in range(q)],m,n,0,True)
def pipe(points,r,m,bend=.04,n=12):
 pts=list(map(V,points));path=[pts[0]]
 for i,v in enumerate(pts[1:-1],1):
  u=pts[i-1]-v;w=pts[i+1]-v;d=min(bend,u.length*.45,w.length*.45)
  for j in range(6):
   t=j/5;path.append(v+d*((1-t)**2*u.normalized()+t*t*w.normalized()))
 path.append(pts[-1]);rows=[];a=None
 for i,v in enumerate(path):
  t=(path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
  if a is None:a=t.orthogonal()
  a=(a-t*a.dot(t)).normalized();k=t.cross(a)
  rows.append([tuple(v+r*(a*cos(2*pi*j/n)+k*sin(2*pi*j/n))) for j in range(n)])
 loft(rows,m,sm=True)
def flush():
 global B
 for (g,p,m,b,sm,col),(vs,fs) in B.items():
  data=bpy.data.meshes.new(g+'·'+m);data.from_pydata((np.array(vs)-np.array(piv[p])).tolist(),[],fs)
  bm=bmesh.new();bm.from_mesh(data)
  if m in ('白漆','橡胶') and not b and not sm:bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001)
  bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
  if bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
  if b or sm:
   for face in bm.faces:face.smooth=True
   for e in bm.edges:
    e.smooth=e.calc_face_angle(0)<.79
  bm.to_mesh(data);bm.free();data.update()
  ob=bpy.data.objects.new(data.name,data);col.objects.link(ob);ob.parent=p;data.materials.append(mats[m])
  if m in ('风挡','灯罩','光学纹'):ob.visible_shadow=False
  if stage>=5 and m!='棚面':
   uv=data.uv_layers.new(name='米制展开')
   coords=np.array(vs)/sizes[m]
   values=np.empty((len(data.loops),2),dtype='f')
   for f in data.polygons:
    norm=V(f.normal);u=V(X) if abs(norm.x)<.8 else V(Y)
    w=norm.cross(u).normalized();u=w.cross(norm)
    values[f.loop_start:f.loop_start+f.loop_total]=coords[list(f.vertices)]@np.array([u,w]).T
   uv.data.foreach_set('uv',values.ravel())
  if b:
   mod=ob.modifiers.new('倒角','BEVEL');mod.width=b;mod.segments=3 if b>=.006 else 2;mod.limit_method='ANGLE';mod.angle_limit=.53;mod.harden_normals=True
   w=ob.modifiers.new('加权法线','WEIGHTED_NORMAL');w.keep_sharp=True
 B={}
sides=[(-1,'左'),(1,'右')]
axles=[1.41,3.01,5.405,6.625];R=.516
def arc(x,r,z=.516,lo=0,hi=180,n=36):
 return [(x+r*cos(rad(lo+(hi-lo)*j/n)),z+r*sin(rad(lo+(hi-lo)*j/n))) for j in range(n+1)]
def arch(x,s,outer,inner,m,depth=1.26,back=1.09):
 slab(arc(x,outer)+arc(x,inner,lo=180,hi=0),s*back,s*depth,m,.008)
def rounded(x0,x1,z0,z1,r,n=5):
 out=[]
 for x,z,a in [(x1-r,z1-r,0),(x0+r,z1-r,90),(x0+r,z0+r,180),(x1-r,z0+r,270)]:
  for j in range(n+1):out.append((x+r*cos(rad(a+90*j/n)),z+r*sin(rad(a+90*j/n))))
 return out
def part(name):
 print('生成',name,flush=True)
 exec(compile((D/(name+'.py')).read_text(encoding='utf-8-sig'),name,'exec'),globals())
barBlue=mat('蓝黑灯壳',(.008,.022,.059),.46,.249,coat=.229)
barGlow=mat('蓝色导光',(.007,.104,.62),.26,.135,coat=.48,emit=1.36)
barGlass=mat('导光棱镜',(.038,.195,.87),.134,.092,trans=.29,coat=.48,emit=.69)
caseYellow=mat('箱体黄',(.81,.393,.009))
caseOrange=mat('箱体橙',(.688,.148,.006))
caseDark=mat('工具箱黑',(.012,.013,.016))
bottle=mat('气瓶黄',(.72,.491,.005))
strap=mat('束带',(.016,.015,.012))
woven=mat('织物水带',(.58,.547,.486))
wall=mat('舱壁',(.174,.189,.204),.69)
part('舱内通用件')
part('驾驶室')
part('行走机构')
part('器材车身')
part('回转云梯')
flush()
if stage>=7:part('动作控制')
part('摄影交付')
