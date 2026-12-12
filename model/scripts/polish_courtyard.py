"""Second reference pass. Open 小区场景_参考图复原.blend and run this script in Blender."""
import math
import random
import sys
import subprocess
import tempfile
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from courtyard_mesh import Batch,M,mat,coll,instance
from courtyard_parking import automobile,wheel_bin,open_basket
from courtyard_growing import creeper,gardens,flower_clump,cabbage
from courtyard_furniture import post,BLUE,YELLOW,seat,ping_pong
s=bpy.context.scene
root=bpy.data.objects['场地 · 独立地块']
env=bpy.data.collections['场地 · 独立地块']
local=bpy.data.collections['09 邻里活动及生活设施']
plants=bpy.data.collections['11 菜畦、野花与地被']
wallcol=bpy.data.collections['10 院墙、架空线与交通细节']
cars=bpy.data.collections['08 居民汽车']
studio=bpy.data.collections['展示相机与日光']
M.update({m.name:m for m in bpy.data.materials})
p=Path(tempfile.gettempdir())/'zhiyan-reference-detail';p.mkdir(exist_ok=True)
rng=random.Random(72992)
def finish(b,name,c,pos=(0,0,.118),angle=0):
    ob=b.build(name,c);ob.parent=root
    ob.location=pos;ob.rotation_euler.z=angle
    return ob
def remove(name):
    ob=s.objects.get(name)
    if ob:bpy.data.objects.remove(ob,do_unlink=True)
def newmap(name):
    im=bpy.data.images.load(str(p/name),check_existing=True)
    if not im.packed_file:im.pack()
    return im
def material_input(m,channel):
    b=m.node_tree.nodes.get('Principled BSDF')
    if not b or not b.inputs[channel].links:return
    node=b.inputs[channel].links[0].from_node
    if node.type=='TEX_IMAGE':return node
affected=[]
for m in bpy.data.materials:
    if m.node_tree and (m.name.startswith('旧屋面') and m.name.endswith(' roof') or m.name.startswith(('背墙 · 风化抹灰','Detail • wall-'))):
        n=material_input(m,'Base Color')
        if n and n.image and n.image.packed_file:
            name=n.image.name
            (p/('source-'+name)).write_bytes(n.image.packed_file.data);affected.append((n,name))
if not (p/'base-roads.jpg').exists():
    packed=bpy.data.images.get('roads.jpg') or material_input(M['沥青 · 补丁与裂纹'],'Base Color').image
    (p/'base-roads.jpg').write_bytes(packed.packed_file.data)
if not all((p/n).exists() for n in ['court-worn.jpg','courtyard-road-aged.jpg','autoplate3.jpg','bin-print0.jpg']+['age-'+im for _,im in affected]):
    subprocess.run(['python',str(HERE/'courtyard_patina.py'),str(p)],check=True)
if not (p/'turf-and-trampled-soil.jpg').exists() or not (p/'sky-glass.jpg').exists():
    if not (p/'base-lawn.jpg').exists():
        im=material_input(M['草皮'],'Base Color').image
        (p/'base-lawn.jpg').write_bytes(im.packed_file.data)
    subprocess.run(['python',str(HERE/'courtyard_turf.py'),str(p)],check=True)
material_input(M['草皮'],'Base Color').image=newmap('turf-and-trampled-soil.jpg')
for n in M['草皮'].node_tree.nodes:
    if n.type=='NORMAL_MAP':n.inputs['Strength'].default_value=.105
remove('林下健身 · 压实土地面')
remove('邻里休息角 · 旧地坪')
for o in list(s.objects):
    if o.name.startswith('木条垃圾桶') and (o.location.x+18.2)**2+(o.location.y+33.3)**2<5:
        remove(o.name)
