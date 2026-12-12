import bpy as B, os,sys, math, random, time
from math import *
from mathutils import Vector as V, Euler
from pathlib import Path
base=Path(__file__).resolve().parent
os.chdir(base)
out=base.parents[1]/'厨房火灾'
pic=base.parents[2]/'images'/'厨房火灾'
B.ops.wm.read_factory_settings(use_empty=True)
S=B.context.scene
S.unit_settings.system='METRIC'
D=B.data
random.seed(1994)
r=random.uniform
tau=2*pi; Q=pi/2; O=(0,0,0)
mats={}; scale={}; crop={}
def rgb(c):
    if type(c)==str:return tuple((int(c[i:i+2],16)/255)**2.2 for i in [0,2,4])
    return c
def mat(n,c='ffffff',rough=.54,metal=0,tex='',dim=None,nrm='',emit=0,alpha=1,cut=False,rect=None):
    m=D.materials.new(n); mats[n]=m; m.use_nodes=True
    nodes=m.node_tree.nodes; link=m.node_tree.links.new; p=nodes.get('Principled BSDF')
    m.diffuse_color=(*rgb(c),alpha);m.roughness=rough;m.metallic=metal
    def image(t,y):
        a=nodes.new('ShaderNodeTexImage');a.image=D.images.load(str(base/'tex'/t),check_existing=True);a.location=(-620,y)
        return a
    def val(k,v):p.inputs[k].default_value=v
    val('Base Color',(*rgb(c),1));val('Roughness',rough);val('Metallic',metal);val('Alpha',alpha)
    if tex:
        t=image(tex,440);link(t.outputs[0],p.inputs[0])
        if cut:link(t.outputs[1],p.inputs['Alpha'])
    if dim:scale[n]=dim
    if rect:crop[n]=rect
    if nrm:
        a=image(nrm+'n.jpg',80);a.image.colorspace_settings.name='Non-Color'
        h=nodes.new('ShaderNodeNormalMap');h.location=(-290,0);h.inputs[0].default_value=.57
        link(a.outputs[0],h.inputs[1]);link(h.outputs[0],p.inputs['Normal'])
    if emit:
        val('Emission Color',(*rgb(c),1));val('Emission Strength',emit)
    return m
mat('墙灰','d4c9b9',.87,0,'9507f.png',(3.95,2.7),'lime')
mat('红木','6c3721',.393,0,'0b930.png',(1.35,.88),'timber')
mat('地砖','b49a81',.228,0,'c88d9.png',(2.10,1.2),'terracotta')
mat('墙砖','eee1c6',.29,0,'7d7e0.png',(1.5,.9),'porcelain')
for i in range(5):mat('漆'+str(i),'dcc79d',.48,0,'cream%d.jpg'%i,None,'cream')
def paint():return '漆'+str(random.randrange(5))
for n,c,t,s,rough,me in [('钢','aa9e91','steel',.53,.29,.89),('生铁','262322','iron',.23,.48,.72),('锌','918476','zinc',.36,.44,.76),('织物','dcc8ac','cotton',.6,.87,0),('藤','af724a','reed',.28,.59,0),('毛巾','e8bec0','towel',None,.87,0)]:
    mat(n,c,rough,me,t+'.jpg',(s,s) if s else None,t if t in ('steel','iron','zinc','cotton') else '')
for a in [('黄铜','957042',.36,.75),('古铜','513c2a',.38,.72),('铁锈','70391e',.67,.46),('镀铬','cec7b9',.21,.96),('铁锅','252321',.34,.66),('黑胶','161313',.4),('褐','34221a'),('阴影','1c110e'),('瓷','ece5d4',.21),('奶白','eadbc3',.35),('蓝边','24427c',.19),('红','ab2113',.34),('粉','dc7889'),('暗粉','a33345'),('黄','eea238'),('金','dda547',.32,.38),('墨绿','283412'),('葱绿','647425'),('叶','41581e'),('梗','475423'),('糖','c59049'),('酱','331409',.18),('油','c37c0c',.18),('茶绿','46411d',.19),('酒','48201b',.19),('缝','87796a'),('烟炱','281913'),('电线','a4947f'),('竹','ac7249'),('橘','d9691b'),('桔','e77c1d'),('袋','c5bb92',.42),('压花','786c5e',.55)]:mat(*a)
mat('窗外','fffefa',.7,0,emit=3.0)
mat('钨丝','ffce85',emit=15)
mat('玻璃','b6c4bf',.12,.18,alpha=.089)
mat('杯','adc2c3',.2,.27,alpha=.38)
mat('塑料','ece8cc',.253,.12,alpha=.23)
for a in ['福','酱油','陈醋','老酒','花生油','茶','味精','春','上海','开  关','熊猫牌']:mat(a,tex=a+'.png')
for n,src,rect in [('山水挂历','ca8fd.jpg',(1591,438,1846,777)),('牡丹','368f7.png',(121,292,226,380)),('花纹','b8763.png',(353,272,820,344)),('花边','b8763.png',(339,343,822,362)),('暖壶','ca8fd.jpg',(1104,813,1156,961)),('花纸','d53b1.jpg',(1261,774,1289,828)),('时钟','297a7.png',(1485,627,1566,686)),('罩漆','b20e2.png',(228,193,1126,465)),('罩侧','b20e2.png',(1758,195,2299,578)),('按键饰面','b20e2.png',(270,478,1082,534)),('漆板','297a7.png',(1397,805,1591,1046)),('花瓶','297a7.png',(1395,639,1448,687)),('米罐','ca8fd.jpg',(1210,863,1284,944)),('搪瓷','d53b1.jpg',(362,1332,445,1460)),('菜板','368f7.png',(2448,219,2549,305))]:
    mat(n,'ac8055',.39,0,src,None,'',rect=rect)
for n in ['film','singe','cloud','stain']:mat(n,tex=n+'.png',cut=True)
C=S.collection
def layer(n):
    global C
    C=D.collections.new(n); S.collection.children.link(C)
def obj(n,d,p=None,loc=O,rot=O):
    a=D.objects.new(n,d);C.objects.link(a);a.parent=p;a.location=loc;a.rotation_euler=rot;return a
def group(n,p=None,loc=O,angle=0):
    a=obj(n,None,p,loc,(0,0,angle));a.empty_display_size=.045;return a
def mesh(n,p,vs,fs,m,loc=O,rot=O,be=0,sm=False,uv=None,thin=False):
    d=D.meshes.new(n);d.from_pydata(vs,[],fs);d.update()
    a=obj(n,d,p,loc,rot);d.materials.append(mats[m]);
    if thin:a['sheet']=True
    if sm:
        for f in d.polygons:f.use_smooth=True
    if uv is not None or m in crop or m in scale or m.startswith('漆'):
        u=d.uv_layers.new(name='UVMap');rect=crop.get(m)
        if uv is None:
            lo=[min(v) for v in zip(*vs)];hi=[max(v) for v in zip(*vs)]
            phase=(r(0,1),r(0,1)) if m in ('红木','钢','锌','生铁','墙灰') else (0,0)
        for f in d.polygons:
            if uv is None:
                z=max(range(3),key=lambda i:abs(f.normal[i]))
                i,j=[(1,2),(0,2),(0,1)][z];w,h=scale.get(m,(hi[i]-lo[i],hi[j]-lo[j]))
                sign=-1 if (z==0 and f.normal.x<0) or (z==1 and f.normal.y>0) else 1
            for k in f.loop_indices:
                idx=d.loops[k].vertex_index
                if uv is not None:x,y=uv[idx]
                else:
                    v=vs[idx];x=(v[i]-lo[i])/max(.00001,w)+phase[0];y=(v[j]-lo[j])/max(.00001,h)+phase[1]
                    if sign<0:x=1-x
                    if m=='红木' and hi[i]-lo[i]>hi[j]-lo[j]:x,y=y,x
                if rect:
                    l,t,rt,b=rect;x=(l+x*(rt-l))/2720;y=1-(b-y*(b-t))/1530
                u.data[k].uv=(x,y)
    if be:
        b=a.modifiers.new('压边','BEVEL');b.width=be;b.segments=3 if be>.003 else 2;b.harden_normals=True
        if be>=.004:b.segments=4
    return a
