"""Refit the two existing service runs in the saved courtyard, leaving each route editable."""
import math
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from courtyard_mesh import Batch,mat
CEMENT='电杆 · 离心混凝土与雨蚀'
ANGLE='电杆 · 斑锈角钢'
ZINC='电杆 · 镀锌紧固件'
PORCELAIN='电杆 · 陈年茶白瓷'
DARK='电杆 · 沥青绝缘层'
WIRE='电杆 · 绞线'
RUNS=[('院后水泥电杆、横担与三线',43.13,[-41.4,-22.6,-6.9,9.95,24.0]),
      ('左侧院角架空线',-43.13,[-12.,1.25,12.05])]

def shaft(b,x,y,z,index):
    # Texture seam faces away from the courtyard. Eight separate height-registered strips.
    n=32
    origin = math.pi if x<0 else 0
    profile=[(-.12,.150),(.028,.148),(.73,.140),(2.28,.126),(4.52,.105),
             (5.90,.092),(6.555,.086),(6.568,.081)]
    rings=[]
    for h,r in profile:
        ring=[]
        for k in range(n):
            t=origin+math.tau*k/n
            radius=r+.00072*math.sin(6*t+index+h*.45)+.00043*math.sin(7*t+index*.41)
            ring.append((x+radius*math.cos(t),y+radius*math.sin(t),z+h))
        rings.append(ring)
    for j,(lower,upper) in enumerate(zip(rings,rings[1:])):
        v0=(profile[j][0]+.12)/6.76
        v1=(profile[j+1][0]+.12)/6.76
        for k in range(n):
            a=(index+.003+.994*k/n)/8
            c=(index+.003+.994*(k+1)/n)/8
            kk=(k+1)%n
            b.face([lower[k],lower[kk],upper[kk],upper[k]],CEMENT,[(a,v0),(c,v0),(c,v1),(a,v1)],True)
    b.face(rings[0][::-1],CEMENT)
    b.face(rings[-1],CEMENT)

def bolt(b,point,axis,r=.012):
    a=Vector(point)
    d=Vector(axis).normalized()
    b.tube([a,a+d*.0028],r*1.34,ZINC,12)
    b.tube([a+d*.0028,a+d*.012],r,ZINC,6)
    b.tube([a+d*.012,a+d*.016],r*.58,ANGLE,7)

def band(b,x,y,z,r,width):
    b.tube([(x,y,z-width/2),(x,y,z+width/2)],r+.006,ANGLE,26)
    for side in (-1,1):
        b.box((x+side*(r+.014),y,z),(.042,.017,width),ANGLE)
        bolt(b,(x+side*(r+.019),y+.008,z),(0,1,0),.0085)

def insulator(b,x,y,z):
    # Each porcelain pin terminates at the conductor's underside. The two ties wrap over the wire.
    b.tube([(x,y,z-.006),(x,y,z+.061)],.016,ZINC,14)
    b.tube([(x,y,z+.019),(x,y,z+.027)],.029,ANGLE,18)
    p=[(.024,.026),(.041,.032),(.046,.051),(.042,.066),(.052,.068),(.074,.037),
       (.088,.032),(.094,.046),(.089,.059),(.098,.061),(.121,.035),(.137,.034),
       (.143,.047),(.140,.056),(.149,.057),(.166,.038),(.181,.033),(.188,.040),(.197,.034)]
    b.tube([(x,y,z+d) for d,_ in p],[r for _,r in p],PORCELAIN,20)
    end=Vector((x,y,z+.206))
    for side in (-1,1):
        yy=y+.018*side
        b.tube([(x-.030,yy,z+.179),(x-.015,yy,z+.203),(x-.008,yy,z+.215),
                (x+.007,yy,z+.215),(x+.018,yy,z+.199),(x+.031,yy,z+.177)],.0029,ZINC,6)
    return end

def head(b,x,y,grade):
    z=grade+6.372
    band(b,x,y,z,.089,.056)
    band(b,x,y,grade+5.954,.093,.051)
    # The channel section rests outside the mast and bears on both triangular braces.
    b.box((x,y+.102,z),(1.544,.013,.086),ANGLE)
    for k in (-1,1):
        b.box((x,y+.140,z+.038*k),(1.544,.077,.011),ANGLE)
        bolt(b,(x+.045*k,y+.111,z),(0,1,0),.014)
        b.beam((x+.042*k,y+.107,grade+5.951),(x+.491*k,y+.133,z-.048),.036,.026,ANGLE)
        bolt(b,(x+.489*k,y+.112,z),(0,1,0),.012)
        bolt(b,(x+.033*k,y+.112,grade+5.953),(0,1,0),.010)
    b.tube([(x,y,grade+6.53),(x,y,grade+6.567),(x,y,grade+6.579)],[.091,.091,.086],ANGLE,24)
    ties=[]
    for offset in (-.633,0,.633):
        if offset:
            base=z+.043
            b.tube([(x+offset,y+.139,base-.118),(x+offset,y+.139,base)],.012,ZINC,12)
            bolt(b,(x+offset,y+.139,base-.089),(0,0,-1),.015)
            ties.append(insulator(b,x+offset,y+.139,base))
        else:
            ties.append(insulator(b,x,y,grade+6.579))
    return ties

