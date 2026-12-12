"""Refine the saved 88.8 m Blender scene. Run in Blender with the source file open."""
import math
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from courtyard_mesh import Batch, M, mat, coll, instance
import courtyard_furniture as furniture

ROOT = HERE.parent.parent
CACHE = Path(tempfile.gettempdir())/'zhiyan-reference-detail'
STEM = '小区场景_参考图复原'
rng = random.Random(93241)
scene = bpy.context.scene
env = bpy.data.collections['场地 · 独立地块']
existing = bpy.data.collections['07 乔木与灌木']
studio = bpy.data.collections['展示相机与日光']
BASE = .118
M.update({m.name:m for m in bpy.data.materials})
local = coll('09 邻里活动及生活设施',env)
boundary = coll('10 院墙、架空线与交通细节',env)
planting = coll('11 菜畦、野花与地被',env)
fixtures = coll('12 楼间晾晒与休憩',env)


def finish(batch,name,group,x=0,y=0,z=BASE,angle=0):
    ob=batch.build(name,group)
    ob.parent=bpy.data.objects['场地 · 独立地块']
    ob.location=(x,y,z)
    ob.rotation_euler.z=angle
    return ob


def ground_test(name):
    ob=scene.objects[name]
    mesh=ob.data
    tree=BVHTree.FromPolygons([ob.matrix_world@v.co for v in mesh.vertices],[tuple(p.vertices) for p in mesh.polygons])
    return lambda x,y:tree.ray_cast((x,y,1),(0,0,-1),2)[0] is not None


grass=ground_test('草地及外围绿化')
road=ground_test('小区道路与消防车道')
walk=ground_test('人行道及楼门铺装')
CACHE.mkdir(exist_ok=True)
if not all((CACHE/n).exists() for n in ('soil-cut.jpg','plaster.jpg','notice-0.jpg','notice-1.jpg','asphalt.jpg','court.jpg')):
    (CACHE/'base-roads.jpg').write_bytes(bpy.data.images['roads.jpg'].packed_file.data)
    subprocess.run(['python',str(HERE/'courtyard_surfaces.py'),str(CACHE)],check=True)
for n,c,r,m in [
    ('健身器械 · 靛蓝','315981',.59,.27),('健身器械 · 旧黄','d6aa3c',.6,.22),
    ('乒乓台 · 褪绿','58766c',.83,0),('夯土 · 休息角','685945',.97,0),('岗亭 · 灰绿','899188',.74,.15),
    ('岗亭 · 玻璃','4b5b59',.23,.36),('布 · 米白','cec6af',.95,0),
    ('布 · 灰粉','b48883',.98,0),('布 · 靛青','526573',.96,0),('布 · 鼠尾草','849486',.98,0),
    ('垃圾桶 · 绿','447154',.66,.02),('垃圾桶 · 蓝','466785',.66,.02),('垃圾桶 · 灰','807765',.69,.02),
    ('绝缘瓷','c1b59b',.39,.04),('架空线','39382e',.70,.14),
    ('老墙湿脚','686851',.92,0),('压顶水泥','989383',.86,0),('菜畦土','514130',.97,0),
    ('叶背灰绿','738653',.88,0),('嫩菜叶','83954c',.85,0),('老菜叶','4b653b',.9,0),
    ('深苔','4d5834',.96,0),('杂草绿','67733c',.93,0),('枯草尖','97905c',.94,0),
    ('白花','d1c6a4',.86,0),('黄花','c9a64f',.9,0),('小花芯','ad863a',.9,0),
    ('巷口砖红','8d6856',.90,0),('护栏灰绿','637b65',.74,.15),('褪色警示黄','c39a48',.87,0),
]:
    mat(n,c,r,m)
for name,col,filename in [('旧院墙','a59a80','plaster.jpg'),('地块土层','60513f','soil-cut.jpg'),('活动区 · 水泥','a09a89','court.jpg'),
                         ('公告画面0','b5b399','notice-0.jpg'),('公告画面1','b5b399','notice-1.jpg')]:
    mat(name,col,.9,0,CACHE/filename)
