"""Repair the coping cross-sections, and keep rooted vegetation clear of both faces."""
import math,random
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from courtyard_mesh import Batch,mat,M

def wall_objects(scene):
    return [o for o in scene.objects if o.name.startswith('分段院墙 ') or o.name=='菜园与停车区之间的旧墙']

def repair_caps(scene,cache):
    render='院墙 · 风化抹灰和露砖';cap='院墙 · 风蚀水泥帽石';fract='院墙 · 碎砂浆断面'
    mat(cap,'999380',.86,0,cache/'coping.jpg',cache/'coping-n.jpg',cache/'coping-r.jpg')
    mat(fract,'a29b85',.96,0,cache/'coping.jpg',cache/'coping-n.jpg')
    mat('院墙 · 断口旧砖','8d6854',.94)
    for idx,o in enumerate(sorted(wall_objects(scene),key=lambda q:q.name)):
        b=Batch();rng=random.Random(784+29*idx);label=o.name
        garden=label.startswith('菜园');h=1.86 if garden else 1.83 if 'x1' in label else 1.65
        length=max(v.co.x for v in o.data.vertices)-.1455
        count=7 if garden else round(length/3.65);width=length/count
        name=next((v for k,v in [('x1 111','边角剥落'),('y1 282','砂浆及砖面崩损'),('菜园','前唇缺片')] if k in label),'')
        damaged={'边角剥落':3,'砂浆及砖面崩损':12,'前唇缺片':3}.get(name,-1)
        sign=1 if 'y1' in label else -1 if 'x1' in label else 1
        def stone(pts,material=cap):
            n=(Vector(pts[1])-Vector(pts[0])).cross(Vector(pts[2])-Vector(pts[0]))
            if abs(n.z)>.45*n.length:uv=[(x/1.54+idx*.234,y/1.11+.39) for x,y,z in pts]
            else:uv=[((x+.57*y)/1.54+.243*idx,z/1.11) for x,y,z in pts]
            b.face(pts,material,uv)
        def skin(pts,off):
            b.face(pts,render,[((x+.73*y+off)/24,z/2.10) for x,y,z in pts])
        for j in range(count+1):
            u=j*width;off=rng.uniform(0,24)
            for s in (-1,1):
                v=.151*s
                face=[(u-.115,v,0),(u+.115,v,0),(u+.115,v,h+.071),(u-.115,v,h+.071)]
                skin(face if s<0 else face[::-1],off+s*5)
                face=[(u+.115*s,-.151,0),(u+.115*s,.151,0),(u+.115*s,.151,h+.071),(u+.115*s,-.151,h+.071)]
                skin(face if s>0 else face[::-1],off+.44)
            previous=None
            for zz,dx,dy in [(h+.071,.126,.162),(h+.078,.138,.174),(h+.125,.136,.172),(h+.131,.129,.166)]:
                ring=[(u+dx*s,dy*t,zz) for s,t in [(-1,-1),(1,-1),(1,1),(-1,1)]]
                if previous:
                    for k in range(4):stone([previous[k],previous[(k+1)%4],ring[(k+1)%4],ring[k]])
                else:stone(ring[::-1])
                previous=ring
            stone(previous)
        for j in range(count):
            left=j*width+.115;right=(j+1)*width-.115;L=right-left;H=h+rng.uniform(-.010,.009)
            phase=rng.uniform(-math.pi,math.pi);off=rng.uniform(0,23.8)
            center=left+L*({'前唇缺片':.36,'边角剥落':.67,'砂浆及砖面崩损':.54}.get(name,.56))
            sample=[]
            if j==damaged:
                if name=='砂浆及砖面崩损':sample=[(-.206,0),(-.154,.36),(-.123,.45),(-.077,.83),(-.026,.79),(.023,1),(.078,.87),(.095,.50),(.151,.36),(.176,0)]
                elif name=='边角剥落':sample=[(-.111,0),(-.083,.34),(-.055,.32),(-.028,.85),(.016,1),(.059,.62),(.092,0)]
                else:sample=[(-.073,0),(-.054,.38),(-.007,1),(.025,.88),(.046,.32),(.068,0)]
            def damage(x):return float(np.interp(x-center,[p[0] for p in sample],[p[1] for p in sample],left=0,right=0)) if sample else 0.
            def top(x):return H+.003*math.sin(x*1.04+phase)
            def profile(x,t):
                d=damage(x);exposed=(1+t*sign)/2
                deep=.106*d*(.81+.19*exposed) if name=='砂浆及砖面崩损' else 0.
                return top(x)-deep
            points=sorted(set([left,right]+[center+x for x,_ in sample]))
            for a,c in zip(points,points[1:]):
                for s in (-1,1):
                    pts=[(a,s*.104,0),(c,s*.104,0),(c,s*.104,profile(c,s)),(a,s*.104,profile(a,s))]
                    skin(pts if s<0 else pts[::-1],off+(s>0)*10.41)
                pts=[(a,-.104,profile(a,-1)),(c,-.104,profile(c,-1)),(c,.104,profile(c,1)),(a,.104,profile(a,1))]
                stone(pts,'院墙 · 断口旧砖' if name=='砂浆及砖面崩损' and damage((a+c)*.5)>.62 else fract)
            # The coping is cast in lengths. Its underside, bevel and crossfall are modelled without a painted shadow band.
            seams=[left,left+L*rng.uniform(.31,.43),left+L*rng.uniform(.65,.76),right]
            for k,(a,c) in enumerate(zip(seams,seams[1:])):
                a+=.0013 if k else 0;c-=.0013 if k<2 else 0
                stations=sorted(set([a,c]+[a+(c-a)*i/5 for i in range(1,5)]+[center+u for u,_ in sample if a<center+u<c]))
                previous=None
                for x in stations:
                    d=damage(x);deep=name=='砂浆及砖面崩损';side=lambda s:(1+s*sign)/2
                    def section(s):
                        # A spall removes substantially more from the exposed arris than the opposite face.
                        dz=(.055+.078*side(s))*d if deep else (.059 if name=='边角剥落' else .029)*d*side(s)
                        projection=.017+.006*math.sin(x*1.87+phase+s)+.003*math.sin(x*.61+idx)
                        v=s*(.104+projection-(.040 if deep else .038)*d*side(s))
                        base=profile(x,s);height=.059+.0028*math.sin(x*.74+phase)+.002*s
                        crown=max(base+.004,top(x)+height-dz)
                        return [(x,v-s*.006,base+.0006),(x,v,base+.005),(x,v,crown-.003),(x,v-s*.005,crown)]
                    neg,pos=section(-1),section(1)
                    mid=(x,0,max(profile(x,0)+.004,top(x)+.062-(.137 if deep else .014)*d))
                    ring=[*neg,mid,*pos[::-1]]
                    if previous is None:stone(ring[::-1])
                    else:
                        for pi in range(len(ring)):
                            ni=(pi+1)%len(ring);inside=d+damage(prev_x)>.38
                            if deep and damage((x+prev_x)/2)>.64:material=fract
                            elif inside and (pi in ((0,1,2,3) if sign<0 else (4,5,6,7))):material=fract
                            else:material=cap
                            stone([previous[pi],ring[pi],ring[ni],previous[ni]],material)
                    previous=ring;prev_x=x
                stone(previous)
        old=o.data;tmp=b.build(label+'新帽石',o.users_collection[0]);o.data=tmp.data
        bpy.data.objects.remove(tmp,do_unlink=True)
        o['真实压顶缺口数']=int(bool(name))
        if name:
            o['缺口类型']=name
            o['缺口局部位置']=float(damaged*width+.115+(width-.23)*{'前唇缺片':.36,'边角剥落':.67,'砂浆及砖面崩损':.54}[name])
        else:o['缺口类型']='完整'
    bpy.context.view_layer.update()

