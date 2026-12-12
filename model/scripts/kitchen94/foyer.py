# Apply to the packed release. The prior .blend and .glb are preserved.
import bpy as B, os,sys, math, random, time
from math import *
from mathutils import Vector as V, Euler
from pathlib import Path
base=Path(__file__).resolve().parent
os.chdir(base)
out=base.parents[1]/'厨房火灾'
pic=base.parents[2]/'images'/'厨房火灾'/'终版验收'/'门廊精修'
pic.mkdir(parents=True,exist_ok=True)
fn='南巷厨房_1994_门廊精修'
D=B.data;S=B.context.scene;S.frame_set(1)
random.seed(260)
r=random.uniform
tau=2*pi; Q=pi/2; O=(0,0,0)
mats={a.name:a for a in D.materials}; scale={'红木':(1.35,.88),'墙灰':(3.95,2.7),'锌':(.36,.36),'锈咬钢':(.264,.41),'钢':(.53,.53)}; crop={}
def reuse(file,x,y):
    t=(base/file).read_text('utf-8-sig');exec(t[t.index(x):t.index(y,t.index(x))],globals())
reuse('build.py','def rgb(', "mat('墙灰'")
reuse('build.py','def layer(', "layer('01 ·")
reuse('ware.py','def clear_parts(', "clear_parts(*pick(right")
reuse('ware.py','def surface(', "surface('积油")
reuse('view.py','def aim(', "layer('10 ·")
root=D.objects['南巷 1994 | Kitchen'];back=D.objects['窗墙'];front=D.objects['入口']
for wall in [back,front]:
    old=[a for a in wall.children if (a.name.startswith(('木门 ·','门框','压花玻璃','分隔条','挂衣','窗档','过道气窗')) or a.name=='杆.007' or (a.name.startswith(('窗框','窗楣')) and (wall==front or a.location.x<-.49)))]
    clear_parts(*old)
layer('01c · 木门与五金 | Joinery')
for j in range(7):
    m=surface('漆旧'+str(j),'foyer'+str(j),rough=.52,normal=.65)
    m.diffuse_color=(.56,.46,.31,1)
mat('乌木扣','302621',.315,.26)
mat('铰链油','40362c',.47,.59)
mat('铜旧','73533c',.364,.69,'rust.jpg',(.134,.093),'rust')
mat('积泥','66523f',.77)
mat('镶灰','ac9873',.68)
mat('磕碰','896044',.63)
m=surface('海棠压花玻璃','rolled',normal=.58)
p=m.node_tree.nodes.get('Principled BSDF')
for k,v in [('Transmission Weight',.62),('IOR',1.493),('Coat Weight',.09),('Coat Roughness',.27),('Specular IOR Level',.46)]:p.inputs[k].default_value=v
m.diffuse_color=(.237,.259,.222,1)
def screw(parent,loc,ang=0,rad=.0033,m='铰链油',s=-1):
    x,y,z=loc
    cy(parent,'一字螺钉',loc,rad,.0014,m,18,(Q,0,0),.00032)
    box(parent,'螺槽',(x,y+.00072*s,z),(rad*1.59,.00022,.00073),'阴影',.00006,(0,ang,0))