newroad=bpy.data.images.load(str(CACHE/'asphalt.jpg'));newroad.pack()
M['沥青 · 补丁与裂纹'].node_tree.nodes['Image Texture'].image=newroad

# Ground colour is baked into portable UV maps. The original geometry and detailed normals stay aligned.
if not all((CACHE/f).exists() for f in ('footways.jpg','meadow.jpg')):
    for filename,packed in [('base-lawn.jpg','lawn_atlas.jpg'),('base-walk.jpg','walk_atlas.jpg')]:
        (CACHE/filename).write_bytes(bpy.data.images[packed].packed_file.data)
    subprocess.run(['python',str(HERE/'courtyard_ground.py'),str(CACHE)],check=True)
for material,file in [('草皮','meadow.jpg'),('旧水泥方砖','footways.jpg')]:
    im=bpy.data.images.load(str(CACHE/file))
    im.pack()
    M[material].node_tree.nodes['Image Texture'].image=im

# The reference has a dark soil layer behind a narrow foot at the cut edge.
b=Batch()
for p,q in [((-45.11,-45.11),(45.11,-45.11)),((45.11,-45.11),(45.11,45.11)),((45.11,45.11),(-45.11,45.11)),((-45.11,45.11),(-45.11,-45.11))]:
    for j in range(20):
        a=tuple(p[i]+(q[i]-p[i])*j/20 for i in range(2));c=tuple(p[i]+(q[i]-p[i])*(j+1)/20 for i in range(2))
        b.face([(*a,-1.66),(*c,-1.66),(*c,-.035),(*a,-.035)],'地块土层',[(j*.37,0),((j+1)*.37,0),((j+1)*.37,1),(j*.37,1)])
finish(b,'地块剖面 · 表土及回填层',boundary,z=0)
# Point slightly outside the slab side face.
base=scene.objects['地块剖面 · 表土及回填层'];base.scale.x=base.scale.y=1.0004

def run_wall(p,q,h,title):
    dx,dy=q[0]-p[0],q[1]-p[1];length=math.hypot(dx,dy)
    count=max(1,round(length/3.65));b=Batch()
    for j in range(count):
        x0=j*length/count+.12;x1=(j+1)*length/count-.12
        high=h+rng.uniform(-.032,.032)
        for side in (-1,1):
            y=side*.102
            uv=[(j*.65,0),((j+1)*.65,0),((j+1)*.65,.99),(j*.65,.99)]
            pts=[(x0,y,.10),(x1,y,.10),(x1,y,high),(x0,y,high)]
            if side>0:pts.reverse();uv.reverse()
            b.face(pts,'旧院墙',uv)
        b.box(((x0+x1)/2,0,.104),(x1-x0,.232,.208),'老墙湿脚')
        b.box(((x0+x1)/2,0,high+.035),(x1-x0,.268,.07),'压顶水泥')
    for j in range(count+1):
        x=j*length/count
        b.box((x,0,(h+.11)/2),(.245,.31,h+.11),'路缘深')
        b.box((x,0,h+.14),(.30,.37,.068),'压顶水泥')
    finish(b,title,boundary,*p,angle=math.atan2(dy,dx))

# Outer masonry follows planted frontage. Through roads, service bays and the open foreground keep their mouths.
for axis,sgn,h in [('x',1,1.83),('y',1,1.65)]:
    fixed=44.15*sgn
    pos=lambda t:(fixed,t) if axis=='x' else (t,fixed)
    start=None
    for j in range(357):
        t=-44.12+j*.25
        ok=t<44.15 and grass(*pos(t))
        if ok and start is None:start=t
        if not ok and start is not None:
            if t-start>1.65:run_wall(pos(start+.08),pos(t-.16),h,'分段院墙 '+axis+str(sgn)+' '+str(j))
            start=None

# Slab joints and garden plot edging. Local coordinates keep individual facilities editable.
paved=(-11.05,-1.55,-35.85,-22.35)
xmin,xmax,ymin,ymax=paved
b=Batch();nx,ny=6,8
for i in range(nx):
    for j in range(ny):
        sx=(xmax-xmin)/nx;sy=(ymax-ymin)/ny
        b.box((xmin+(i+.5)*sx,ymin+(j+.5)*sy,.043),(sx-.019,sy-.019,.086),'活动区 · 水泥')