for n,name in affected:n.image=newmap('age-'+name)
rmat=M['沥青 · 补丁与裂纹']
material_input(rmat,'Base Color').image=newmap('courtyard-road-aged.jpg')
rr=newmap('courtyard-road-rough.jpg');rr.colorspace_settings.name='Non-Color'
material_input(rmat,'Roughness').image=rr
for n,c,r,me in [
    ('藤本木茎','594a35',.90,0),('藤叶 · 墨绿','34442a',.76,0),('藤叶 · 橄榄','526139',.80,0),
    ('藤叶 · 叶背','667345',.82,0),('藤叶 · 浅梢','79874d',.78,0),('藤叶 · 黄绿','8d8a4e',.82,0),
    ('磨旧木条','8b7454',.88,0),('轮毂银','a5a5a0',.32,.79),('亮窗边','a2aaa9',.29,.76),
    ('车身护条','555651',.61,.19),('底盘黑','282a27',.75,.08),('轮胎侧壁','262827',.87,0),('刹车盘','66665f',.49,.82),
    ('汽车玻璃','47555b',.16,.40),('钣金接缝','41403a',.73,.14),('灯组玻璃','c2c4ac',.28,.46),
    ('尾灯罩','933b34',.29,.15),('琥珀转向灯','b19150',.40,.21),('畦沟湿土','504436',.99,0),
    ('旧竹竿','8e8162',.87,0),('土棕砖','6c5545',.92,0),('埂石灰','979081',.91,0),
    ('菜青','63774e',.89,0),('盆壁陶红','895a43',.89,0),('褪陶','a78463',.86,0),('旧搪瓷','b5ad99',.54,.13),
    ('月季旧粉','af7977',.9,0),('黄白野花','e2cf92',.90,0),('遗落枯叶','8b764d',.94,0),
    ('台边泛白','c7c6b4',.82,0),('台面绿漆','718880',.69,0),('旧球网','8d6050',.86,.15),
]:
    mat(n,c,r,me)
for i in range(4):
    mat('车牌'+str(i),'506283',.58,.10,p/f'autoplate{i}.jpg')
for i in range(2):
    mat('分类印刷'+str(i),'a1ad9b',.74,0,p/f'bin-print{i}.jpg')
mat('旧活动场面层','918b7d',.93,0,p/'court-worn.jpg')
for name in ['居民车 蓝灰','居民车 米金','居民车 枣红','居民车 银灰','汽车玻璃']:
    bs=M[name].node_tree.nodes.get('Principled BSDF')
    bs.inputs['Coat Weight'].default_value=.47 if name!='汽车玻璃' else .77
    bs.inputs['Coat Roughness'].default_value=.21
glass=M['汽车玻璃'];bs=glass.node_tree.nodes.get('Principled BSDF');n=glass.node_tree.nodes.new('ShaderNodeTexImage')
n.image=newmap('sky-glass.jpg');glass.node_tree.links.new(n.outputs[0],bs.inputs['Base Color'])
# Align and group car geometry at the original four reserved poses.
for j,body in enumerate(['居民车 蓝灰','居民车 米金','居民车 枣红','居民车 银灰']):
    old=s.objects['居民轿车 0'+str(j+1)]
    pose=old.location.copy();angle=old.rotation_euler.z
    remove(old.name)
    vehicle=automobile(body,j)
    offset=0
    for f,surface in zip(vehicle.f,vehicle.m):
        if surface=='汽车玻璃':
            for k in range(len(f)):
                px,py,pz=vehicle.v[f[k]]
                vehicle.uv[offset+k]=((px+.41*py+2.3)/4.6,min(.985,max(.018,(pz-.90)/.58)))
        offset+=len(f)
    ob=finish(vehicle,'居民轿车 0'+str(j+1),cars,pose,angle+[.009,-.018,.022,-.014][j])
    ob.scale=[(.963,.98,.98),(1.023,.988,1),(.987,1.012,.97),(1.04,1.008,1.01)][j]
    bm=bmesh.new();bm.from_mesh(ob.data);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00001)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    for e in bm.edges:
        if len(e.link_faces)==2 and (e.link_faces[0].material_index!=e.link_faces[1].material_index or e.calc_face_angle()>.68):e.smooth=False
    bm.to_mesh(ob.data);bm.free()
for color in ('蓝','绿','灰'):remove('带轮分类桶 '+color)
finish(open_basket(),'垃圾收集点 · 敞口木条桶',local,(-18.16,-33.97,.137))
for j,(x,color,label) in enumerate([(-17.13,'蓝',0),(-16.11,'绿',1)]):
    finish(wheel_bin('垃圾桶 · '+color,'分类印刷'+str(label)),'垃圾收集点 · '+color+'色翻盖分类桶',local,(x,-33.97,.137),-.044+.065*j)

# The divider runs from the diagonal entry verge all the way to the outer garden corner.
for n in ['菜园与停车区之间的旧墙','菜园墙头 · 垂挂爬藤','八方菜畦 · 畦埂和砖边','畦内分行青菜与葱叶',
          '健身场 · 分缝水泥地坪','攀爬云梯','活动区 · 低栏','双脚漫步机 B','三位转腰器','低位活动杠',
          '乒乓球台及金属网','活动区旁座椅 1','活动区旁座椅 2']:remove(n)
