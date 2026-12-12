"""Overlapping individually shaped corrugated sheets with fastened laps and local eave damage."""
import math,random,bpy,bmesh
from courtyard_mesh import Batch,M
def replace_panels(o,sign,idx,topname):
    me=o.data;c=o.users_collection[0];oldtop=me.materials.find(topname)
    bm=bmesh.new();bm.from_mesh(me)
    # Remove both surfaces of the original continuous canopy. Its steel frame and gutter stay.
    sheetfaces=[f for f in bm.faces if f.material_index==oldtop or (abs(f.normal.z)>.38 and max(v.co.y for v in f.verts)-min(v.co.y for v in f.verts)>3.59 and min(v.co.z for v in f.verts)>2.6)]
    bmesh.ops.delete(bm,geom=sheetfaces,context='FACES');bm.to_mesh(me);bm.free()
    boltold=next(q for q in c.objects if q.name.startswith(('南' if sign<0 else '北')+'棚 · 压板螺钉'))
    bolt=Batch();rng=random.Random(361+idx);pitch=14.5/91;cy=sign*2.95
    # A tighter edge on the replacement panels contrasts with relaxed edges on the original runs.
    for panel in range(13):
        b=Batch();start=-7.25+panel*pitch*7;stop=start+pitch*7
        ee=rng.uniform(-.020,.091);high=rng.uniform(-.014,.050)
        curl=rng.uniform(-.027,.024)
        features=([(.41,-.059,.19)] if panel==(3 if idx==0 else 1) else
                  [(.87,.086,.20),(.57,-.036,.13)] if panel==(8 if idx==0 else 10) else
                  [(.13,-.047,.11)] if panel==5 else [])
        phase=rng.uniform(-math.pi,math.pi);weather=rng.uniform(.51,1)
        newer=panel in ((2,8) if not idx else (4,10))
        def Z(x,t):
            within=(x-start)/(pitch*7);s=x+7.25
            wave=(s/pitch)%1
            rise=max(0,min(1,(wave-.615)/.088,(.930-wave)/.086))
            body=math.sin(math.pi*min(1,max(0,t)))**2
            settle=-.020*weather*body*(.64+.36*math.sin(phase+within*5))*(.52+.48*math.cos(t*math.tau*1.5))
            edge=sum(a*math.exp(-((within-p)/radius)**2) for p,a,radius in features)
            edgefall=(t**8)*(curl*(.45+.55*math.sin(phase+within*4.7))+edge)
            if newer:edgefall*=.45
            injure=sum(.33*math.exp(-((within-p)/r)**2) for p,a,r in features)
            ribheight=(.028 if newer else .032)*(1-injure*t**5)
            overlap=.0042*max(0,1-abs(x-start)/.075)
            return 2.951-.101*((t-.5)*3.60)+rise*ribheight+settle+edgefall+overlap
        def loc(x,t):
            pos=(x-start)/(7*pitch);edge_dist=.045+ee+.012*math.sin(phase+pos*4.8)
            for p,a,r in features:edge_dist+=a*.67*math.exp(-((pos-p)/r)**2)
            out=-1.8-high+(3.6+high+edge_dist)*t
            return (x,cy+sign*out,Z(x,t))
        xs=[start]
        for k in range(7):
            xs.extend(start+(k+f)*pitch for f in (.612,.702,.844,.934,1))
        if panel<12:xs.append(stop+.045)
        ts=[0,.043,.11,.25,.40,.50,.61,.76,.88,.956,1.]
        def uv(p):return ((p[0]+7.25)/14.5,.5-(p[1]-cy)*sign/3.6)
        for x0,x1 in zip(xs,xs[1:]):
            for t0,t1 in zip(ts,ts[1:]):
                top=[loc(x0,t0),loc(x1,t0),loc(x1,t1),loc(x0,t1)]
                if sign<0:top.reverse()
                b.face(top,topname,[uv(p) for p in top])
                lower=[(x,y,z-.0021) for x,y,z in reversed(top)]
                b.face(lower,'小区设施 · 掉漆旧钢',[(x*.77,y*.42) for x,y,z in lower])
            for t in (0,1):
                a=loc(x0,t);d=loc(x1,t)
                b.face([a,d,(d[0],d[1],d[2]-.0021),(a[0],a[1],a[2]-.0021)],'小区设施 · 掉漆旧钢')
        # Each sheet fastens at the supported crests. Historical repairs have a few wider washers.
        for j in ((1,4,6) if newer else (1,4)):
            x=start+(j+.782)*pitch
            for t in (.053,.49,.94):
                xx,y,z=loc(x,t)
                rr=.0155 if rng.random()<.83 else .022
                bolt.tube([(xx,y,z+.0003),(xx,y,z+.0045)],rr,'车棚 · 老化垫圈',12)
                bolt.tube([(xx,y,z+.0045),(xx,y,z+.014)],.0093,'车棚 · 钝锌螺帽',6)
        ob=b.build(('南' if sign<0 else '北')+f'棚分片 {panel+1:02d} · '+('补换压型板' if newer else '风化旧板'),c);ob.parent=o.parent
    tmp=bolt.build('压型板紧固件',c);boltold.data=tmp.data;bpy.data.objects.remove(tmp,do_unlink=True)
