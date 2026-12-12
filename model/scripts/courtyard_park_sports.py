"""Outdoor exercise equipment, including the supports, bearings and wearing parts."""
import math
import bpy,bmesh
from mathutils import Vector
from courtyard_mesh import Batch
from courtyard_fixture_repair import maps,surface_tree
B='运动器材 · 褪蓝钢管';Y='运动器材 · 旧赭黄扶手';S='运动器材 · 钝锌五金';R='运动器材 · 老橡胶';C='老单元门 · 粗砂灰泥门套';N='球网 · 风化暗红漆';TOP='球台 · 磨耗青灰面层'
class Assembly(Batch):
    def pipe(self,points,r,material,n=20,vertical=False):
        p=[Vector(x) for x in points];length=[0.]
        for a,b in zip(p,p[1:]):length.append(length[-1]+(b-a).length)
        rings=[]
        for i,v in enumerate(p):
            d=(p[min(i+1,len(p)-1)]-p[max(i-1,0)]).normalized()
            if not rings:
                ref=Vector((0,0,1)) if abs(d.z)<.89 else Vector((0,1,0))
                u=d.cross(ref).normalized()
            else:u=(u-d*u.dot(d)).normalized()
            vv=d.cross(u);radius=r[i] if isinstance(r,(list,tuple)) else r
            rings.append([v+radius*(u*math.cos(j*math.tau/n)+vv*math.sin(j*math.tau/n)) for j in range(n)])
        self.face(rings[0][::-1],material);self.face(rings[-1],material)
        for i,(a,b) in enumerate(zip(rings,rings[1:])):
            t0=length[i]/length[-1];t1=length[i+1]/length[-1]
            for j in range(n):
                ang0=j/n;ang1=(j+1)/n;k=(j+1)%n
                uv=[(t0,ang0),(t0,ang1),(t1,ang1),(t1,ang0)]
                if vertical:uv=[(y,x) for x,y in uv]
                self.face([a[j],a[k],b[k],b[j]],material,uv,smooth=True)
    def bolt(self,p,axis,r=.009):
        p=Vector(p);axis=Vector(axis).normalized()
        self.pipe([p,p+axis*.0028],r*1.51,S,16);self.pipe([p+axis*.0028,p+axis*.0095],r,S,6)
    def post(self,x,y,h,r=.043,soil=False):
        # Concrete core is slightly buried. Grout, flange and upright overlap by a millimetre at their interfaces.
        start=.020 if soil else .007
        self.pipe([(x,y,-.092 if not soil else -.021),(x,y,start-.003),(x,y,start)],[.120,.118,.111],C,24)
        self.pipe([(x,y,start-.0006),(x,y,start+.012)],.103,B,28)
        self.pipe([(x,y,start+.010),(x,y,start+.031),(x,y,.075),(x,y,h-.016),(x,y,h)],[r+.015,r+.011,r,r,r*.93],B,28,True)
        for j in range(4):
            a=(j+.5)*math.pi/2;self.bolt((x+.079*math.cos(a),y+.079*math.sin(a),start+.012),(0,0,1))
    def joint(self,p,axis,r=.032):
        p=Vector(p);a=Vector(axis).normalized()
        self.pipe([p-a*.039,p-a*.033,p+a*.032,p+a*.038],[r*.94,r,r,r*.94],B,24)
        self.bolt(p+Vector((0,-r*.91,0)),(0,-1,0),.008)
    def bar(self,x1,x2,y,z):
        length=.105
        points=[(x1,y,z-.145)]
        for j in range(9):
            t=math.pi-j*math.pi/16
            points.append((x1+length+length*math.cos(t),y,z-length+length*math.sin(t)))
        for j in range(9):
            t=math.pi/2-j*math.pi/16
            points.append((x2-length+length*math.cos(t),y,z-length+length*math.sin(t)))
        points.append((x2,y,z-.145));self.pipe(points,.023,Y,24)
def bars(kind):
    b=Assembly()
    if kind=='pair':
        for yy in (-.37,.37):
            for xx in (-1.56,1.56):
                b.post(xx,yy,1.369);b.joint((xx,yy,1.363),(0,0,1),.040)
            b.bar(-1.56,1.56,yy,1.50)
    elif kind=='stretch':
        for xx in (-.78,.78):b.post(xx,0,1.126,soil=True);b.joint((xx,0,1.115),(0,0,1),.038)
        b.bar(-.78,.78,0,1.248)
    else:
        for j in range(5):
            x=j*.95;h=1.235+.031*(j%2)
            b.post(x,0,h,.043);b.ell((x,0,h-.001),(.042,.042,.010),B,24,8)
        for j in range(4):
            x=j*.95;z=1.137+.027*(j%2)
            b.pipe([(x+.043,0,z),((j+1)*.95-.043,0,z)],.023,Y,22)
            for q,sg in ((x,1),((j+1)*.95,-1)):
                b.joint((q+sg*.062,0,z),(1,0,0),.030)
    return b