X=-13.29;A=-43.89;B=-21.26;H=1.86
b=Batch();count=7
for k in range(count):
    y0=A+(B-A)*k/count+.105;y1=A+(B-A)*(k+1)/count-.105
    for sign in (-1,1):
        x=X+.103*sign
        pts=[(x,y0,.055),(x,y1,.055),(x,y1,H),(x,y0,H)]
        uv=[(k*.72,0),((k+1)*.72,0),((k+1)*.72,1),(k*.72,1)]
        if sign<0:pts.reverse();uv.reverse()
        b.face(pts,'旧院墙',uv)
    b.box((X,(y0+y1)/2,.090),(.221,y1-y0,.18),'老墙湿脚')
    b.box((X,(y0+y1)/2,H+.032),(.263,y1-y0,.064),'压顶水泥')
for i in range(count+1):
    y=A+(B-A)*i/count
    b.box((X,y,(H+.075)/2),(.296,.23,H+.075),'路缘浅')
    b.box((X,y,H+.095),(.33,.275,.055),'压顶水泥')
finish(b,'菜园与停车区之间的旧墙',wallcol)
for side,title in [(-1,'车场面'),(1,'菜园面')]:
    foliage,stems=creeper(X,A,B,H,side)
    finish(foliage,'爬山虎 · '+title+'三裂叶与墙顶叶毯',plants)
    finish(stems,'爬山虎 · '+title+'木质主蔓与叶柄',plants)
for b,n in zip(gardens(),['菜畦 · 参差砖埂和畦沟','菜畦 · 青菜葱苗与爬豆','菜畦 · 竹架和细铁丝围栏']):finish(b,n,plants)

# At the original top-view coordinates the concrete projects beyond the table and meets the ivy wall.
xmin,xmax,ymin,ymax=-11.60,-1.45,-36.19,-22.12
b=Batch()
for j in range(8):
    for i in range(6):
        u=(xmax-xmin)/6;v=(ymax-ymin)/8
        x0=xmin+i*u+.007;x1=x0+u-.014;y0=ymin+j*v+.007;y1=y0+v-.014
        for z,matname in [(.078,'旧活动场面层')]:
            pts=[(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)]
            b.face(pts,matname,[((y-ymin)/(ymax-ymin),(x-xmin)/(xmax-xmin)) for x,y,z in pts])
        for a,c in zip(pts,pts[1:]+pts[:1]):b.face([(a[0],a[1],0),(c[0],c[1],0),c,a],'路缘深')
finish(b,'健身场 · 磨耗分缝水泥地坪',local)
b=ping_pong()
# The model photograph shows a faded red perforated metal net and broad white painted edges.
for j,m in enumerate(b.m):
    if m=='乒乓台 · 褪绿':b.m[j]='台面绿漆'
    elif m=='路标白':b.m[j]='台边泛白'
    elif m=='钢丝':b.m[j]='旧球网'
for y in (-.737,.737):b.box((0,y,.779),(2.73,.032,.004),'台边泛白')
for x in (-1.35,1.35):b.box((x,0,.780),(.036,1.52,.004),'台边泛白')
b.box((0,0,.927),(.028,1.68,.037),'旧球网')
ob=finish(b,'乒乓球台及金属网',local,(-4.65,-29.60,.198),math.pi/2)
ob.scale=(1.27,1.19,1.10)
# Raised horizontal bars in the reference have a pair of longitudinal rails, with open space below them.
b=Batch()
for x in (-1.56,1.56):
    for y in (-.37,.37):post(b,x,y,1.48,.05)
for y in (-.37,.37):b.tube([(-1.56,y,1.5),(1.56,y,1.5)],.029,YELLOW,12)
finish(b,'健身场 · 双杠',local,(-4.85,-23.74,.196),0)
b=Batch()
for j in range(5):post(b,j*.95,0,1.20+.10*(j%2))
for j in range(4):b.tube([(j*.95,0,1.15),((j+1)*.95,0,1.15)],.026,YELLOW,10)
finish(b,'健身场 · 连排蓝柱拉伸杠',local,(-10.51,-25.97,.196),-math.pi/2)
b=Batch()
for i in range(3):
    xx=(i-1)*.47
    b.box((xx,0,.77),(.414,.041,.76),'护栏灰绿')
    for k in range(3):b.box((xx,-.026,.57+k*.171),(.328,.012,.066),['布 · 灰粉','布 · 米白','布 · 靛青'][k])
for xx in (-.72,.72):b.tube([(xx,0,0),(xx,0,1.31)],.033,'护栏灰绿')
finish(b,'活动场 · 公园须知小栏',local,(-7.94,-35.43,.196),0)
for j,y in enumerate([-30.70,-32.20]):
    ob=finish(seat(),'活动区旁座椅 '+str(j+1),local,(-2.45,y,.196),math.pi/2)
    ob.scale=(1.18,1.18,1.18)