finish(b,'健身场 · 分缝水泥地坪',local)
z=BASE+.086
for name,maker,x,y,angle in [
    ('乒乓球台及金属网',furniture.ping_pong,-4.75,-29.7,math.pi/2),
    ('攀爬云梯',furniture.climber,-4.75,-23.55,0),
    ('双脚漫步机 A',furniture.walker,-9.8,-24.1,math.pi/2),
    ('双脚漫步机 B',furniture.walker,-9.8,-26.45,math.pi/2),
    ('三位转腰器',furniture.waist_turner,-9.6,-30.4,0),
    ('低位活动杠',furniture.walker,-9.6,-33.2,math.pi/2),
]:finish(maker(),name,local,x,y,z,angle)
# Six worn concrete flags join the new exercise square to the long building’s approach.
b=Batch()
for i in range(6):
    for j in range(2):
        b.box((-1.55+(i+.5)*.54,-29.27+j*.60,.038),(.528,.586,.076),'活动区 · 水泥')
finish(b,'活动场至住宅散水的连接步道',local)
# Short painted railing at the paving edge leaves access at both ends.
b=Batch()
for i in range(4):
    y=-34.1+i*.91
    b.tube([(-6.88,y,.0),(-6.88,y,1.01)],.031,'护栏灰绿',8)
for z1 in (.23,.52,.83):
    b.tube([(-6.88,-34.1,z1),(-6.88,-31.37,z1)],.021,'护栏灰绿')
finish(b,'活动区 · 低栏',local,z=z)

def leaves(b,x,y,z,r,kind):
    for j in range(8):
        a=j*2.4+rng.uniform(-.28,.28);u,v=math.cos(a),math.sin(a)
        l=r*rng.uniform(.65,1.12);w=l*(.30 if kind==0 else .115)
        tip=(x+l*u,y+l*v,z+l*rng.uniform(.48,1.22));mid=(x+l*.48*u,y+l*.48*v,z+l*.64)
        left=(mid[0]-v*w,mid[1]+u*w,mid[2]-.034);right=(mid[0]+v*w,mid[1]-u*w,mid[2]-.031)
        m=rng.choice(['叶背灰绿','嫩菜叶','老菜叶'])
        b.face([(x,y,z),right,mid,left],m);b.face([left,mid,right,tip],m)

garden_bounds=(-12.15,-1.15,-43.05,-36.75)
b=Batch();veg=Batch()
for i in range(4):
    for j in range(2):
        x=-10.8+i*2.77;y=-41.77+j*3.21
        b.box((x,y,.064),(2.40,2.68,.123),'菜畦土')
        for dx in (-1.20,1.20):b.box((x+dx,y,.089),(.095,2.78,.178),'巷口砖红')
        for dy in (-1.36,1.36):b.box((x,y+dy,.091),(2.49,.088,.182),'路缘深')
        for k in range(5):
            xx=x+(k-2)*.41
            b.tube([(xx,y-1.21,.12),(xx,y+1.21,.12)],.077,'菜畦土',8)
            for l in range(7):
                if rng.random()<.08:continue
                leaves(veg,xx+rng.uniform(-.06,.06),y+(l-3)*.35+rng.uniform(-.05,.05),.16,rng.uniform(.13,.25),(i+j)%2)
finish(b,'八方菜畦 · 畦埂和砖边',planting);finish(veg,'畦内分行青菜与葱叶',planting)
run_wall((-13.36,-43.83),(-13.36,-32.72),1.58,'菜园与停车区之间的旧墙')
# Clear plantings displaced by the new paving and crops, including hedge roots just within the border.
for ob in list(existing.objects):
    if ob.type!='MESH':continue
    x,y=ob.location.xy
    if any(a-.28<x<b+.28 and c-.28<y<d+.28 for a,b,c,d in (paved,garden_bounds)):
        bpy.data.objects.remove(ob,do_unlink=True)