def walker():
    b=Assembly()
    for x in (-.69,.69):b.post(x,0,1.16,.054)
    z=.995;b.pipe([(-.69,0,z),(.69,0,z)],.034,S,24)
    # Each arm pivots fore and aft about the common shaft on a separate flanged bearing.
    for side in (-1,1):
        x=side*.244
        b.pipe([(x-.075,0,z),(x-.061,0,z),(x+.061,0,z),(x+.075,0,z)],[.062,.071,.071,.060],B,28)
        for sg in (-1,1):
            b.pipe([(x+sg*.070,0,z),(x+sg*.081,0,z)],.052,S,22)
            b.bolt((x+sg*.081,0,z),(sg,0,0),.016)
        off=.091*side
        b.pipe([(x,0,z-.047),(x,off*.08,z-.195),(x,off*.86,.358),(x,off,.300)],.024,Y,24)
        b.pipe([(x-.073,off,.288),(x+.073,off,.288)],.019,S,18)
        # Pierced non-slip foot tray with open drainage slots, rolled outer lips and a toe stop.
        for sy in (-1,1):b.box((x,off+sy*.151,.274),(.163,.025,.036),Y)
        for sx in (-1,1):
            b.box((x+sx*.076,off,.274),(.018,.300,.041),Y)
            b.tube([(x+sx*.077,off-.143,.308),(x+sx*.077,off+.129,.308),(x+sx*.069,off+.145,.318)],.008,Y,12)
        for j in range(9):
            yy=off-.126+j*.032
            b.box((x,yy,.284),(.143,.020,.020),Y)
            if j not in (1,7):b.box((x,yy,.297),(.113,.010,.006),R)
        b.box((x,off+.150,.304),(.159,.017,.066),Y)
    # The grab rail returns continuously to the two uprights.
    b.pipe([(-.69,0,1.102),(-.69,.075,1.230),(-.69,.253,1.319),(-.655,.334,1.339),(-.584,.36,1.345),(.584,.36,1.345),(.655,.334,1.339),(.69,.253,1.319),(.69,.075,1.230),(.69,0,1.102)],.024,Y,24)
    for x in (-.27,.27):
        b.pipe([(x-.105,.36,1.345),(x+.105,.36,1.345)],.029,R,22)
        for q in (-.086,-.066,.066,.086):b.pipe([(x+q-.002,.36,1.345),(x+q+.002,.36,1.345)],.031,R,22)
    return b
def shoulder():
    b=Assembly();b.post(0,0,1.31,.063,True)
    for side in (-1,1):
        axis=Vector((0,side*.954,.300));base=Vector((0,0,1.17));center=base+axis*.347
        u=Vector((1,0,0));v=axis.cross(u).normalized()
        b.pipe([base+axis*.024,base+axis*.254],.043,B,26)
        b.pipe([base+axis*.239,base+axis*.282,base+axis*.324],[.057,.065,.057],B,28)
        b.pipe([center-axis*.023,center+axis*.022],.053,S,28)
        b.bolt(center+axis*.023,axis,.017)
        # A complete curved rim and swept spokes rotate clear of both bushes.
        rim=[center+(u*math.cos(k*math.tau/64)+v*math.sin(k*math.tau/64))*.293 for k in range(65)]
        b.pipe(rim,.0175,Y,18)
        phase=.38 if side>0 else -.43
        for j in range(3):
            a=phase+j*math.tau/3
            def radial(rr,ang):return center+rr*(u*math.cos(ang)+v*math.sin(ang))
            b.pipe([radial(.043,a-.28),radial(.14,a-.21),radial(.245,a-.05),radial(.286,a)],.011,B,16)
        a=phase+.06;grip=center+(u*math.cos(a)+v*math.sin(a))*.272
        b.pipe([grip,grip+axis*.063],.009,S,12)
        b.pipe([grip+axis*.047,grip+axis*.054,grip+axis*.094,grip+axis*.103],[.019,.022,.022,.016],R,18)
    return b