six=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
def box(p,n,c,dim,m,b=.0015,rot=O):
    x,y,z=[v*.5 for v in dim]
    return mesh(n,p,[(-x,-y,t) if i==0 else (x,-y,t) if i==1 else (x,y,t) if i==2 else (-x,y,t) for t in (-z,z) for i in range(4)],six,m,c,rot,min(b,min(dim)*.29))
def quad(p,n,vs,m):
    return mesh(n,p,vs,[(0,1,2,3)],m,uv=[(0,0),(1,0),(1,1),(0,1)],thin=True)
def card(p,n,c,w,h,m):
    x,y,z=c;return quad(p,n,[(x+i*w*.5,y,z+j*h*.5) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],m)
def grid(nx,ny,wrap=False):
    return [(j*nx+i,j*nx+(i+1)%nx,(j+1)*nx+(i+1)%nx,(j+1)*nx+i) for j in range(ny-1) for i in range(nx if wrap else nx-1)]
def lat(p,n,c,prof,m,N=40,rot=O,sy=1):
    # radial section ordered bottom to top outside, down the inside
    vs=[(a*cos(i*tau/N),a*sin(i*tau/N)*sy,z) for a,z in prof for i in range(N)]
    fs=grid(N,len(prof),True)+[tuple(range(N-1,-1,-1)),tuple(range(len(vs)-N,len(vs)))]
    a=mesh(n,p,vs,fs,m,c,rot,sm=True)
    for f in list(a.data.polygons)[-2:]:f.use_smooth=False
    return a
def cy(p,n,c,R,h,m,N=32,rot=O,b=0):
    pr=[(R,-h/2),(R,h/2)] if not b else [(R-b,-h/2),(R,-h/2+b),(R,h/2-b),(R-b,h/2)]
    return lat(p,n,c,pr,m,N,rot)