# Move just the crowns that obscure the exercise apparatus or take the place of the young trees between the wall and bins.
for ob in list(s.objects):
    if not ob.name.startswith(('阔叶乔木','庭院乔木','补植庭院乔木')):continue
    x,y=ob.location.xy
    if -21<x<-12 and -32<y<-22:
        ob.location.x=-16.77;ob.location.y=-27.66;ob.scale*=.71
    if -13<x<-1 and -21.1<y<-16.4:
        ob.location.x=.85;ob.location.y=-18.8
young=next(o for o in s.objects if o.name.startswith('阔叶乔木'))
for idx,(x,y,sz) in enumerate([(-8.86,-40.29,.70),(-2.41,-36.79,.55)]):
    ob=instance(young,'菜圃旁小乔木 '+str(idx+1),plants,x,y,.14,rng.random()*6.28,(sz*.75,sz*.72,sz))
    ob.parent=root
# A slipped length of lower hedge covers the wall foot, with visible gaps around the piers.
hedge=next(o for o in s.objects if o.name.startswith('常绿灌木 '))
for j in range(42):
    y=A+.27+j*.526
    if j in (0,12,13,32,33):continue
    x=X-.38+rng.uniform(-.08,.08)
    ob=instance(hedge,'院墙根绿篱 '+str(j+1),plants,x,y,.119,rng.random()*6.28,(.76,.90,rng.uniform(.56,.91)));ob.parent=root
# Old boxed hedges below the long building concealed the frontage. Replace them with separate pots of different ages.
for ob in list(s.objects):
    if ob.name.startswith(('常绿灌木','花池细枝')):
        x,y=ob.location.xy
        if 2.50<x<32.1 and -34.1<y<-31.48:remove(ob.name)
b=Batch();flowers=Batch()
for j in range(62):
    x=2.85+j*.45+rng.uniform(-.14,.14);y=-32.66+rng.uniform(-.20,.30)
    if min(abs(x-t) for t in (9.72,24.29))<1.55 or min(abs(x-t) for t in (4.0,5.55,14.15,18.2,28.3))<.57:continue
    r=rng.uniform(.145,.32);h=r*rng.uniform(1.11,1.69)
    pot=rng.choice(['盆壁陶红','褪陶','旧搪瓷','畦沟湿土'])
    b.tube([(x,y,.01),(x,y,.04),(x,y,h-.05),(x,y,h),(x,y,h+.022)],[r*.65,r*.76,r*.94,r*1.04,r*1.04],pot,16)
    b.tube([(x,y,h+.023),(x,y,h+.024)],r*.94,'畦沟湿土',16)
    cabbage(flowers,x,y,h+.024,r*rng.uniform(1.13,1.6),0)
    for k in range(rng.randint(1,5)):
        flower_clump(flowers,x+rng.uniform(-.1,.1),y+rng.uniform(-.09,.09),h+.025,r*rng.uniform(.9,1.85),rng.choice(['月季旧粉','白花','黄白野花']))
finish(b,'临街陶盆 · 错落盆沿与盆土',local,(0,0,.142))
finish(flowers,'临街陶盆 · 月季雏菊和观叶植物',plants,(0,0,.142))
# Wildflowers grow in groups on undisturbed ground. Keep hard surfaces and frequently used soil patches clear.
from mathutils.bvhtree import BVHTree
grass=s.objects['草地及外围绿化']
tree=BVHTree.FromPolygons([grass.matrix_world@v.co for v in grass.data.vertices],[tuple(f.vertices) for f in grass.data.polygons])
def turf(x,y):
    if not tree.ray_cast((x,y,.9),(0,0,-1),2)[0]:return False
    if -13.8<x<1.4 and -44<y<-21.5:return False
    if -9.2<x<-.8 and -22.3<y<-16.8:return False
    if 16<x<22.2 and -5.9<y<0:return False
    return True
for j in range(13):
    b=Batch()
    for k in range(37):
        x,y=rng.uniform(-44,44),rng.uniform(-44,44)
        if not turf(x,y):continue
        col=rng.choices(['白花','黄白野花','黄花'],[7,4,2])[0]
        r=rng.uniform(.195,.30)
        for l in range(rng.randint(12,32)):
            xx=x+rng.gauss(0,.51);yy=y+rng.gauss(0,.45)
            if turf(xx,yy):flower_clump(b,xx,yy,0,r*rng.uniform(.73,1.17),col)
    if b.f:finish(b,'绿地开花草丛 '+str(j+1),plants)