def table():
    b=Assembly();edge='球台 · 露砂断边'
    # Two half slabs meet at the centre. A few eroded arrises interrupt the silhouette.
    for seg,(lo,hi) in enumerate(((-1.37,-.002),(.002,1.37))):
        Y=.7625
        plan=[(lo+.009,-Y),(lo+(hi-lo)*.31,-Y),(lo+(hi-lo)*.31+.026,-Y+(.006 if not seg else .001)),(lo+(hi-lo)*.31+.073,-Y),(hi-.008,-Y),(hi,-Y+.008),(hi,Y-.011),(hi-.009,Y),(lo+.020,Y),(lo,Y-.019),(lo,-Y+.009)]
        low=[(x,y,.684) for x,y in plan]
        lip=[(x,y,.753-(.011 if i==2 and not seg else 0)) for i,(x,y) in enumerate(plan)]
        high=[(x*.9991,y*.997,.760-(.007 if i==2 and not seg else 0)) for i,(x,y) in enumerate(plan)]
        b.face(low[::-1],edge)
        for j in range(len(plan)):
            k=(j+1)%len(plan)
            for lower,upper in ((low,lip),(lip,high)):
                b.face([lower[j],lower[k],upper[k],upper[j]],edge)
        # A triangle fan keeps the playfield planar and limits the chip to the rim.
        center=((lo+hi)/2,0,.760)
        for j in range(len(plan)):
            p=[center,high[j],high[(j+1)%len(plan)]];b.face(p,TOP,[(x/2.74+.5,y/1.525+.5) for x,y,z in p])
    for xx in (-.84,.84):
        for yy in (-.46,.46):
            prev=None
            for z,dx,dy in [(-.083,.105,.116),(0,.105,.116),(.026,.108,.119),(.065,.091,.098),(.59,.072,.079),(.644,.096,.109)]:
                ring=[(xx+sx*dx,yy+sy*dy,z) for sx,sy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
                if prev:
                    for j in range(4):b.face([prev[j],prev[(j+1)%4],ring[(j+1)%4],ring[j]],edge)
                else:b.face(ring[::-1],edge)
                prev=ring
            b.face(prev,edge)
        b.box((xx,0,.644),(.191,1.19,.086),edge)
    for sy in (-1,1):
        yy=sy*.792
        b.box((0,yy,.738),(.091,.087,.022),S)
        b.pipe([(0,yy,.744),(0,yy,.922)],.014,N,16)
        for xx in (-.029,.029):b.bolt((xx,yy,.748),(0,0,1),.006)
    for i in range(81):
        yy=-.789+i*1.578/80
        b.pipe([(0,yy,.777),(0,yy,.913)],.0019,N,6)
    for j in range(8):
        z=.778+j*.019
        b.pipe([(.002,-.793,z),(.002,.793,z)],.0019,N,6)
    b.box((0,0,.919),(.016,1.608,.018),N)
    return b
def park(scene,cache):
    for key,name,col,metal in [('equip-blue',B,'435961',.23),('equip-ochre',Y,'a28a51',.21),('equip-oldsteel',S,'817f73',.59),('equip-rubber',R,'41423a',.02),('equip-net',N,'765448',.40),('pingpong-finish',TOP,'73847a',0),('coping','球台 · 露砂断边','989482',0)]:
        maps(cache,key,name,col,metal)
    targets={'双脚漫步机 A':walker,'双向肩部活动轮':shoulder,'健身场 · 双杠':lambda:bars('pair'),'林下伸展杠':lambda:bars('stretch'),'健身场 · 连排蓝柱拉伸杠':lambda:bars('row'),'乒乓球台及金属网':table}
    terrain=[surface_tree(scene.objects[n]) for n in ('健身场 · 磨耗分缝水泥地坪','林下健身 · 压实土地面','草地及外围绿化') if n in scene.objects]
    for n,builder in targets.items():
        o=scene.objects[n];shape=builder();tmp=shape.build(n+'精修网格',o.users_collection[0]);o.data=tmp.data;bpy.data.objects.remove(tmp,do_unlink=True)
        bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000008)
        for e in bm.edges:
            if e.is_manifold:e.smooth=e.calc_face_angle(0)<.63
        bm.to_mesh(o.data);bm.free()
        # Sample around every foundation. All feet on this device sit on the same built surface.
        o.data.update();matx=o.matrix_world.copy()
        verts=[matx@v.co for v in o.data.vertices];low=min(v.z for v in verts)
        pts={(round(v.x,4),round(v.y,4)) for v in verts if abs(v.z-low)<.00015}
        hits=[]
        for x,y in pts:
            hh=[p.z for t in terrain if (p:=t.ray_cast((x,y,1.2),(0,0,-1),1.7)[0]) is not None]
            if hh:hits.append(max(hh))
        assert hits,(n,'no substrate')
        grade=max(hits)
        assert sum(grade-z<.004 for z in hits)/len(hits)>.67,(n,'discontinuous bearing')
        o.location.z=grade-.0004
        depth=-min(v.co.z for v in o.data.vertices)*o.scale.z+.0004
        assert grade-depth<=min(hits)+.0005,(n,grade,depth,min(hits))
        o['接地复核点数']=len(hits);o['底座埋深毫米']=round(depth*1000,1)
        print('PARK',n,len(o.data.polygons),'sampled',len(hits),'of',len(pts),'height',round(min(hits),4),flush=True)
    bpy.context.view_layer.update()