def paneltrim(g,lo,hi,b,t,w,inside,s,material,depth=.011,name='斜拼压线'):
    # Mitered rails with a stepped ogee, no overlapping corners
    def corners(i):return ((lo+i,b+i),(hi-i,b+i),(hi-i,t-i),(lo+i,t-i))
    prof=[(0,0),(0,.68),(.14,.91),(.30,1),(.48,.93),(.57,.67),(.78,.47),(.91,.44),(1,.33),(1,0)]
    for k in range(4):
        vs=[]
        for i,o in prof:
            pts=corners(w*i)
            for a in (k,(k+1)%4):
                x,z=pts[a];vs.append((x,s*(inside+o*depth),z))
        fs=[(i*2,i*2+1,((i+1)%len(prof))*2+1,((i+1)%len(prof))*2) for i in range(len(prof))]
        fs+=[tuple(range(0,len(vs),2))[::-1],tuple(range(1,len(vs),2))]
        ob=mesh(name,g,vs,fs,material)
        import bmesh
        bm=bmesh.new();bm.from_mesh(ob.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:]);bm.to_mesh(ob.data);bm.free()
        un=ob.data.uv_layers.active
        if un:
            for l in ob.data.loops:
                i=l.vertex_index;un.data[l.index].uv=(.036+.933*(i%2),.05+.89*prof[i//2][0])
def glass(g,c,w,h):
    x,y,z=c
    gl=box(g,'压花玻璃',c,(w,.004,h),'海棠压花玻璃',.00068)
    uv=gl.data.uv_layers.new(name='UVMap')
    for l in gl.data.loops:
        co=gl.data.vertices[l.vertex_index].co
        uv.data[l.index].uv=(.5+co.x/w,.5+co.z/h)
    gl.visible_shadow=False
def swing(wall,c,W,H,top,opened):
    # frame plane is at y=0. Leaf rotates around the actual hinge pin.
    x0=c-W/2; x1=c+W/2
    jamb=group('门套 · 过道' if opened else '门套 · 入口',wall)
    for side,x in [(-1,x0),(1,x1)]:
        box(jamb,'厚樘子板',(x+side*.014,.065,(H+.003)/2),(.028,.134,H+.003),'漆旧5',.0018)
        box(jamb,'止口',(x-side*.0068,.061,(H+.003)/2),(.0136,.035,H+.003),'漆旧0',.001)
        for sg in [-1,1]:
            yy=-.008 if sg<0 else .138
            bw=.047 if not opened else .037
            box(jamb,'包口压边',(x+side*(bw*.5+.004),yy,(top-.005)/2),(bw,.012,top-.005),'漆旧5',.0025)
            box(jamb,'门套线脚',(x+side*(bw-.002),yy+sg*.008,(top-.005)/2),(.009,.005,top-.005),'漆旧0',.0015)
    for z,t in [(H+.023,.04),(top-.019,.038)]:
        box(jamb,'过梁',(c,.064,z),(W+.056,.134,t),'漆旧2',.002)
    box(jamb,'上沿帽头',(c,-.008,top+.008),(W+.087,.019,.034),'漆旧6',.002)
    box(jamb,'门槛',(c,.061,.003),(W,.133,.006),'锈咬钢',.001)
    if opened:
        z0=H+.043;z1=top-.038
        for i,x in enumerate((x0+.014,c,x1-.014)):
            box(jamb,'气窗榫',(x,.045,(z0+z1)/2),(.028,.046,z1-z0),'漆旧5',.0018)
        for a,b in [(x0+.028,c-.014),(c+.014,x1-.028)]:
            glass(jamb,((a+b)/2,.047,(z0+z1)/2),b-a,z1-z0)
            paneltrim(jamb,a,b,z0,z1,.013,.018,-1,'漆旧6',.009)
            for k in [1,2]:
                rod(jamb,(a+k*(b-a)/3,.012,z0),(a+k*(b-a)/3,.012,z1),.0058,'锈咬钢','穿棂')
    else:
        box(jamb,'门顶封板',(c,.038,(top+H+.005)/2),(W+.056,.07,top-H-.081),'漆旧6',.0017)
    # Pivot sits at the outside edge of the hinge knuckle
    g=group('通廊门扇' if opened else '入户门扇',jamb,(x0+.001,-.023,0),radians(-86.5) if opened else 0)
    leaf=group('框扇 · 老松木',g,(.003,.025,0))
    W-=.0095
    mid=W/2;st=.081;lo=st;hi=W-st;bottom=.012
    for x,j in [(st/2,0),(W-st/2,1)]:
        box(leaf,'锁边梃' if j else '铰链梃',(x,0,(H+bottom)/2),(st,.043,H-bottom),'漆旧'+str(j),.0024)
    for a,b in [(bottom,.138),(.866,1.01),(1.447,1.489),(H-.093,H)]:
        box(leaf,'横枋',(mid,0,(a+b)/2),(hi-lo,.042,b-a),'漆旧6' if b-a<.06 else '漆旧2',.002)
    for a,b in [(1.01,1.447),(1.489,H-.093)]:
        glass(leaf,(mid,0,(a+b)/2),hi-lo,b-a)
        for s in [-1,1]:
            paneltrim(leaf,lo,hi,a,b,.0145,.002,s,'漆旧6',.0146)
            for x in [lo+.005,hi-.005]:
                for zz in [a+.081,b-.069]:cy(leaf,'细钉',(x,s*.0168,zz),.00142,.0009,'铰链油',12,(Q,0,0))
    a=.138;b=.866
    box(leaf,'浮心板',(mid,0,(a+b)/2),(hi-lo,.017,b-a),'漆旧3' if opened else '漆旧4',.0018)
    for s in [-1,1]:
        paneltrim(leaf,lo,hi,a,b,.022,.0085,s,'漆旧6',.0118)
        paneltrim(leaf,lo+.037,hi-.037,a+.039,b-.039,.006,.0085,s,'漆旧2',.0031)
    # Lacquer/bakelite spindle, worn round escutcheons, latch and mortise
    x=W-.052;z=.946
    for s in [-1,1]:
        box(leaf,'锁盒面板',(x,s*.023,.92),(.054,.003,.142),'铜旧',.0009)
        for zz in [.859,.981]:
            for xx in [x-.018,x+.018]:screw(leaf,(xx,s*.0252,zz),r(-1.2,1.2),.0029,'黄铜',s)
        for rr,t,y,m in [(.027,.003,.026,'铰链油'),(.023,.003,.029,'黄铜'),(.014,.02,.04,'铜旧')]:
            cy(leaf,'转轴圈',(x,s*y,z),rr,t,m,40,(Q,0,0),.0008)
        lat(leaf,'黑胶圆执手',(x,0,z),[(.013,.049),(.024,.052),(.029,.057),(.030,.063),(.029,.069),(.026,.074),(.019,.078),(.009,.079)],'乌木扣',48,(-s*Q,0,0))
        ring(leaf,(x,s*.062,z),.03,.0008,'古铜',(Q,0,0))
        cy(leaf,'钥匙孔座',(x,s*.026,.887),.013,.004,'古铜',26,(Q,0,0))
        cy(leaf,'钥匙眼',(x,s*.0282,.889),.004,.001,'阴影',16,(Q,0,0))
        box(leaf,'钥匙槽',(x,s*.0282,.883),(.004,.001,.008),'阴影',.0003)
    box(leaf,'锁舌衬板',(W+.0007,0,.921),(.0014,.031,.129),'铜旧',.00038)
    box(leaf,'斜舌',(W+(.0045 if opened else .00235),0,.946),(.006 if opened else .00182,.012,.023),'锌',.0016)
    for zz in [.872,.971]:
        cy(leaf,'锁舌面板螺钉',(W+.0019,0,zz),.003,.0013,'黄铜',18,(0,Q,0))
    box(jamb,'锁扣片',(x1-.0009,.0001,.929),(.0018,.042,.104),'铜旧',.00055)
    box(jamb,'锁孔',(x1-.002,0,.946),(.0006,.017,.026),'阴影',.0001)
    for z in [.216,1.091,H-.217]:
        for k in range(5):
            cy(g if k%2 else jamb,'合页套筒',((0,0,z+(k-2)*.019) if k%2 else (x0+.001,-.023,z+(k-2)*.019)),.006,.0187,'铜旧',20,b=.00042)
        cy(g,'销轴',(0,0,z),.003,.103,'铰链油',16)
        box(g,'合页翼片',(.019,.002,z),(.028,.002,.092),'铜旧',.0004)
        for off in [-.033,0,.033]:screw(g,(.022,.0005,z+off),r(-1,1))
    return g
aDoor=swing(back,-1.0375,.659,2.075,2.63,True)
bDoor=swing(front,-.05,.804,2.035,2.14,False)


# Furnished passage. Daylight only through the distant sash.
layer('01d · 过道 | Passage')
hall=group('小过道',back)
D.objects['过道反光'].data.energy=6.8
D.objects['过道反光'].location=(-.81,.185,2.314)
lamp('小窗漫射',(-.894,1.555,1.48),16,(.74,.826,1),.79,(-1.25,.16,1.39))
lamp('门外走道透光',(-.35,-5.6,1.94),19,(.78,.84,.94),.88,(.084,-4.83,1.57))
mat('雾白','e1edeb',.56,emit=1.4)
for i in range(2):
    xx=-1.481 if i==0 else -.539
    box(hall,'廊踢脚',(xx,.949,.052),(.015,1.616,.107),'锈咬钢',.0016)
box(hall,'木窗台',(-.956,1.639,.848),(.847,.219,.035),'漆旧2',.003)
box(hall,'天井光',(-.956,1.749,1.45),(.764,.009,1.172),'雾白',0)
for x in [-1.347,-1.125,-.843,-.565]:
    box(hall,'廊窗竖棂',(x,1.7,1.45),(.032,.06,1.17),'漆旧5',.0015)
for z in [.884,1.575,2.042]:
    box(hall,'廊窗横棂',(-.956,1.684,z),(.816,.037,.033),'漆旧6')
pot=group('窗边小陶盆',hall,(-.921,1.634,.866))
mat('素陶','8c4a30',.78)
lat(pot,'花盆',O,[(.044,0),(.045,.006),(.063,.084),(.068,.085),(.068,.098),(.062,.102),(.057,.099),(.057,.09),(.042,.017)],'素陶',38)
cy(pot,'花泥',(0,0,.087),.057,.014,'土陶')
for i in range(17):
    a=i*2.398;h=r(.135,.307);rr=r(.044,.121)
    def spr(t):return (cos(a)*rr*t**1.5,sin(a)*rr*t**1.5,.094+t*h)
    line(pot,'分枝',[spr(j/8) for j in range(9)],[.00184-j*.00014 for j in range(9)],'梗',7)
    for f in [.74,1]:
        pts=[];uv=[]
        for j in range(16):
            t=j/15;w=.022*sin(pi*t)**.7+.0001
            for k in [-1,0,1]:
                aa=a+(.97 if f==1 else -1.41)
                pts.append(V(spr(f))+V((.078*t*cos(aa)-w*k*sin(aa),.069*t*sin(aa)+w*k*cos(aa),.038*sin(3*t)-.009*t-.006*abs(k)*sin(pi*t))))
                uv.append(((k+1)/2,t))
        mesh('幼叶',pot,pts,grid(3,16),'绿萝叶'+str(i%5),sm=True,uv=uv,thin=True)
# Wall-mounted rail, with turned ends and diagonal gussets
ward=group('晾衣架 · 三件',hall,(-1.207,0,1.924))
rod(ward,(0,.171,0),(0,1.267,0),.013,'锌','旧晾衣管',26)
for yp in [.175,1.263]:
    cy(ward,'塞头',(0,yp,0),.015,.012,'铜旧',22,(Q,0,0),.001)
for yp in [.21,1.207]:
    box(ward,'托架座',(-.277,yp,-.067),(.012,.047,.169),'铜旧')
    for z in [-.132,.001]:cy(ward,'膨胀钉',(-.27,yp,z),.005,.007,'锌',18,(0,Q,0))
    box(ward,'横托',(-.129,yp,-.025),(.283,.021,.014),'锈咬钢')
    rod(ward,(-.271,yp,-.128),(-.055,yp,-.032),.007,'锌','斜撑')
    ring(ward,(0,yp,0),.016,.0026,'铜旧',(Q,0,0))
def include(n):
    pth=base/(n+'.py');exec(compile(pth.read_text('utf-8-sig'),str(pth),'exec'),globals())
include('garments')
include('vase4')
include('delivery4')
