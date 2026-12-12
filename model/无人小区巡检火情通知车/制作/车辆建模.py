"""在 Blender 后台运行。单位为米，车头朝 -X，车辆左侧为 -Y。"""
import bpy, bmesh, math, random, os, sys
from math import sin, cos, pi, tau, radians
from mathutils import Vector, Matrix
from pathlib import Path

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
NAME=BASE.name
PREVIEW=BASE.parents[1]/'images'/NAME
TEX=BASE/'贴图'
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=1
sc.render.fps=24
bpy.context.preferences.filepaths.save_version=0
V=Vector
def color(h):
    a=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in a)
def material(name,h,rough=.45,metal=.0,coat=0,emit=0,tex=None,alpha=False):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color(h),1);m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    for k,v in [('Base Color',m.diffuse_color),('Metallic',metal),('Roughness',rough),('Coat Weight',coat),('Coat Roughness',.23)]:
        bs.inputs[k].default_value=v
    if emit:
        bs.inputs['Emission Color'].default_value=m.diffuse_color
        bs.inputs['Emission Strength'].default_value=emit
    if tex:
        im=bpy.data.images.load(str(TEX/(tex+'.png')),check_existing=True);im.pack()
        n=m.node_tree.nodes.new('ShaderNodeTexImage');n.image=im
        m.node_tree.links.new(n.outputs['Color'],bs.inputs['Base Color'])
        if alpha:m.node_tree.links.new(n.outputs['Alpha'],bs.inputs['Alpha'])
    return m
red=material('消防红 · 双组份烤漆','a21b26',.35,.22,.19)
ruby=material('绛红 · 折边阴面','72202a',.36,.29,.29)
graph=material('深石墨 · 主舱粉末涂层','393d40',.47,.27,.09)
deck=material('炮铜灰 · 上盖钣金','44494c',.45,.32,.10)
rail=material('护栏 · 黑色电泳钢','363a3a',.33,.66,.14)
fend=material('轮眉 · 耐冲击涂层','3a3c3c',.68,.15,tex=None)
dark=material('结构钢 · 底盘防腐','292f30',.58,.48)
void=material('进风道及遮光层','151a1c',.65,.12)
seal=material('接缝 · 橡胶密封','212527',.80)
iron=material('铸件 · 细砂纹铁灰','505657',.5,.62)
steel=material('喷丸不锈钢','8b9293',.33,.83)
bright=material('切削亮边 · 镀镍','b5bdbb',.23,.90)
wheelmetal=material('轮盘 · 石墨金属','484d4d',.32,.78)
rubber=material('全地形胎 · 胎面橡胶','2a2a28',.86,tex=None)
blockrub=material('胎肩 · 弹性胶料','31312f',.82,tex=None)
yellow=material('工程黄 · 弹簧漆','e4a423',.39,.28,.15)
amber=material('琥珀色光学罩','ef941b',.21,.24,.36,.42)
signal=material('红色棱镜灯罩','b91527',.20,.25,.45,.45)
lightred=material('警灯 · 发光单元','ff4045',.23,.17,.4,1.4)
white=material('乳白光导 · 日行灯','e8f5f7',.19,.12,.30,5.4)
reflect=material('逆反射银白','d4d8ce',.37,.45)
warn=material('逆反射柠黄','ffc531',.37,.33)
optic=material('双目 · 蓝绿增透玻璃','153d49',.12,.67,.65)
violet=material('热像镜头 · 紫膜','382c4e',.105,.7,.65)
lenscore=material('光阑深色玻璃','101b25',.12,.58,.5)
dust=material('轮眉缘 · 细小砂石擦痕','88857c',.64,.35)
decals={n:material('丝印 · '+n,'e8e8de',.56,.07,tex=n,alpha=True) for n in ['车侧中英文字标','车组编号','电气检修铭牌','轮胎硫化侧壁字']}

def collection(name):
    c=bpy.data.collections.new(name);sc.collection.children.link(c);return c