def ball(p,n,c,R,m,N=20,rot=O):
    x,y,z=(R,R,R) if type(R) in (int,float) else R
    return lat(p,n,c,[(x*cos(i*pi/N),z*sin(i*pi/N)) for i in range(-N//2+1,N//2)],m,N,rot,y/x)
def line(p,n,pts,rad,m,N=10,closed=False):
    pts=list(map(V,pts));vs=[];k=len(pts)
    for j,v in enumerate(pts):
        t=(pts[(j+1)%k] if j<k-1 or closed else v)-(pts[j-1] if j or closed else v);t.normalize()
        if not j:a=t.orthogonal().normalized()
        else:a=(a-a.dot(t)*t).normalized()
        d=t.cross(a)
        R=rad if type(rad)!=list else rad[j]
        vs.extend([v+R*(cos(i*tau/N)*a+sin(i*tau/N)*d) for i in range(N)])
    fs=grid(N,k,True)
    if closed:fs.extend([((k-1)*N+i,(k-1)*N+(i+1)%N,(i+1)%N,i) for i in range(N)])
    else:fs.extend([tuple(range(N-1,-1,-1)),tuple(range(len(vs)-N,len(vs)))])
    return mesh(n,p,vs,fs,m,sm=True)
def rod(p,c,e,R,m='钢',n='杆',N=12):
    t=V(e)-V(c)
    return cy(p,n,(V(c)+V(e))/2,R,t.length,m,N,t.to_track_quat('Z','Y').to_euler())
def ring(p,c,R,a,m,rot=O,sy=1,N=40):
    def pt(t):return V(c)+Euler(rot).to_matrix()@V((R*cos(t),R*sy*sin(t),0))
    return line(p,'卷边',[pt(i*tau/N) for i in range(N)],a,m,8,True)
def arc(p,c,R,h,m,rad,ang=0):
    x,y,z=c
    return line(p,'提耳',[(x+R*cos(t)*cos(ang),y+R*cos(t)*sin(ang),z+h*sin(t)) for t in [pi*i/24 for i in range(25)]],rad,m,12)
def label(p,c,R,h,m,span=1.5,phi=0):
    vs=[];uv=[]
    for j in range(2):
        for i in range(21):
            a=(i/20-.5)*span+phi;vs.append((sin(a)*R,-cos(a)*R,h*(j-.5)));uv.append((i/20,j))
    return mesh('贴花 '+m,p,vs,grid(21,2),m,c,uv=uv,thin=True)
def pull(p,x,y,z,l=.114,vert=True,m='古铜'):
    pt=lambda a,b:(x+(0 if vert else a),y-b,z+(a if vert else 0))
    line(p,'弯把',[pt(i*l,t) for i,t in [(-.5,0),(-.5,.018),(-.47,.025),(-.4,.029),(.4,.029),(.47,.025),(.5,.018),(.5,0)]],.005,m)
    for s in [-.5,.5]:cy(p,'垫片',pt(s*l,0),.011,.006,m,16,(Q,0,0))
layer('01 · 土建 | Room')
root=group('南巷 1994 | Kitchen')
L=-1.44;R=1.68;H=2.78;Y=-4.83
back=group('窗墙',root);right=group('灶墙',root,(R,0,0),-Q);left=group('餐墙',root,(L,0,0),Q);front=group('入口',root,(0,Y,0),pi)
def wall(p,x1,x2,z1,z2,m='墙灰'):
    box(p,'墙段',((x1+x2)/2,.065,(z1+z2)/2),(x2-x1,.13,z2-z1),m,.001)
wall(back,L,L+.045,0,H);wall(back,L+.045,-.68,2.63,H);wall(back,-.68,-.105,0,H)
wall(back,-.105,1.14,0,1.30);wall(back,-.105,1.14,2.61,H);wall(back,1.14,R,0,H)
wall(left,Y,0,0,H);wall(right,0,-Y,0,H)
wall(front,-R,-.48,0,H);wall(front,.38,-L,0,H);wall(front,-.48,.38,2.14,H)
for p,a,b in [(front,-R,-.48),(front,.38,-L),(left,Y,0),(right,0,-Y),(back,-.68,R)]:
    box(p,'踢脚',((a+b)/2,-.012,.054),(b-a,.024,.108),'褐')
box(root,'磨旧陶砖',( .12,Y/2,-.055),(3.12,-Y,.11),'地砖',0)
box(root,'顶棚',(.12,Y/2,H+.06),(3.12,-Y,.12),'墙灰')
box(back,'窗下瓷砖',(.822,-.012,.675),(1.716,.024,1.26),'墙砖')
box(right,'灶墙瓷砖',(1.695,-.014,.825),(3.39,.028,1.65),'墙砖')
box(back,'过道地坪',(-1, .87,-.053),(1.18,1.74,.1),'地砖')
for x in [-1.54,-.48]:box(back,'过道',(x,1,1.37),(.1,1.84,2.74),'墙灰')
box(back,'廊端',(-1,1.82,1.37),(1.15,.12,2.74),'墙灰')
box(back,'廊顶',(-1,1,2.76),(1.18,1.8,.12),'墙灰')
for p,x0,w,st,top,m in [(back,.5175,1.245,1.3,2.61,'锌'),(back,-1.0375,.715,2.08,2.63,'漆1'),(front,-.05,.86,2.04,2.14,'漆2')]:
    for j in (-1,1):box(p,'窗框',(x0+j*(w/2-.02),.04,(top+st)/2),(.04,.105,top-st),m,.004)
    for z in [st+.021,top-.021]:box(p,'窗楣',(x0,.04,z),(w,.11,.042),m,.003)
    if w>1:
        for _ in range(124):random.random()  # keep seed for subsequent furniture
    else:
        if p==back:
            box(p,'压花玻璃',(x0,.072,2.35),(w,.005,.51),'压花')
            for k in range(-2,3):box(p,'分隔条',(x0+.115*k,.02,2.355),(.016,.04,.49),'锌')
        for j in (-1,1):box(p,'门框',(x0+j*(w/2-.014),.045,st/2),(.028,.13,st),'漆2')
        g=group('木门 · 左铰链',p,(x0-w/2+.03,-.018,0),-1.62 if p==back else 0)
        W=w-.06
        for xx in [.044,W-.044]:box(g,'门梃',(xx,0,st/2),(.088,.045,st-.014),paint(),.004)
        for z,h in [(.072,.12),(.94,.137),(1.46,.052),(st-.05,.098)]:box(g,'横档',(W/2,0,z),(W-.176,.046,h),paint(),.003)
        for a,b,m in [(.132,.872,'漆3'),(1.007,1.434,'压花'),(1.486,st-.099,'压花')]:
            box(g,'门芯',(W/2,0,(a+b)/2),(W-.175,.016,b-a),m)
            for xx in [.091,W-.091]:box(g,'压条',(xx,-.014,(a+b)/2),(.014,.016,b-a),'漆0',.003)
        for s in [-1,1]:
            box(g,'门锁',(W-.045,s*.024,.954),(.049,.01,.146),'黄铜')
            cy(g,'把手根',(W-.045,s*.044,.955),.019,.041,'古铜',24,(Q,0,0))
            ball(g,'球锁',(W-.045,s*.068,.955),.032,'古铜')
        for z in [.25,1.76]:cy(g,'合页',(0,-.021,z),.009,.124,'黄铜')

layer('02 · 灶台与水槽 | Cabinetry')
def cabinet(g,x1,x2,z0,z1,dep,nds,draw=False):
    w=x2-x1;h=z1-z0
    box(g,'背板',((x1+x2)/2,-.045,(z1+z0)/2),(w,.037,h),'漆0')
    for x in [x1+.012,x2-.012]:box(g,'侧板',(x,-dep/2,(z1+z0)/2),(.024,dep-.045,h),paint())
    for z in [z0+.012,z1-.012,(z0+z1)/2]:box(g,'层板',((x1+x2)/2,-dep/2,z),(w-.048,dep-.048,.024),'漆0')
    for k in range(nds):
        a=x1+k*w/nds;b=a+w/nds
        if draw:
            d=group('抽屉',g,((a+b)/2,-dep,z1-.051))
            box(d,'屉面',O,(b-a-.004,.024,.098),paint(),.003)
            pull(d,0,-.012,0,min(.125,(b-a)*.65),False,'锌')
        top=z1-.104 if draw else z1
        sign=1 if k%2==0 else -1
        d=group('柜门 · 合页',g,(a if sign==1 else b,-dep,z0))
        box(d,'门扇',((b-a)*.5*sign,0,(top-z0)/2),(b-a-.004,.022,top-z0-.005),paint(),.003)
        pull(d,(b-a-.036)*sign,-.013,top-z0-.13 if z0<1 else .124)
        for z in [.082,top-z0-.085]:cy(d,'铰筒',(0,-.012,z),.0038,.049,'锌',12)
for g,a,b,n in [(back,-.01,1.121,3),(right,.62,1.104,2),(right,1.89,2.51,2)]:
    cabinet(g,a,b,.091,.795,.569,n,g==right)
    box(g,'地脚',((a+b)/2,-.299,.046),(b-a,.475,.092),'褐')
    if g==right:box(g,'金属包边板',((a+b)/2,-.31,.813),(b-a,.62,.036),'钢',.004)
    box(g,'挡水条',((a+b)/2,-.039,.856),(b-a,.016,.06),'钢')
cabinet(right,.06,1.04,1.628,2.515,.333,3)
cabinet(right,1.962,2.61,1.665,2.64,.335,2)
# single inset sink, stainless draining board
for x1,x2,y1,y2 in [(-.01,1.68,-.164,0),(-.01,1.68,-.62,-.525),(-.01,.362,-.525,-.164),(.758,1.68,-.525,-.164)]:
    box(back,'水槽台面',((x1+x2)/2,(y1+y2)/2,.812),(x2-x1,y2-y1,.038),'钢',.001)
box(back,'盆底',(.56,-.344,.662),(.41,.38,.022),'钢',.006)
for s in [-1,1]:
    box(back,'盆壁',(.56+s*.202,-.344,.741),(.009,.37,.17),'钢')
    box(back,'盆壁',(.56,-.344+s*.184,.741),(.41,.009,.17),'钢')
for x in [.357,.763]:box(back,'压边',(x,-.344,.831),(.016,.38,.006),'镀铬')
for y in [-.16,-.528]:box(back,'压边',(.56,y,.831),(.418,.016,.006),'镀铬')
for i in range(11):box(back,'沥水筋',(.174,-.17-i*.032,.831),(.323,.009,.007),'钢')
cy(back,'排水',(.56,-.34,.675),.045,.005,'生铁')
ring(back,(.56,-.34,.68),.042,.004,'镀铬')
cy(back,'水龙头',(.556,-.121,.88),.019,.098,'镀铬',32,b=.004)
line(back,'弯管',[(.556,-.121,.906),(.556,-.121,.951)]+[(.556,-.191+.07*cos(j*pi/20),.973+.07*sin(j*pi/20)) for j in range(21)]+[(.556,-.261,.953)],.011,'镀铬',16)
rod(back,(.556,-.12,.90),(.623,-.12,.94),.008,'镀铬')
# stove
cabinet(right,1.104,1.89,.092,.723,.57,2)
box(right,'底脚',(1.497,-.306,.046),(.786,.488,.092),'褐')
box(right,'承灶板',(1.497,-.329,.72),(.785,.611,.023),'锌')
box(right,'搁杆',(1.497,-.656,.692),(.753,.037,.029),'生铁',.005)
stove=group('双眼灶',right,(1.497,-.322,.739))
box(stove,'冲压外壳',(0,0,.044),(.773,.575,.088),'钢',.011)
box(stove,'凹板',(0,.005,.088),(.738,.514,.008),'锌',.012)
for i in [-1,1]:
    u=i*.183
    g=group('炉头',stove,(u,0,.091))
    box(g,'托盘',O,(.288,.33,.012),'生铁',.005)
    ring(g,(0,0,.009),.122,.008,'铁锈')
    ring(g,(0,0,.014),.134,.008,'生铁')
    cy(g,'内座',(0,0,.016),.075,.027,'生铁',48)
    cy(g,'铜座',(0,0,.029),.08,.013,'古铜',56)
    ring(g,(0,0,.035),.069,.011,'锌')
    cy(g,'炉心',(0,0,.037),.031,.015,'生铁',40,b=.002)
    for j in range(36):
        t=j*tau/36
        cy(g,'火孔',(.07*cos(t),.07*sin(t),.046),.0028,.00085,'黑胶',8)
    for j in range(6):
        k=group('锅架',g,O,j*pi/3)
        box(k,'撑爪',(.116,0,.036),(.062,.009,.049),'生铁',.002,(0,.19,0))
    k=group('旋钮轴',stove,(u*1.12,-.289,.044))
    for rad,y,d,m in [(.034,0,.007,'黑胶'),(.028,-.012,.021,'锌')]:cy(k,'旋钮',(0,y,0),rad,d,m,32,(Q,0,0),.001)
    box(k,'拨片',(0,-.027,0),(.016,.016,.057),'钢',.003)
    for j in range(9):
        t=j*.48-.62;box(k,'刻度',(.038*cos(t),-.003,.038*sin(t)),(.005,.001,.0015),'生铁',0,(0,-t,0))
wok=group('双耳铁锅',stove,(.183,0,.134))
lat(wok,'熟铁锅身',O,[(.045,0),(.069,.006),(.097,.017),(.127,.034),(.153,.056),(.171,.081),(.185,.113),(.186,.123),(.182,.124),(.178,.111),(.164,.081),(.148,.059),(.123,.038),(.094,.022),(.061,.009),(.043,.005)],'铁锅',88)
ring(wok,(0,0,.122),.184,.0024,'生铁',N=72)
for s in [-1,1]:
    line(wok,'锅耳',[(s*(.167+.054*sin(t)),.042*cos(t),.094+.068*sin(t)) for t in [pi*i/24 for i in range(25)]],.006,'铁锅',14)
    for y in [-.042,.042]:ball(wok,'铆钉',(.166*s,y,.095),.006,'锌',12)
hood=group('油烟机',right,(1.501,0,1.599))
def wedge(g,n,x,w,d0,d1,h,z,m):
    vs=[(i*w/2,-d if j==0 else -.035,z+k*h) for k,d in enumerate([d0,d1]) for i,j in [(-1,0),(1,0),(1,1),(-1,1)]]
    return mesh(n,g,vs,six,m,(x,0,0),be=.002)
wedge(hood,'斜面',0,.909,.537,.303,.326,.121,'罩漆')
for s in [-1,1]:
    wedge(hood,'侧盖',s*.457,.01,.535,.301,.33,.12,'漆1')
    box(hood,'挡边',(s*.452,-.289,.082),(.017,.502,.094),'锌')
    for y in [-.066,-.251]:cy(hood,'螺钉',(s*.463,y,.413),.006,.004,'钢',12,(0,Q,0))
box(hood,'面板座',(0,-.537,.121),(.921,.022,.078),'钢',.004,(.36,0,0))
box(hood,'黑色饰面',(0,-.553,.126),(.828,.012,.059),'按键饰面',.003,(.36,0,0))
for i,x in enumerate([-.03,0,.03,.208,.24,.272,.304,.336]):
    box(hood,'机械键',(x,-.564,.123),(.023,.014,.014 if i<3 else .019),'黄铜' if i in (3,7) else '黑胶',.002,(.36,0,0))
box(hood,'风口',(0,-.281,.113),(.902,.486,.024),'阴影')
box(hood,'后挡',(0,-.056,.064),(.892,.032,.128),'锌')
box(hood,'接油槽',(0,-.082,.012),(.68,.065,.024),'锌',.006)
for s in [-1,1]:
    x=.216*s
    cy(hood,'扇芯',(x,-.262,.092),.052,.024,'锌')
    for j in range(8):
        k=group('叶',hood,(x,-.262,.094),j*pi/4)
        ball(k,'风叶',(.082,0,0),(.064,.029,.005),'生铁',16,(.126,0,.22))
    for j in range(23):box(hood,'滤网条',(x+(j-11)*.014,-.262,.074),(.006,.314,.009),'锌',.001)
    for j in [-.159,-.057,.057,.159]:box(hood,'横条',(x,-.262+j,.07),(.332,.009,.012),'钢')
    for j in [-.164,.164]:box(hood,'压框',(x+j,-.262,.07),(.01,.312,.012),'钢')
    cy(hood,'罩灯',(x,-.47,.084),.039,.018,'漆0')
    ring(hood,(x,-.47,.076),.04,.005,'锌')
box(hood,'风道',(0,-.17,.812),(.304,.21,.73),'锌')
for z in [.473,.763,1.158]:box(hood,'套箍',(0,-.17,z),(.312,.219,.037),'钢')
card(right,'积油',(1.704,-.03,1.308),.79,.671,'stain')
layer('03 · 冰箱与餐区 | Furniture')
fr=group('雪柜',back,(-.351,-.023,.026))
box(fr,'箱体',(0,-.249,.765),(.621,.495,1.515),'漆2',.023)
for x in [-.243,.243]:
    for y in [-.43,-.095]:cy(fr,'冰箱脚',(x,y,0),.026,.052,'黑胶')
for a,b in [(.018,.731),(.742,1.516)]:
    g=group('箱门 · 右轴',fr,(.305,-.506,a))
    box(g,'胶圈',(-.305,0,(b-a)/2),(.593,.024,b-a-.017),'褐',.007)
    box(g,'漆门',(-.305,-.037,(b-a)/2),(.617,.064,b-a),paint(),.018)
    box(g,'门把',(-.573,-.088,.546 if a<.1 else .189),(.03,.043,.302),'漆1',.009)
    for z in [.426,.667] if a<.1 else [.063,.307]:box(g,'端塞',(-.573,-.087,z),(.031,.045,.019),'锌')
card(fr,'画片',(.182,-.580,1.292),.073,.097,'花纸')
box(fr,'铭牌',(-.154,-.580,1.455),(.084,.006,.014),'镀铬')
# left wall coordinate runs toward back, room side is -Y
hutch=group('玻璃餐柜',left,(-3.388,-.015,0))
for x in [-.51,.51]:
    for y in [-.44,-.082]:box(hutch,'脚',(x,y,.061),(.059,.069,.127),'红木',.004,(0,-x*.25,0))
box(hutch,'底柜',(0,-.227,.492),(1.174,.446,.789),'红木',.005)
for z in [.125,.895]:box(hutch,'线脚',(0,-.245,z),(1.212,.49,.042),'红木',.005)
for i in [-1,0,1]:
    x=i*.38
    d=group('抽屉',hutch,(x,-.462,.777))
    box(d,'屉面',O,(.37,.034,.154),'红木',.004)
    pull(d,0,-.022,0,.105,False,'黄铜')
    d=group('柜门',hutch,(x-.184,-.463,.151))
    box(d,'芯板',(.184,0,.264),(.367,.028,.524),'红木')
    for xx in [.019,.349]:box(d,'竖框',(xx,-.019,.264),(.038,.02,.525),'红木',.003)
    for z in [.021,.508]:box(d,'横框',(.184,-.019,z),(.3,.02,.042),'红木',.003)
    cy(d,'锁孔',(.333,-.037,.322),.012,.019,'黄铜',16,(Q,0,0))
for x in [-.558,.558]:box(hutch,'上柜侧',(x,-.183,1.318),(.038,.353,.826),'红木',.004)
box(hutch,'柜背',(0,-.019,1.31),(1.118,.03,.816),'红木')
for z in [.941,1.185,1.419,1.732]:box(hutch,'搁板',(0,-.171,z),(1.135,.315,.024),'红木')
box(hutch,'顶板',(0,-.198,1.752),(1.183,.387,.036),'红木',.004)
for s in [-1,1]:
    g=group('玻璃滑门',hutch,(.262*s,-.34+s*.012,1.326))
    for x in [-.249,.249]:box(g,'竖档',(x,0,0),(.036,.022,.76),'红木')
    for z in [-.36,.36]:box(g,'横档',(0,0,z),(.469,.022,.04),'红木')
    box(g,'玻璃',O,(.464,.006,.687),'玻璃',0)
    box(g,'拉槽',(.25*s,-.014,-.031),(.018,.006,.073),'黄铜')
    box(g,'扣手',(.25*s,-.018,-.031),(.012,.004,.063),'黑胶')
table=group('餐桌',root,(-1.025,-2.187,0))
for i in [-1,1]:
    box(table,'围板',(i*.318,0,.683),(.023,1.055,.087),'红木')
    box(table,'围板',(0,i*.52,.683),(.632,.022,.087),'红木')
    for j in [-1,1]:box(table,'桌脚',(i*.32,j*.516,.36),(.059,.059,.72),'红木',.004)
box(table,'桌面',(0,0,.735),(.78,1.156,.03),'红木',.005)
for i,(x,y,t) in enumerate([(.145,.81,-.09),(.377,-.771,pi-.08),(.538,-.247,-Q-.175),(.49,.239,-Q+.05)]):
    ch=group('餐椅 '+str(i+1),table,(x,y,0),t)
    for s in [-1,1]:
        for j in [-1,1]:box(ch,'椅腿',(.163*s,.167*j,.212),(.034,.038,.424),'红木',.003)
        box(ch,'边撑',(.163*s,0,.19),(.018,.33,.022),'红木')
        box(ch,'横撑',(0,.167*s,.248),(.33,.018,.02),'红木')
        box(ch,'靠背',(.163*s,.202,.65),(.032,.035,.467),'红木',.003,(-.148,0,0))
        box(ch,'围板',(0,.167*s,.38),(.325,.024,.051),'红木')
    box(ch,'座',(0,0,.419),(.39,.394,.031),'红木',.005)

    box(ch,'背板',(0,.228,.841),(.315,.031,.084),'红木',.004,(-.148,0,0))
    for x in [-.097,-.033,.033,.097]:box(ch,'背条',(x,.201,.616),(.021,.022,.402),'红木',.002,(-.148,0,0))




layer('04 · 旧化与杂物 | Domestic details')
for n in ['leak','dirt','scuff','soot']:mat(n,tex=n+'.png',cut=True)
for p,a,b in [(left,Y,0),(back,-.68,1.68),(right,0,-Y),(front,-1.68,-.48)]:
    card(p,'墙根潮气',((a+b)/2,-.001,.541),b-a,.87,'dirt')
    card(p,'渗痕',((a+b)/2,-.001,H-.247),b-a,.493,'leak')
for x,z,w,h in [(-1.46,1.23,1.73,1.95),(-3.22,2.15,1.78,1.04)]:
    card(left,'灰斑',(x,-.002,z),w,h,'stain')
for g,a,b in [(back,0,1.077),(right,.621,1.096),(right,1.9,2.51)]:
    card(g,'溅痕',((a+b)/2,-.581,.211),b-a,.23,'scuff')
for g,vs in [(right,[(a,b,.00045) for a,b in [(.07,-1.28),(3.16,-1.28),(3.16,-.48),(.07,-.48)]]),(back,[(a,b,.0004) for a,b in [(-.94,-1.22),(1.4,-1.22),(1.4,-.53),(-.94,-.53)]])]:
    quad(g,'柜脚积垢',[vs[j] for j in (2,3,0,1)],'dirt')
for i in range(9):
    x=r(.73,2.4); y=r(-.54,-.14);w=r(.063,.182)
    if not 1.08<x<1.9:quad(right,'水印',[(x+u*w,y+v*w,.8313) for u,v in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]],'stain')
# cloth, hem and scallops
def cloth():
    w=.396;h=.583
    for j in range(10):
        a=-h+2*h*j/10;b=a+2*h/10
        vs=[];uv=[]
        for k in range(9):
            for i in range(49):
                y=a+(b-a)*k/8;x=w*(i/24-1)
                vs.append((x,y,.755+.0013*sin(77*x+5*y)*sin(y*17)+.0006*sin(73*y+sin(35*x))))
                uv.append((i/48,k/8 if j%2 else 1-k/8))
        mesh('碎花餐布',table,vs,grid(49,9),'花纹',sm=True,uv=uv,thin=True)
    for ii,(t,width,dep) in enumerate([(0,w,h),(Q,h,w),(pi,w,h),(-Q,h,w)]):
        g=group('垂褶',table,(0,0,.755),t)
        for a,b,m in [(0,.5,'花纹'),(.5,1,'花纹'),(1,1.19,'花边')]:
            vs=[];uv=[]
            for j in range(9):
                f=a+(b-a)*j/8
                for i in range(97):
                    u=i/48-1
                    d=.187+.011*cos(7*u+.3)+.019*abs(u)**7+.008*sin(4*u)
                    v=sin(u*15+ii)+.63*sin(u*39+ii+f*.65)+.36*sin(60*u-ii)
                    x=u*(width+f*(.016+.05*u**8+.006*v))
                    y=-dep-f*(.018+.017*v+.05*u**8+.014*sin(u*38)*u**8)
                    z=-d*f+(.0045*sin(34*pi*u) if j==8 and m=='花边' else 0)
                    vs.append((x,y,z));uv.append((i/96,1-j/8))
            mesh('蕾丝' if a==1 else '褶',g,vs,grid(97,9),m,sm=True,uv=uv,thin=True)
cloth()
def towel(g,x,y,z,w,h,tilt=0):
    g=group('搭巾',g,(x,y,z),tilt);vs=[];uv=[]
    for j in range(33):
        for i in range(35):
            t=i/34-.5;f=j/32;v=sin(t*21+f*2)+sin(t*43-.7*f)*.49
            xx=w*t*(.74+.34*f)+.009*sin(f*6)
            yy=.011*v+(.036 if f<.22 else -.023)+.008*sin(17*t+3*f)
            if .22<=f<=.31:yy+=.059*(.31-f)/.09
            zz=-h*((.22-f)*2.24 if f<=.22 else max(0,(f-.31)/.69))+.006*v+.017*t
            vs.append((xx,yy,zz));uv.append((i/34,1-f))
    mesh('棉织毛巾',g,vs,grid(35,33),'毛巾',sm=True,uv=uv,thin=True)
towel(right,1.666,-.663,.725,.25,.309,.063)
towel(back,.838,-.644,.839,.181,.36,-.1)
towel(right,2.127,-.634,.84,.149,.151)
def doily(p,c,w,h):
    x,y,z=c;box(p,'垫布',(x,y+w*.45,z),(w,w*.91,.004),'织物',.001)
    vs=[];uv=[]
    for j in range(13):
        for i in range(85):
            u=i/42-1;f=j/12
            vs.append((x+u*w*.5,y-f*.014+.004*sin(16*u),z-f*(.026+h*(1-abs(u))+.007*cos(u*14*pi))))
            uv.append((i/84,1-f))
    mesh('蕾丝垫',p,vs,grid(85,13),'花边',sm=True,uv=uv,thin=True)
doily(fr,(0,-.581,1.526),.64,.064)
doily(hutch,(-.273,-.497,.922),.37,.174)
# Chinese calendar and red diamond
cal=group('一九九四',left,(-1.052,-.012,1.585),.013)
box(cal,'挂历纸',O,(.379,.01,.794),'织物')
card(cal,'山水',(0,-.006,0),.378,.792,'山水挂历')
for z in [-.399,.399]:rod(cal,(-.199,-.008,z),(.199,-.008,z),.008,'红')
line(cal,'挂绳',[(-.14,0,.405),(0,0,.525),(.14,0,.405)],.0017,'褐')
cy(cal,'钉',(0,.003,.524),.005,.028,'锌',12,(Q,0,0))
fug=group('年画',left,(-1.524,-.005,1.501))
# UV mapping keeps character upright inside a diamond of red paper
box(fug,'红纸',O,(.382,.003,.382),'红',.0005,(0,.7854,0))
for axis in [-1,1]:
    for k in [-1,1]:rod(fug,(0,-.003,.227*k),(.227*axis,-.003,0),.002,'金')
card(fug,'福字',(0,-.004,0),.232,.232,'福')
# ceiling wiring, junctions, lamp
light0=group('白炽吊灯',root,(.064,-1.13,2.78))
for a,h,z,m in [(.073,.021,-.012,'古铜'),(.061,.024,-.03,'锌'),(.033,.045,-.061,'黄铜'),(.028,.025,-.092,'褐')]:cy(light0,'灯口',(0,0,z),a,h,m,36,b=.003)
lat(light0,'灯泡',O,[(.009,-.205),(.029,-.198),(.042,-.183),(.046,-.167),(.045,-.152),(.039,-.137),(.026,-.117),(.021,-.102),(.021,-.091)],'钨丝')
for i in range(2):
    y=-1.13+.015*i
    line(root,'布线',[(.064,y,2.767),(1.61,y,2.767),(1.655,y+.04,2.765),(1.659,-.05,2.755),(-.51+.015*i,-.033,2.73),(-.557+.015*i,-.027,2.69),(-.557+.015*i,-.027,1.613)],.005,'电线')
    for x in [.276,.64,.947,1.319]:box(root,'线夹',(x,y,2.769),(.012,.021,.021),'锌')
# deeper, furnished utility hall
box(back,'侧桌',(-1.04,1.264,.676),(.893,.548,.043),'红木')
for x in [-1.426,-.656]:
    for y in [1.041,1.441]:box(back,'腿',(x,y,.33),(.046,.052,.662),'红木')
box(back,'小柜',(-1.241,1.271,.307),(.435,.37,.614),'红木')
rod(back,(-1.397,.297,1.883),(-1.397,1.702,1.883),.013,'锌')
for j,m in enumerate(['褐','织物','酒','墨绿','褐']):
    g=group('挂衣',back,(-1.378,.37+.153*j,1.88),-1.48)
    line(g,'衣架',[(-.207,0,-.186),(0,0,-.056),(.213,0,-.186),(-.207,0,-.186)],.006,'锌')
    rod(g,(0,0,0),(0,0,-.07),.004)
    vs=[];hh=r(.681,.968)
    for k in range(17):
        for l in range(32):
            u=l*pi/16;f=k/16;vs.append(((.197+.033*f)*cos(u),(.04+.016*sin(9*u+f*1.6))*sin(u),-.107-.081*abs(cos(u))-hh*f))
    mesh('衣摆',g,vs,grid(32,17,True),m,sm=True,thin=True)
box(back,'过道气窗',(-.961,1.74,1.36),(.739,.042,.988),'压花')
for x in [-1.27,-1.002,-.694]:box(back,'窗档',(x,1.718,1.36),(.04,.035,.988),'褐')
box(back,'窗档',(-.96,1.714,1.527),(.72,.031,.043),'褐')
layer('05 · 烹具 | Pots and tableware')
def basin(p,c,R=.17,h=.126,m='钢'):
    g=group('盆',p,c)
    lat(g,'盆身',O,[(R*k,h*z) for k,z in [(.54,0),(.61,.016),(.73,.113),(.83,.32),(.966,.929),(1,.973),(1,1),(.973,1),(.948,.97),(.79,.327),(.67,.117),(.55,.062)]],m,52)
    ring(g,(0,0,h),R,.003,m)
    return g
def plate(p,c,R=.105,rot=O,m='蓝边'):
    g=group('瓷盘',p,c);g.rotation_euler=rot
    lat(g,'釉瓷',O,[(R*k,z) for k,z in [(.51,0),(.55,.003),(.58,.007),(.73,.011),(.98,.024),(1,.027),(.989,.031),(.96,.031),(.72,.017),(.51,.012)]],'瓷',40)
    for a,z in [(.98,.031),(.88,.026)]:ring(g,(0,0,z),R*a,.0011,m,N=36)
def lid(p,x,y,z,R):
    g=group('锅盖',p,(x,y,z))
    lat(g,'旋压盖',O,[(R,0),(R,.005),(R*.87,.008),(R*.78,.022),(R*.59,.032),(.039,.035),(.03,.039)],'钢',48)
    ring(g,O,R,.002,'镀铬')
    lat(g,'胶头',O,[(.021,.039),(.014,.052),(.023,.061),(.021,.067)],'黑胶',24)
k=group('水壶',right,(2.075,-.321,.831),-.06)
lat(k,'壶身',O,[(.084,0),(.094,.005),(.095,.022),(.094,.095),(.088,.119),(.078,.133),(.061,.14),(.056,.143)],'钢',64)
ring(k,(0,0,.008),.094,.003,'古铜')
lid(k,0,0,.14,.061)
for s in [-1,1]:
    box(k,'耳座',(.088*s,0,.125),(.013,.021,.059),'钢',.002,(0,-s*.36,0))
    cy(k,'铆钉',(.086*s,-.014,.128),.007,.008,'钢',16,(Q,0,0))
arc(k,(0,0,.143),.083,.121,'黑胶',.011)
line(k,'壶嘴',[(-.075,0,.075),(-.105,0,.086),(-.131,0,.123),(-.156,0,.16)],[.03,.024,.014,.016],'钢',24)
ring(k,(-.156,0,.16),.016,.002,'锌',(0,-.59,0))
cy(k,'嘴孔',(-.157,0,.161),.013,.001,'阴影',20,(0,-.59,0))
rc=group('电饭锅',right,(2.355,-.289,.836),.32)
cy(rc,'支座',(0,0,.012),.115,.025,'黑胶')
lat(rc,'搪瓷锅体',O,[(.101,.021),(.129,.031),(.138,.04),(.144,.176),(.151,.185),(.15,.195)],'瓷',56)
for a in [-1.44,-.71,.71,1.44]:label(rc,(0,0,.107),.144,.076,'牡丹',.65,a)
for s in [-1,1]:box(rc,'锅把',(.154*s,0,.158),(.069,.059,.024),'黑胶',.006)
box(rc,'开关',(0,-.146,.097),(.058,.021,.079),'漆1',.005)
box(rc,'按板',(0,-.161,.076),(.039,.021,.014),'黑胶',.003)
box(rc,'灯',(0,-.159,.115),(.016,.004,.007),'红')
ring(rc,(0,0,.194),.149,.005,'古铜')
lid(rc,0,0,.197,.142)
line(right,'软线',[(2.415,-.243,.872),(2.497,-.134,.84),(2.474,-.087,.84),(2.348,-.06,.84),(2.254,-.044,.931),(2.235,-.047,1.074)],.004,'电线')
box(right,'插座',(2.235,-.043,1.083),(.084,.03,.085),'漆2')
box(right,'插头',(2.235,-.067,1.082),(.031,.034,.035),'电线')
basin(back,(.179,-.356,.839),.166,.119)
basin(back,(-.925,1.294,.7),.122,.14,'锌');lid(back,-.925,1.294,.841,.125)
rack=group('双层碗架',back,(.974,-.357,.833))
for x in [-.193,.193]:
    line(rack,'侧架',[(x,-.119,.008),(x,-.119,.236),(x,-.098,.262),(x,.098,.262),(x,.119,.236),(x,.119,.008)],.005,'漆0')
    for z in [.018,.119]:rod(rack,(x,-.119,z),(x,.119,z),.004,'漆1')
for z in [.024,.137]:
    for y in [-.113,.113]:rod(rack,(-.194,y,z),(.194,y,z),.004,'漆1')
    for j in range(17):
        x=-.187+j*.023
        line(rack,'钢丝',[(x,-.112,z),(x,-.069,z-.025),(x,.072,z-.025),(x,.112,z)],.0019,'漆1',8)
for j in range(8):plate(rack,(-.12+.039*j,0,.221+r(-.009,.008)),r(.094,.11),(0,-1.31+r(-.08,.05),r(-.09,.08)))
board=group('菜板',back,(1.211,-.103,1.04),-.18)
box(board,'旧砧板',O,(.232,.027,.413),'菜板',.007,(.18,0,0))
ring(board,(0,-.036,.214),.027,.003,'钢',(Q,0,0))
basin(back,(1.296,-.437,.831),.087,.061,'瓷')
for j in range(4):plate(hutch,(-.389,-.216,1.197+j*.014),.107)
for j in range(3):
    for k in range(2):
        g=basin(hutch,(-.187+.157*j,-.198,1.201+k*.027),.073,.061,'瓷')
        ring(g,(0,0,.06),.073,.002,'蓝边')
for j in range(11):
    x=-.459+.09*j
    g=group('饮杯',hutch,(x,-.189+r(-.034,.026),1.431))
    if j<3:
        cy(g,'杯脚',(0,0,.003),.031,.006,'杯');cy(g,'杯柄',(0,0,.031),.004,.054,'杯')
        basin(g,(0,0,.056),.037,.066,'杯')
    else:
        lat(g,'玻璃杯',O,[(.029,0),(.034,.106),(.031,.106),(.026,.009)],'杯' if j!=8 else '奶白',24)
        ring(g,(0,0,.106),.033,.0016,'钢',N=24)


layer('06 · 储物与餐桌 | Daily life')
def jar(p,loc,h,rad,m,cap,sticker='',wide=False):
    g=group('调味罐 '+sticker,p,loc,r(-.38,.59))
    profile=[(.87,.01),(.96,.021),(1,.065),(1,.788),(.94,.82),(.88,.86),(.88,.967)] if wide else [(.89,0),(.968,.019),(1,.054),(1,.55),(.95,.626),(.68,.67),(.46,.72),(.388,.82),(.364,.91),(.451,.927),(.447,.989)]
    lat(g,'瓶身',O,[(rad*t,z*h) for t,z in profile],m,30)
    a=rad*(.924 if wide else .46)
    cy(g,'盖',(0,0,h*.939),a,h*.12,cap,32,b=.002)
    for j in range(2):ring(g,(0,0,h*(.88+.09*j)),a,.0014,cap,N=22)
    ring(g,(0,0,.005),rad*.923,.002,'古铜',N=24)
    if sticker:label(g,(0,0,h*(.433 if wide else .33)),rad*1.017,h*(.537 if wide else .28),sticker,2.157)
for j,(x,y,h,mm,cap,t) in enumerate([(.426,-.206,.249,'茶绿','墨绿','陈醋'),(.542,-.178,.271,'酱','红','酱油'),(.663,-.144,.255,'油','红','花生油'),(.769,-.161,.295,'酒','黄','老酒'),(.584,-.304,.148,'酱','黄铜',''),(.702,-.312,.172,'糖','红','味精'),(.295,-.168,.15,'酱','金','')]):
    jar(right,(x,y,.832),h,.046,mm,cap,t,j>3)
jar(back,(.065,-.155,.831),.183,.042,'黄','红','春')
for k in range(8):
    jar(hutch,(-.451+k*.127,-.236+r(-.037,.045),.953),r(.124,.212),.047,random.choice(['酱','酒','油','糖','茶绿']),random.choice(['黑胶','红','金']),['酱油','花生油','陈醋','','味精','茶','',''][k],k>3)
for j in range(2):jar(hutch,(-.418+j*.112,-.219,1.77),.156,.048,'酒','锌','',True)
basin(hutch,(-.281,-.388,.925),.075,.043,'瓷')
plate(table,(.113,-.011,.757),.146,m='红')
def orange(c):
    ball(table,'砂糖橘',c,(r(.035,.041),r(.036,.04),.0345),random.choice(['橘','桔']),24)
    cy(table,'果蒂',(c[0],c[1],c[2]+.0345),.005,.003,'梗',10)
for i in range(6):orange((.113+.086*cos(i*pi/3),-.011+.086*sin(i*pi/3),.804))
for i in range(2):orange((.112+.047*cos(i*tau/3+.63),-.011+.044*sin(i*tau/3+.63),.854-.004*i))
flask=group('印花暖水瓶',table,(-.215,-.143,.757),.72)
cy(flask,'暖壶',(.0,0,.151),.081,.298,'红',52,b=.006)
for a in [0,1.48,-1.48,3.05]:label(flask,(0,0,.163),.0819,.267,'暖壶',1.47,a)
for z in [.01,.025,.286]:ring(flask,(0,0,z),.081,.003,'黄铜')
cy(flask,'壶肩',(0,0,.301),.069,.023,'古铜')
cy(flask,'盖',(0,0,.344),.043,.066,'钢',44,b=.005)
ring(flask,(0,0,.326),.045,.003,'镀铬')
line(flask,'把手',[(.07,0,.273),(.116,0,.254),(.114,0,.134),(.075,0,.109)],.009,'褐')
arc(flask,(0,0,.232),.088,-.114,'锌',.0025)
tin=group('老茶罐',table,(-.203,.075,.757),.62)
cy(tin,'茶罐',(0,0,.106),.069,.211,'糖',40,b=.004)
label(tin,(0,0,.107),.0697,.192,'米罐',2.548)
cy(tin,'罐盖',(0,0,.213),.071,.012,'黄铜')
ball(tin,'钮',(0,0,.227),.013,'黄铜')
jar(table,(-.111,.196,.757),.151,.042,'酱','古铜','',True)
tea=group('搪瓷缸',table,(.014,-.364,.756),.839)
cy(tea,'瓷缸',(0,0,.056),.056,.109,'瓷',48,b=.006)
label(tea,(0,0,.053),.0566,.049,'牡丹',1.34)
ring(tea,(0,0,.11),.056,.002,'蓝边')
cy(tea,'杯盖',(0,0,.115),.058,.008,'瓷')
ball(tea,'钮',(0,0,.128),.013,'黄铜')
ring(tea,(.055,0,.06),.037,.005,'奶白',(Q,0,0),.924)
rail=group('挂钩',right,(2.267,-.079,1.538))
box(rail,'挂轨',O,(.66,.025,.027),'锌',.004)
for j,m in enumerate(['红','黄铜','竹','生铁','古铜','红木']):
    x=(j-2.5)*.105
    line(rail,'挂钩',[(x,.002,0),(x,-.019,-.033),(x,-.041,-.037),(x,-.049,-.024)],.003,'钢')
    g=group('勺柄',rail,(x,-.034,-.054),r(-.42,.42))
    g.rotation_euler.y=r(-.094,.092)
    ring(g,O,.014,.0025,'锌',(Q,0,0),N=16)
    cy(g,'防烫柄',(0,0,-.092),.011,.158,m,20,b=.002)
    cy(g,'杆',(0,0,-.217),.0045,.136,'钢',16)
    cy(g,'箍',(0,0,-.166),.012,.017,'镀铬')
    if j in [1,4]:
        box(g,'铲头',(0,0,-.318),(.081,.012,.084),'钢',.003,(-.297,.05,0))
    else:
        t=basin(g,(0,.009,-.315),.052 if j!=2 else .044,.026,'钢')
        t.rotation_euler=(1.207,0,0)
        if j==0:
            for a in range(3):
                for b in range(6*(1+a)):
                    ang=b*tau/(6*(a+1));rr=.012*(a+1)
                    cy(t,'漏孔',(rr*cos(ang),rr*sin(ang),.002 if a<2 else .005),.00248,.0022,'生铁',8)
pot=group('备用锅',right,(.945,-.292,.832))
basin(pot,O,.121,.096,'钢')
lid(pot,0,0,.096,.119)
for s in [-1,1]:box(pot,'耳',(.133*s,0,.078),(.048,.04,.014),'钢')

st=group('木凳和菜篮',right,(2.736,-.397,0),.047)
box(st,'凳面',(0,0,.43),(.34,.304,.036),'红木',.007)
for s in [-1,1]:
    for j in [-1,1]:box(st,'凳脚',(.116*s,.095*j,.209),(.036,.04,.421),'红木',.003,(-j*.13,s*.134,0))
    box(st,'横撑',(0,.107*s,.156),(.253,.024,.028),'红木')
    box(st,'横撑',(.126*s,0,.124),(.021,.214,.031),'红木')
bk=group('菜篮',st,(0,0,.449),.21)
cy(bk,'篮底',(0,0,.004),.122,.008,'藤')
for i in range(28):
    t=i*tau/28
    rod(bk,(.117*cos(t),.117*sin(t),0),(.164*cos(t),.164*sin(t),.218),.0047,'藤','篾',8)
for i in range(24):
    pts=[]
    for k in range(84):
        t=k*tau/84;rr=.118+i*.002+.004*cos(t*14+i*pi)
        pts.append((rr*cos(t),rr*sin(t),.007+.0089*i))
    line(bk,'藤条',pts,.0042,'藤',6,True)
ring(bk,(0,0,.219),.165,.007,'藤',N=48)
for s in [-1,1]:arc(bk,(.153*s,0,.201),.051,.091,'藤',.007,Q)
bag=group('菜袋',st,(-.076,-.188,.189))
for i in range(9):
    ball(bag,'青菜',(r(-.063,.063),r(-.059,.059),r(.042,.127)),(.037,.037,.053),random.choice(['黄','葱绿','梗']),14)
vs=[]
for j,(rad,z) in enumerate([(.074,0),(.115,.027),(.124,.081),(.119,.123),(.101,.154),(.068,.189),(.044,.212),(.018,.231),(.026,.25)]):
    for i in range(56):
        a=tau*i/56;R0=rad+.008*sin(14*a+z*11)+.004*cos(22*a-z*5)+.01*cos(5*a+z*5)
        vs.append((R0*cos(a),R0*sin(a),z+.007*sin(7*a)))
mesh('袋身',bag,vs,grid(56,9,True),'塑料',sm=True,thin=True)
for k in [-1,1]:
    line(bag,'袋提手',[(.015*k,0,.237),(.056*k,.012,.288),(.044*k,.016,.333),(.014*k,.005,.344),(.006*k,0,.259)],.008,'塑料')
for t in [-.31,.31]:ring(bag,(t*.051,0,.276),.021,.006,'塑料',(Q,0,t),1.48)
layer('07 · 绿植与小物 | Greens')
mat('叶脉','598233',.32,0,'pothos.jpg')
def leaf(p,pt,d,w,m):
    if p==plant:
        f=V(d);a=f.cross(V((r(.2,1),r(-.78,1),r(-.46,.49)))).normalized();b=a.cross(f).normalized()
        vs=[];uv=[]
        for j in range(16):
            t=j/15
            for k in range(7):
                ss=k/3-1;sw=max(.015,sin(pi*t**.641))**.732*(1.14-.51*t)
                vs.append(V(pt)+f*(t+.162*abs(ss)**1.2*sw*(t-.66))+a*w*ss*sw+b*(.317*sin(t*pi)-abs(ss)*.372)*w+V((0,0,.78*w*sin(t*pi))))
                uv.append((k/6,t))
        mesh('心形叶',p,vs,grid(7,16),'叶脉',sm=True,thin=True,uv=uv)
        return
    f=V(d);a=f.cross(V((.925,.54+.58*sin(88*f.z),.196))).normalized();b=a.cross(f).normalized()
    vs=[]
    for j in range(10):
        t=j/9
        for k in [-1,0,1]:
            vs.append(V(pt)+f*t+a*w*k*sin(pi*t**.703)**.776+b*(.39*sin(t*pi)-abs(k)*.23)*w+V((0,0,1))*sin(t*pi)*w*.67)
    mesh('叶片',p,vs,grid(3,10),m,sm=True,thin=True)
plant=group('绿萝',hutch,(.21,-.226,1.775))
lat(plant,'花盆',O,[(.087,0),(.128,.149),(.135,.158),(.139,.18),(.129,.18),(.125,.167)],'墨绿')
for i in range(37):
    t=i*2.4;pt=(r(.11,.232)*cos(t),r(.065,.195)*sin(t),r(.203,.34))
    rod(plant,(0,0,.147),pt,.0029,'梗')
    leaf(plant,pt,(.11*cos(t),.11*sin(t),r(-.106,.103)),r(.039,.063),random.choice(['梗','叶','葱绿']))
for j in range(4):
    pts=[]
    for i in range(17-j*3):
        u=i*.042;v=(.135+j*.101+sin(j+u*12)*.064,-.188-.078*sin(u*3.5)-.024*j,.225-u)
        pts.append(v);a=(-1)**(i+j)
        leaf(plant,v,(a*r(.052,.105),-.039,-r(.052,.126)),r(.028,.051),random.choice(['梗','叶','葱绿']))
    line(plant,'藤蔓',[(0,0,.153)]+pts,.0027,'梗')
vase=group('插花',fr,(-.117,-.32,1.532))
lat(vase,'花瓶',O,[(.061,0),(.073,.073),(.078,.132),(.071,.162),(.043,.181),(.042,.224),(.054,.244),(.048,.246),(.037,.229)],'瓷')
label(vase,(0,0,.101),.0785,.132,'花瓶',2.3)
for z in [.017,.229,.244]:ring(vase,(0,0,z),.063 if z<.2 else .05,.003,'蓝边')
for j in range(14):
    t=j*2.4;x=cos(t)*r(.063,.18);y=sin(t)*r(.048,.124);z=r(.332,.513)
    line(vase,'花枝',[(0,0,.211),(x*.149,y*.166,.26),(x,y,z)],.0026,'梗',7)
    for s in [-1,1]:leaf(vase,(x*.56,y*.54,z*.55+.123),(.05*s,.014,.064),.023,'叶')
    m='黄' if j in [4,8] else random.choice(['粉','暗粉'])
    g=group('花',vase,(x,y,z),r(-1.1,1.2));g.rotation_euler.x=r(.44,1.4)
    ball(g,'蕊',O,.011,'黄',10)
    for i in range(9):
        a=i*tau/9
        ball(g,'花瓣',(.018*cos(a),.018*sin(a),.007),(.018,.009,.005),m,8,(0,-.3,a))
clock=group('机械闹钟',fr,(.142,-.414,1.603),-.103)
box(clock,'红壳',O,(.174,.059,.138),'酒',.016)
box(clock,'钟面',(0,-.032,0),(.159,.009,.12),'时钟',.003)
for x in [-.057,.057]:ball(clock,'座',(x,0,-.068),.009,'黑胶',12)