for i,c in enumerate(('绿','蓝','灰')):
    finish(furniture.wheeled_bin('垃圾桶 · '+c),'带轮分类桶 '+c,local,-15.33,-34.50-i*.80,BASE,-math.pi/2)
finish(furniture.kiosk(),'西侧入口 · 值班岗亭',local,-39.45,11.36,BASE,math.pi/2)
for i,(x,y,ang) in enumerate([(-5.55,22.16,math.pi/2),(-8.4,20.9,math.pi/2),(19.0,6.75,.13)]):
    finish(furniture.clothesline(),'楼间晾衣架 '+str(i+1),fixtures,x,y,BASE,ang)
for i,y in enumerate((-.72,-4.05)):
    finish(furniture.display_board(i),'邻里公告栏 '+str(i+1),fixtures,15.76,y,BASE,-math.pi/2)
x,y=19.35,-2.85
b=Batch();b.box((0,0,.023),(4.65,4.18,.046),'夯土 · 休息角')
finish(b,'邻里休息角 · 旧地坪',fixtures,x,y)
finish(furniture.seat(False),'邻里棋桌',fixtures,x,y,BASE+.046)
for j in range(4):
    a=j*math.pi/2+.18
    finish(furniture.seat(),'木椅 '+str(j+1),fixtures,x+.97*math.sin(a),y+.97*math.cos(a),BASE+.046,-a)
for j,(x,y) in enumerate([(-2.45,-30.1),(-2.45,-31.1)]):
    finish(furniture.seat(),'活动区旁座椅 '+str(j+1),local,x,y,z,math.pi/2)

# Shallow segmented rubber ramps bridge the pavement between the raised kerbs.
for j,(x,y,theta) in enumerate([(-24.8,-24.8,-math.pi/4),(-2.4,-8.19,math.pi/2),(14.90,16.06,-.76),(1.1,8.64,math.pi/2)]):
    u,v=math.cos(theta),math.sin(theta)
    if not road(x,y):continue
    limits=[]
    for s in (-1,1):
        d=0.
        while d<7.9 and road(x+s*d*u,y+s*d*v):d+=.035
        limits.append(d-.15)
    width=sum(limits)
    if not 2.8<width<8.1:continue
    b=Batch();steps=round(width/.39)
    for k in range(steps):
        a=-limits[0]+k*width/steps+.006;c=a+width/steps-.014
        section=[(-.17,.007),(-.145,.035),(-.066,.061),(.066,.061),(.145,.035),(.17,.007)]
        material='褪色警示黄' if k%2 else '橡胶'
        for (yy,zz),(vv,hh) in zip(section,section[1:]):
            b.face([(a,yy,zz),(c,yy,zz),(c,vv,hh),(a,vv,hh)],material)
        for edge in (a,c):b.face([(edge,yy,zz) for yy,zz in section],material)
    finish(b,'黑黄减速带 '+str(j+1),boundary,x,y,0,theta)
# A pair of shoulder wheels and a single stretching rail sit on the compacted-earth apron.
# The ragged footprint follows the outside of the grass pocket between the court and the road.
b=Batch();cx,cy=-5.35,-19.68
angles=[v*math.tau/42 for v in range(42)]
def edge(a):
    return 1+.043*math.sin(5*a+.4)+.037*math.cos(8*a+.1)
for j,a in enumerate(angles):
    c=angles[(j+1)%len(angles)]
    outer=lambda v:(cx+3.43*math.cos(v)*edge(v),cy+2.55*math.sin(v)*edge(v),.009)
    b.face([(cx,cy,.012),outer(a),outer(c)],'夯土 · 休息角')
finish(b,'林下健身 · 压实土地面',local)
b=Batch();furniture.post(b,0,0,1.48,.066)
for sy in (-1,1):
    yy=.34*sy;zz=1.28
    b.tube([(0,0,zz),(0,yy,zz)],.039,'健身器械 · 靛蓝')
    pts=[(.32*math.cos(j*math.tau/36),yy+sy*.08*math.sin(j*math.tau/36),zz+.32*math.sin(j*math.tau/36)) for j in range(37)]
    b.tube(pts,.023,'健身器械 · 旧黄',8)
    for j in range(4):
        b.tube([(0,yy,zz),pts[j*9]],.014,'健身器械 · 靛蓝',8)