def wall_plant_clearance(scene):
    wallset=wall_objects(scene)
    def bounds(o):
        pts=np.array([tuple(o.matrix_world@Vector(p)) for p in o.bound_box])
        return pts.min(0),pts.max(0)
    def tree(o):
        return BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
    planting=[o for o in scene.objects if o.type=='MESH' and (o.name.startswith(('坡地细草 ','常绿灌木 ','花池细枝 ','补植庭院乔木 ','阔叶乔木 ','庭院乔木 ','院墙根绿篱 ','单元入口陶盆与花叶','菜畦 ·')))]
    records={w:(*bounds(w),tree(w)) for w in wallset}
    soil=tree(scene.objects['草地及外围绿化'])
    paved=tree(scene.objects['人行道及楼门铺装'])
    moved=0;removed=0
    def relevant(o):
        lo,hi=bounds(o)
        return [w for w,(a,c,_) in records.items() if np.all(hi+.085>=a) and np.all(lo-.085<=c)]
    for o in planting:
        nearby=relevant(o)
        if not nearby:continue
        groundplant=o.name.startswith(('坡地细草 ','常绿灌木 ','花池细枝 ','院墙根绿篱 '))
        if not groundplant:
            if not any(records[w][2].overlap(tree(o)) for w in nearby):continue
        # Keep the entire low crown behind the wall, including alpha-mapped shrub cards.
        start=o.location.copy();lo,hi=bounds(o);target=start.copy()
        if not groundplant:
            verts=np.array([tuple(o.matrix_world@v.co) for v in o.data.vertices])
            low=verts[verts[:,2]<max(records[w][1][2] for w in nearby)+.08]
            if len(low):lo,hi=low.min(0),low.max(0)
        for w in nearby:
            a,c,_=records[w];k=0 if c[1]-a[1]>c[0]-a[0] else 1
            if '分段院墙' in w.name or start[k]<(a[k]+c[k])*.5:
                target[k]+=min(0,a[k]-.091-hi[k])
            else:target[k]+=max(0,c[k]+.091-lo[k])
        hit=soil.ray_cast((target.x,target.y,1),(0,0,-1),2)[0]
        if hit is not None and paved.ray_cast((target.x,target.y,1),(0,0,-1),2)[0] is None:
            o.location.x=target.x;o.location.y=target.y;moved+=1
        elif groundplant:
            bpy.data.objects.remove(o,do_unlink=True);removed+=1
        else:raise ValueError(('plant needs local pruning',o.name))
    bpy.context.view_layer.update()
    for o in [o for o in scene.objects if o.type=='MESH' and o.name.startswith(('坡地细草 ','常绿灌木 ','花池细枝 ','补植庭院乔木 ','阔叶乔木 ','庭院乔木 ','院墙根绿篱 ','单元入口陶盆与花叶','菜畦 ·'))]:
        ws=relevant(o)
        if ws:
            pt=tree(o)
            for w in ws:assert not records[w][2].overlap(pt),(w.name,o.name)
    print('PLANTS clear',moved,removed,flush=True)