hull=collection('01 ｜ 车身与检修盖')
chassis=collection('02 ｜ 底盘与悬架')
wheels=collection('03 ｜ 六轮驱动与转向')
front=collection('04 ｜ 车首照明与防撞')
rear=collection('05 ｜ 车尾总成')
equip=collection('06 ｜ 火情感知与广播')
graphics=collection('07 ｜ 标志与反光带')
controls=collection('00 ｜ 行驶控制')
studio=collection('90 ｜ 摄影棚')
origins={}
def register(o,c,pos,parent):
    c.objects.link(o);p=V(pos)
    o.parent=parent;o.location=p-origins.get(parent,V((0,0,0)))
    origins[o]=p.copy()
    return o
def empty(name,c,pos=(0,0,0),parent=None,display=.07):
    o=bpy.data.objects.new(name,None);register(o,c,pos,parent)
    o.empty_display_type='PLAIN_AXES';o.empty_display_size=display;return o
root=empty('整车控制 ｜ FP-U06',controls,display=.28)
def axes(direction):
    k=V(direction).normalized()
    u=V((0,0,1)).cross(k)
    if u.length<.01:u=V((1,0,0))
    u=(u-k*k.dot(u)).normalized()
    return u,k.cross(u).normalized(),k
class Mesh:
    def __init__(self):
        self.v=[];self.f=[];self.m=[];self.sm=[]
    def verts(self,coords):
        i=len(self.v);self.v.extend(tuple(p) for p in coords);return list(range(i,len(self.v)))
    def face(self,ix,m,smooth=False):
        self.f.append(tuple(ix));self.m.append(m);self.sm.append(smooth)
    def bridge(self,a,b,m,smooth=False):
        for j in range(len(a)):
            k=(j+1)%len(a);self.face([a[j],a[k],b[k],b[j]],m,smooth)
    def loft(self,rings,m,side=None):
        ids=[self.verts(r) for r in rings]
        self.face(ids[0][::-1],m);self.face(ids[-1],m)
        for a,b in zip(ids,ids[1:]):
            if side is None:self.bridge(a,b,m)
            else:
                for i in range(len(a)):
                    j=(i+1)%len(a);self.face([a[i],a[j],b[j],b[i]],side[i])
    def prism(self,outline,offset,m):
        ds=V(offset);self.loft([outline,[V(p)+ds for p in outline]],m)
    def box(self,c,size,m):
        x,y,z=c;dx,dy,dz=[v/2 for v in size]
        self.prism([(x-dx,y-dy,z-dz),(x+dx,y-dy,z-dz),(x+dx,y+dy,z-dz),(x-dx,y+dy,z-dz)],(0,0,dz*2),m)
    def spin(self,c,axis,profile,m,n=40,smooth=True,closed=False,phase=0):
        # profile pairs (axial distance, radius), with optional hole when closed.
        u,v,k=axes(axis);c=V(c);rings=[]
        for h,r in profile:
            rings.append(self.verts([c+k*h+r*(u*cos(tau*j/n+phase)+v*sin(tau*j/n+phase)) for j in range(n)]))
        if closed:self.bridge(rings[-1],rings[0],m,smooth)
        else:self.face(rings[0][::-1],m);self.face(rings[-1],m)
        for a,b in zip(rings,rings[1:]):self.bridge(a,b,m,smooth)
    def rod(self,a,b,r,m,n=16):
        a,b=V(a),V(b);self.spin(a,b-a,[(0,r),((b-a).length,r)],m,n,smooth=n>8)
    def tube(self,pts,r,m,n=12):
        pts=[V(p) for p in pts];rings=[];side=None
        for i,p in enumerate(pts):
            k=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            if side is None:side=axes(k)[0]
            side=(side-k*side.dot(k)).normalized();v=k.cross(side)
            rings.append(self.verts([p+r*(side*cos(j*tau/n)+v*sin(j*tau/n)) for j in range(n)]))
        self.face(rings[0][::-1],m);self.face(rings[-1],m)
        for a,b in zip(rings,rings[1:]):self.bridge(a,b,m,True)
    def sweep(self,points,r,m,bend=.055,n=12):
        pts=[V(p) for p in points];out=[pts[0]]
        for a,b,c in zip(pts,pts[1:],pts[2:]):
            d=min(bend,(a-b).length*.42,(b-c).length*.42)
            p=b+(a-b).normalized()*d;q=b+(c-b).normalized()*d
            for j in range(7):
                t=j/6;out.append((1-t)**2*p+2*t*(1-t)*b+t*t*q)
        self.tube(out+[pts[-1]],r,m,n)
    def bolt(self,pos,normal,r=.012,m=steel):
        self.spin(pos,normal,[(-.002,r*1.18),(.0018,r*1.18)],iron,12)
        self.spin(pos,normal,[(.0016,r),(.0044,r),(.0055,r*.87)],m,6,False)
    def finish(self,name,c,parent=None,bev=0,origin=None):
        parent=root if parent is None and c!=studio else parent
        p=V(origin) if origin is not None else sum((V(v) for v in self.v),V((0,0,0)))/len(self.v)
        me=bpy.data.meshes.new(name);me.from_pydata([V(v)-p for v in self.v],[],self.f);me.update()
        mats=list(dict.fromkeys(self.m))
        for m in mats:me.materials.append(m)
        me.polygons.foreach_set('material_index',[mats.index(m) for m in self.m]);me.polygons.foreach_set('use_smooth',self.sm)
        bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free();me.update()
        uv=me.uv_layers.new(name='米制面投影');coords=[0.]*(len(me.loops)*2)
        from mathutils.geometry import normal
        for f in me.polygons:
            u,v,k=axes(f.normal if f.normal.length>.1 else (0,0,1))
            for j in f.loop_indices:
                co=me.vertices[me.loops[j].vertex_index].co
                coords[j*2]=co.dot(u)*3.0;coords[j*2+1]=co.dot(v)*3.0
        uv.data.foreach_set('uv',coords)
        o=register(bpy.data.objects.new(name,me),c,p,parent)
        if bev:
            b=o.modifiers.new('加工圆角','BEVEL');b.width=bev;b.segments=3;b.limit_method='ANGLE';b.angle_limit=radians(21);b.harden_normals=True
            n=o.modifiers.new('面法线','WEIGHTED_NORMAL');n.keep_sharp=True;n.weight=50
        return o