finish(b,'双向肩部活动轮',local,-3.92,-19.2,BASE+.012)
b=Batch()
for x in (-.78,.78):furniture.post(b,x,0,1.23)
b.tube([(-.78,0,1.23),(.78,0,1.23)],.032,'健身器械 · 旧黄')
finish(b,'林下伸展杠',local,-7.17,-19.5,BASE+.012,math.pi/2)
# Slender utility poles are set inside the back boundary. Three individual conductors sag between fittings.
def utility_run(points,name):
    b=Batch()
    for i,(x,y) in enumerate(points):
        if i<len(points)-1:dx,dy=points[i+1][0]-x,points[i+1][1]-y
        else:dx,dy=x-points[i-1][0],y-points[i-1][1]
        l=math.hypot(dx,dy);nx,ny=-dy/l,dx/l
        b.tube([(x,y,.04),(x,y,.48),(x,y,6.66)], [.149,.138,.092],'路缘深',12)
        b.beam((x-nx*.72,y-ny*.72,6.43),(x+nx*.72,y+ny*.72,6.43),.073,.086,'氧化钢板')
        for off in (-.61,0,.61):
            X,Y=x+nx*off,y+ny*off
            b.tube([(X,Y,6.44),(X,Y,6.72)],.033,'铸铁',8)
            for z1 in (6.50,6.58,6.66):
                b.tube([(X,Y,z1),(X,Y,z1+.032)], [.084,.05],'绝缘瓷',10)
        if i in (1,3):
            b.box((x+.12,y,4.8),(.26,.28,.41),'旧漆钢构')
        if i==0:continue
        px,py=points[i-1]
        for off in (-.61,0,.61):
            pts=[]
            for j in range(21):
                f=j/20
                pts.append((px*(1-f)+x*f+nx*off,py*(1-f)+y*f+ny*off,6.71-(.43+.10*abs(off))*4*f*(1-f)))
            b.tube(pts,.016,'架空线',6)
    finish(b,name,boundary)
utility_run([(43.13,-41.4),(43.13,-22.6),(43.13,-6.9),(43.13,9.95),(43.13,24.0)],'院后水泥电杆、横担与三线')
utility_run([(-43.13,-12.0),(-43.13,1.25),(-43.13,12.05)],'左侧院角架空线')

# Enrich the planting only on turf, testing every tuft against the original grass mesh.
def in_rect(x,y,rect,margin=0):
    a,b,c,d=rect
    return a-margin<x<b+margin and c-margin<y<d+margin

reserved=[paved,garden_bounds,(16.62,22.05,-5.52,-.18),(-40.60,-38.3,10.22,12.5)]
def turf(x,y):return grass(x,y) and ((x+5.35)/3.43)**2+((y+19.68)/2.55)**2>1.03 and not any(in_rect(x,y,r,.12) for r in reserved)

tree_src=[o for o in existing.objects if o.name.startswith('阔叶乔木')]
trees=[tuple(o.location.xy) for o in existing.objects if o.name.startswith(('庭院乔木','阔叶乔木'))]
for idx,(x,y,size) in enumerate([
    (-39.55,41.2,1.52),(-38.4,35.7,1.30),(-31.25,37.8,1.31),(-20.22,42.0,1.16),(-32.6,41.40,1.09),(-11.7,42.36,1.38),(-1.0,40.92,1.02),(19.3,40.14,1.25),
    (42.17,40.3,1.08),(39.99,43.17,1.0),(41.88,34.29,.99),(39.2,17.2,1.08),(40.4,3.6,1.20),(40.50,-41.80,1.18),
    (23.8,-16.72,1.22),(4.7,-17.33,1.36),(-.7,-18.6,.83),(-14.5,-27.8,.93),
    (-22.98,13.1,.9),(-14.4,28.2,1.08),(-9.3,38.5,1.13),(-38.9,2.45,1.17),
    (-42.1,-7.2,.99),(-41.8,24.8,1.12),(-35.7,32.98,1.0),(28.6,18.8,1.12),
    (9.6,18.1,.87),(24.1,-6.1,.98),(-11.8,-41.3,.89),(-36.9,6.4,.93),
]):
    if not turf(x,y) or min(math.dist((x,y),p) for p in trees)<2.5:continue
    proto=tree_src[idx%len(tree_src)]
    ob=instance(proto,'补植庭院乔木 '+str(idx+1),planting,x,y,BASE,rng.random()*6.28,(size*1.12,size,size*1.10))
    ob.parent=bpy.data.objects['场地 · 独立地块']
    trees.append((x,y))