b=Batch()
for k in range(310):
    x=rng.uniform(-20,-13.70);y=rng.uniform(-33,-23.80)
    if turf(x,y):
        flower_clump(b,x,y,0,rng.uniform(.19,.38),rng.choice(['白花','黄白野花','黄花']))
finish(b,'墙外三角地 · 成簇的花草',plants)
# Small worn patches beside drains, individual cast-iron covers and leaves collected along the kerb.
b=Batch()
def metal_cover(x,y,rad):
    b.tube([(x,y,.003),(x,y,.010)],rad+.071,'钣金接缝',32)
    b.tube([(x,y,.010),(x,y,.019)],rad+.022,'氧化钢板',40)
    b.tube([(x,y,.019),(x,y,.022)],rad,'铸铁',40)
    for i in range(-4,5):
        yy=i*rad*.172;hx=math.sqrt(max(0,(rad*.86)**2-yy*yy))
        b.beam((x-hx,y+yy,.023),(x+hx,y+yy,.023),.011,.005,'氧化钢板')
    for sgn in (-1,1):b.box((x+rad*.65*sgn,y,.026),(.049,.016,.004),'底盘黑')
road=s.objects['小区道路与消防车道']
asphalt=BVHTree.FromPolygons([road.matrix_world@v.co for v in road.data.vertices],[tuple(f.vertices) for f in road.data.polygons])
for x,y in [(-25.25,-38.05),(-39.1,-29.32),(-18.13,-18.10),(17.25,-12.49),(29.47,-37.90),(23.98,24.1),(7.83,10.60)]:
    if asphalt.ray_cast((x,y,1),(0,0,-1),2)[0]:metal_cover(x,y,rng.uniform(.31,.42))
for j in range(140):
    x=rng.uniform(-26.9,-15.7);y=rng.uniform(-35.18,-34.62)
    if not asphalt.ray_cast((x,y,1),(0,0,-1),2)[0]:continue
    a=rng.random()*math.tau;r=rng.uniform(.019,.049);u,v=math.cos(a)*r,math.sin(a)*r
    b.face([(x-u,y-v,.009),(x-v*.48,y+u*.48,.014),(x+u,y+v,.008),(x+v*.48,y-u*.48,.012)],'遗落枯叶')
finish(b,'旧井框及路缘落叶',wallcol,(0,0,0))
# Use the long building’s actual door setbacks and retain an accessible walkway to each stoop.
for ob in s.objects:
    if ob.name.startswith('楼边停放两轮车'):
        x,y,z=ob.location
        if y<-30:ob.location.y=-33.49
# An oblique sun models the face of the plaster and the leaf canopy. A quieter neutral sky preserves shadow detail.
sun=next(o for o in studio.objects if o.type=='LIGHT' and o.data.type=='SUN')
sun.rotation_euler=Vector((-.71,.50,-1.25)).to_track_quat('-Z','Y').to_euler()
sun.data.angle=math.radians(2.9);sun.data.energy=3.15;sun.data.color=(1,.89,.76)
s.world.node_tree.nodes.get('Background').inputs[1].default_value=.38
hero=s.objects['参考图二 · 入口鸟瞰'];hero.data.ortho_scale=133.8
# Keep close-up cameras with the source file so vegetation can be checked from either side.
def camera(name,target,delta,scale):
    dest=Vector(target);data=bpy.data.cameras.new(name);ob=bpy.data.objects.new(name,data);studio.objects.link(ob)
    ob.location=dest+Vector(delta);ob.rotation_euler=(dest-ob.location).to_track_quat('-Z','Y').to_euler()
    data.type='ORTHO';data.ortho_scale=scale;data.clip_end=400
    return ob
camera('细节 · 健身场与爬山虎',(-6.3,-29.2,1.02),(-38,-38,32),32.8)
camera('细节 · 停车场与分类桶',(-20.65,-36.7,.77),(-14,-26,12.5),17.6)
camera('细节 · 墙顶叶层与墙根',(-13.3,-35.7,1.13),(-12,-10,6.5),7.2)
s.camera=hero
s.render.filepath='//../images/小区场景_老旧质感精修_入口鸟瞰.png'
s['参考图复核']='三视图对照。活动区、院墙藤蔓、楼前花盆和停车设施按斜视局部补模。沥青使用参考图中的净路面采样。'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(HERE.parent/'小区场景_老旧质感精修.blend'),compress=True)
print('SAVED DETAILED COURTYARD',len(s.objects),flush=True)