def block(name,p,size,m,c,parent=None,bev=.008):
    g=Mesh();g.box(p,size,m);return g.finish(name,c,parent,bev)
def shape(name,poly,offset,m,c,parent=None,bev=.003,origin=None):
    g=Mesh();g.prism(poly,offset,m);return g.finish(name,c,parent,bev,origin)
def decal(name,pts,key,c=graphics,parent=None):
    # Corners are bottom left, bottom right, top right, top left as seen by the reader.
    mid=sum((V(p) for p in pts),V((0,0,0)))/4
    me=bpy.data.meshes.new(name);me.from_pydata([V(p)-mid for p in pts],[],[(0,1,2,3)]);me.materials.append(decals[key])
    uv=me.uv_layers.new(name='丝印原稿')
    for loop,xy in zip(uv.data,[(0,0),(1,0),(1,1),(0,1)]):loop.uv=xy
    return register(bpy.data.objects.new(name,me),c,mid,parent or root)
def flat_side(xz,s,y):
    return [(x,s*y,z) for x,z in xz]
def side_plate(name,xz,s,y,thick,m,c=hull,parent=None,bev=.002):
    return shape(name,flat_side(xz,s,y),(0,s*thick,0),m,c,parent,bev)
def side_print(name,s,x1,x2,z1,z2,y,key,parent=None):
    if s>0:x1,x2=x2,x1
    return decal(name,[(x1,s*y,z1),(x2,s*y,z1),(x2,s*y,z2),(x1,s*y,z2)],key,parent=parent)
def cham_rect(a,b,c,d,r):
    return [(a+r,b),(c-r,b),(c,b+r),(c,d-r),(c-r,d),(a+r,d),(a,d-r),(a,b+r)]
def stage(file):
    source=HERE/file
    exec(compile(source.read_text(encoding='utf-8-sig'),str(source),'exec'),globals())
for file in ['车体与底盘.py','车轮与车灯.py','巡检与广播.py','外覆盖件精修.py','车首灯组.py','真实底盘.py','前杠精修.py','轮胎精修.py','广播号筒.py','消防喷枪.py','机盖进风口.py','巡检光学头.py','装配细节.py','车头钣金.py','前桥金工.py','表面装配.py','前灯光学.py','辅助灯光学.py','装配校准.py','行驶与交付.py']:
    stage(file)