def tuft(batch,x,y,z,color,r):
    phi=rng.random()*math.tau
    for i in range(6):
        a=phi+i*2.4;u,v=math.cos(a),math.sin(a)
        h=r*rng.uniform(.6,1.3);w=rng.uniform(.012,.023);d=h*rng.uniform(.40,.91)
        base=(x+rng.uniform(-.019,.019),y+rng.uniform(-.019,.019),z)
        batch.face([(base[0]-v*w,base[1]+u*w,z),(base[0]+v*w,base[1]-u*w,z),(x+u*d*.42+v*w*.58,y+v*d*.42-u*w*.58,z+h*.64),(x+u*d,y+v*d,z+h)],color)

def flowers(batch,x,y,z,m,r):
    for i in range(4):
        a=rng.random()*math.tau
        xx=x+math.cos(a)*rng.uniform(.02,.12);yy=y+math.sin(a)*rng.uniform(.02,.12)
        h=r*rng.uniform(.75,1.35)
        batch.face([(x-.004,y,z),(x+.004,y+.004,z),(xx+.003,yy,z+h),(xx-.003,yy,z+h)],'杂草绿')
        rad=rng.uniform(.015,.032)
        for j in range(5):
            a=j*math.tau/5;cs,sn=math.cos(a),math.sin(a)
            batch.face([(xx,yy,z+h),(xx+cs*rad*.70-sn*rad*.4,yy+sn*rad*.70+cs*rad*.4,z+h+.004),(xx+cs*rad,yy+sn*rad,z+h+.012),(xx+cs*rad*.70+sn*rad*.4,yy+sn*rad*.70-cs*rad*.4,z+h+.004)],m)

for gx in range(-44,44,11):
    for gy in range(-44,44,11):
        b=Batch()
        for _ in range(180):
            x=gx+rng.uniform(0,11);y=gy+rng.uniform(0,11)
            if not turf(x,y):continue
            m=rng.choice(['杂草绿','杂草绿','深苔','枯草尖','叶背灰绿'])
            flower=rng.random()<.19
            for k in range(rng.randint(3,11)):
                xx=x+rng.gauss(0,.28);yy=y+rng.gauss(0,.28)
                if not turf(xx,yy):continue
                r=rng.uniform(.08,.20)
                tuft(b,xx,yy,0,m,r)
                if flower and k%2==0:flowers(b,xx,yy,0,rng.choice(['白花','白花','黄花']),r)
        if b.f:finish(b,'院内草花 '+str(gx)+' '+str(gy),planting)

# Climbing leaves in individual drooping sprays on the garden partition.
ivy=Batch()
for side in (-1,1):
    for j in range(68):
        y=-43.75+rng.uniform(0,10.86);length=rng.uniform(.22,1.20)
        for k in range(round(length*12)):
            yy=y+.046*math.sin(k*.63+j);z1=1.64-k*.077
            for v in (-1,1):
                rad=rng.uniform(.044,.096);y1=yy+v*rad*.64;x=-13.36+side*(.13+.028*rng.random())
                ivy.face([(x,yy,z1),(x+side*.016,y1+rad*.5,z1+.025),(x+side*.032,y1+rad*.78,z1-rad*.50),(x+side*.038,y1,z1-rad*1.08),(x,y1-rad*.64,z1-rad*.28)],rng.choice(['老菜叶','深苔','杂草绿']))
finish(ivy,'菜园墙头 · 垂挂爬藤',planting)