def service(b,x,y,grade,index):
    # Additional telephone service is present on selected columns. Keep the street-facing cabinet attached.
    side=-1 if x>0 else 1
    def pt(distance,dy,height):return (x+side*distance,y+dy,grade+height)
    for z in (4.78,4.50,3.62,2.21,.69):
        r=.148-.0096*z
        band(b,x,y,grade+z,r,.027)
        if z>4:
            b.box(pt(r+.022,0,z),(.048,.24,.025),ANGLE)
        else:
            b.box(pt(r+.014,.025,z),(.025,.092,.023),ANGLE)
    b.box(pt(.195,0,4.64),(.119,.283,.418),ANGLE)
    b.box(pt(.255,0,4.64),(.012,.263,.395),DARK)
    b.box(pt(.265,0,4.64),(.015,.255,.388),ANGLE)
    b.box(pt(.204,0,4.859),(.179,.319,.012),ZINC)
    b.box(pt(.290,0,4.84),(.009,.317,.036),ANGLE)
    for dy in (-.104,.104):
        for z in (4.475,4.817):bolt(b,pt(.272,dy,z),(side,0,0),.006)
    for i in range(4):
        b.box(pt(.274,0,4.503+i*.018),(.010,.151,.006),ZINC)
    b.box(pt(.277,-.083,4.661),(.011,.028,.054),ZINC)
    b.tube([pt(.19,.04,4.44),pt(.19,.04,4.393)],.026,DARK,12)
    b.tube([pt(.19,.04,4.402),pt(.19,.04,4.30),pt(.133,.04,4.18),
            pt(.134,.04,3.62),pt(.148,.04,2.21),pt(.163,.04,.69),pt(.17,.04,-.05)],.014,DARK,12)
    b.tube([pt(.162,.04,.72),pt(.17,.04,-.05)],.019,ANGLE,14)
    for z,r in ((.69,.162),(2.21,.148),(3.62,.134)):
        b.box(pt(r+.016,.04,z),(.009,.061,.023),ZINC)
    # A little coiled reserve by the branch box. Both ends are gathered at a gland.
    path=[pt(.20,-.065,4.44),pt(.20,-.097,4.378)]
    for j in range(49):
        a=j*math.tau/24
        path.append(pt(.205+.017*j/48,-.08+.105*math.sin(a),4.246+.124*math.cos(a)))
    path.extend([pt(.223,-.043,4.392),pt(.223,-.043,4.44)])
    b.tube(path,.007,DARK,8)
    b.box(pt(.215,-.08,4.122),(.042,.014,.026),ZINC)
    return Vector(pt(.172,.14,4.68))

def span(b,a,c,sag,rad,material):
    points=[]
    for i in range(37):
        t=i/36
        q=a.lerp(c,t)
        q.z-=4*t*(1-t)*sag
        points.append(q)
    assert (points[0]-a).length<.0001 and (points[-1]-c).length<.0001
    b.tube(points,rad,material,7)

def weather_poles(scene,cache):
    def assign(name,source,hex_color,metal):
        key='pole-'+source
        m=mat(name,hex_color,.76,metal,cache/(key+'.jpg'),cache/(key+'-n.jpg'),cache/(key+'-r.jpg'))
        for node in m.node_tree.nodes:
            if node.type=='NORMAL_MAP':node.inputs['Strength'].default_value=.52
    assign(CEMENT,'cement','938d81',0)
    assign(ANGLE,'iron','575753',.46)
    mat(ZINC,'8d887c',.45,.65)
    mat(PORCELAIN,'ad9d82',.31,.06)
    mat(DARK,'34332e',.75,.05)
    mat(WIRE,'413e36',.54,.31)
    supports=[]
    for name in ('草地及外围绿化','人行道及楼门铺装'):
        ob=scene.objects[name]
        supports.append(BVHTree.FromPolygons([ob.matrix_world@v.co for v in ob.data.vertices],[tuple(p.vertices) for p in ob.data.polygons]))
    index=0
    for name,x,stations in RUNS:
        original=scene.objects[name]
        b=Batch()
        previous=None
        branch=None
        for y in stations:
            surface=max(p.z for tree in supports if (p:=tree.ray_cast((x,y,1.0),(0,0,-1),1.1)[0]) is not None)
            grade=surface-original.matrix_world.translation.z
            shaft(b,x,y,grade,index)
            ties=head(b,x,y,grade)
            if previous is not None:
                for wire,(a,c) in enumerate(zip(previous,ties)):
                    length=(c-a).length
                    span(b,a,c,(.022+.002*abs(wire-1))*length,.009,WIRE)
            if index in (1,3,6,7):
                feed=service(b,x,y,grade,index)
                if index==7:
                    span(b,branch,feed,.276,.007,DARK)
                branch=feed
            previous=ties
            index+=1
        tmp=b.build(name+' · 精修',original.users_collection[0])
        original.data=tmp.data
        bpy.data.objects.remove(tmp,do_unlink=True)
        original['电杆根数']=len(stations)
        original['架空导线跨数']=(len(stations)-1)*3
        original['杆脚埋深米']=.12
        print('POLE',name,len(stations),'posts',len(b.f),'faces',flush=True)
    bpy.context.view_layer.update()