# Pots and parked cycles at entrances are kept to the side of the stoops.
bikes=[o for o in scene.objects if o.name.startswith(('自行车 ','电动车 '))]
for j,(x,y,a) in enumerate([(4.0,-32.68,.12),(5.55,-32.55,-.20),(14.15,-32.52,.21),(18.2,-32.52,.18),(28.3,-32.55,-.32),
                              (12.88,25.98,-.12),(13.95,25.95,.12),(-27.99,24.62,.38),(25.35,9.6,1.4)]):
    ob=instance(bikes[j%len(bikes)],'楼边停放两轮车 '+str(j+1),fixtures,x,y,.14,a)
    ob.parent=bpy.data.objects['场地 · 独立地块']
for ob in list(existing.objects):
    if ob.name.startswith(('常绿灌木','花池细枝')) and -33.6<ob.location.y<-31.7 and any(abs(ob.location.x-u)<1.35 for u in (4.0,5.55,14.15,18.2,28.3)):
        bpy.data.objects.remove(ob,do_unlink=True)
b=Batch()
for j,(x,y) in enumerate([(5.4,-32.38),(6.16,-32.38),(12.86,-32.37),(13.45,-32.4),(21.42,-32.38),(27.17,-32.41),(28.87,-32.33),
                          (11.32,25.9),(4.45,25.9),(-25.47,24.77),(-20.86,24.80),(25.13,7.55)]):
    r=rng.uniform(.16,.24)
    b.tube([(x,y,.01),(x,y,.25),(x,y,.275)],[r*.74,r,r*1.08],'巷口砖红',14)
    b.tube([(x,y,.28),(x,y,.282)],r*.92,'菜畦土',14)
    leaves(b,x,y,.28,r,0)
    for k in range(4):
        flowers(b,x+rng.uniform(-.09,.09),y+rng.uniform(-.09,.09),.28,rng.choice(['白花','黄花','布 · 灰粉']),.33)
finish(b,'单元入口陶盆与花叶',fixtures,z=.14)

def camera(name,eye,target,scale):
    data=bpy.data.cameras.new(name);ob=bpy.data.objects.new(name,data);studio.objects.link(ob)
    ob.location=eye;ob.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
    data.type='ORTHO';data.ortho_scale=scale;data.clip_end=420
    return ob

hero=camera('参考图二 · 入口鸟瞰',(-103,-103,89.0),(0,0,3.68),134.8)
reverse=camera('参考图三 · 长楼侧鸟瞰',(103,-103,92),(0,0,3.9),136.5)
top=camera('参考图一 · 总平面',(-25.7,0,155),(0,0,1.58),168.5)
sun=next(o for o in studio.objects if o.type=='LIGHT' and o.data.type=='SUN')
sun.rotation_euler=Vector((-.54,.66,-1.18)).to_track_quat('-Z','Y').to_euler()
sun.data.energy=3.4;sun.data.angle=math.radians(3.4);sun.data.color=(1,.87,.71)
bg=scene.world.node_tree.nodes.get('Background');bg.inputs[1].default_value=.34
scene.camera=hero
scene.render.resolution_x=2720;scene.render.resolution_y=1530;scene.render.resolution_percentage=100
scene.cycles.samples=58;scene.cycles.use_denoising=True;scene.cycles.transparent_max_bounces=6
scene.render.filepath='//../images/'+STEM+'_入口鸟瞰.png'
scene['建模依据']='三张效果图。平面定位按原场地 88.8 m 标定，遮挡处和未标尺寸按邻近构件估算。'
for ar in bpy.context.screen.areas:
    if ar.type=='VIEW_3D':
        sp=ar.spaces.active;sp.region_3d.view_perspective='CAMERA';sp.region_3d.view_camera_zoom=1
        sp.region_3d.view_rotation=hero.rotation_euler.to_quaternion()
        sp.overlay.show_overlays=False;sp.clip_end=420
bpy.context.preferences.filepaths.save_version=0
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'model'/(STEM+'.blend')),compress=True)
print('Saved editable courtyard',len(scene.objects),flush=True)
