"""Grounded mixed grasses and small deciduous shrubs for the residential verges."""
import math,random
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from courtyard_mesh import Batch,mat

def detailed_planting(root):
    scene=bpy.context.scene;plants=bpy.data.collections['11 菜畦、野花与地被']
    rng=random.Random(7789)
    for name,color in [('阴叶','405236'),('老叶','526540'),('中叶','62754a'),('阳叶','798656'),('嫩叶','82905d'),('黄尖','998a59'),('木枝','665747')]:
        mat('庭院叶 · '+name,color,.84)
    leafm=['庭院叶 · '+n for n in ('阴叶','老叶','中叶','阳叶','嫩叶','黄尖')]
    twig='庭院叶 · 木枝'
    def plant_tree(o):
        return BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
    soil=plant_tree(scene.objects['草地及外围绿化'])
    bed=plant_tree(scene.objects['岛端四处种植池'])
    covers=[plant_tree(scene.objects[n]) for n in ('人行道及楼门铺装','小区道路与消防车道','中央圆角岛 18.5 × 11.5 m','拼缝水泥路缘与种植池收边')]
    def ground(x,y):
        vals=[a.z for tr in (soil,bed) if (a:=tr.ray_cast((x,y,.67),(0,0,-1),.9)[0]) is not None]
        if not vals:return None
        z=max(vals)
        if any((a:=tr.ray_cast((x,y,.67),(0,0,-1),.9)[0]) is not None and a.z>z+.001 for tr in covers):return None
        return z
    def vec(x,y,z):return Vector((x,y,z))
    def leaf(batch,p,a,L,W,tilt,m):
        d=vec(math.cos(a)*L,math.sin(a)*L,tilt*L)
        cross=vec(-math.sin(a)*W,math.cos(a)*W,W*rng.uniform(-.16,.16))
        tip=p+d;mid=p+d*.53
        ridge=mid+vec(0,0,W*.19)
        outline=[p,p+.28*d-.74*cross,mid-cross,p+.76*d-.68*cross,tip,p+.76*d+.67*cross,mid+cross,p+.28*d+.70*cross]
        for j in range(8):batch.face([ridge,outline[j],outline[(j+1)%8]],m,smooth=True)
    def template(batch,name):
        obj=batch.build(name,plants);data=obj.data;data.use_fake_user=True
        bpy.data.objects.remove(obj,do_unlink=True);return data
    shrubs=[]
    for variant in range(5):
        b=Batch();spreading=.81 if variant%2 else 1.08
        for j in range(12+variant):
            a=j*2.39+rng.uniform(-.25,.25);R=rng.uniform(.23,.47)*spreading;H=rng.uniform(.32,.56)*(1.14 if variant%2 else .95)
            d=vec(math.cos(a),math.sin(a),0);side=vec(-d.y,d.x,0)
            start=d*rng.uniform(0,.066)
            elbow=start+d*R*.36+vec(0,0,H*.38)
            end=start+d*R+side*rng.uniform(-.07,.07)+vec(0,0,H)
            b.tube([start,elbow,end],[.019,.012,.004],twig,7)
            for k in range(6):
                frac=.36+.115*k
                fork=elbow.lerp(end,frac)
                ang=a+(k%2*2-1)*rng.uniform(.50,1.22);rad=rng.uniform(.10,.235)
                tip=fork+vec(math.cos(ang)*rad,math.sin(ang)*rad,rng.uniform(.04,.17))
                b.tube([fork,tip],[.006,.002],twig,5)
                for l in range(3):
                    pos=fork.lerp(tip,.28+.31*l)
                    theta=ang+(l%2*2-1)*.85
                    terminal=pos+vec(math.cos(theta)*.078,math.sin(theta)*.078,.06)
                    b.tube([pos,terminal],[.0028,.0012],twig,4)
                    for q in range(4):
                        pp=pos.lerp(terminal,(q+1)/4)
                        for hand in (-1,1):
                            lm=rng.choices(leafm[:5],weights=[2,6,9,4,1])[0]
                            L=rng.uniform(.037,.066)*(1.14 if variant==2 else 1)
                            leaf(b,pp,theta+hand*(.64+q*.08)+rng.uniform(-.22,.22),L,L*(.20 if variant%2==0 else .33),rng.uniform(-.33,.58),lm)
        shrubs.append(template(b,'枝叶 · 小叶灌木 '+str(variant+1)))
    scans=[m for m in bpy.data.meshes if m.name.startswith('shrub_02_')]
    def bounds(me):
        return tuple(max(v.co[k] for v in me.vertices)-min(v.co[k] for v in me.vertices) for k in range(3))
    dims={m.name:bounds(m) for m in shrubs+scans}
    hedge=[o for o in scene.objects if o.name.startswith(('常绿灌木 ','院墙根绿篱'))]
    for j,o in enumerate(hedge):
        x,y=o.location.xy;z=ground(x,y)
        if z is None:
            # Keep explicitly modelled planting beds, for which the consolidated turf has a hole.
            if abs(x)<9.3 and abs(y)<5.7:z=.148
            else:
                z=None
                for rad in (.11,.22,.34,.47):
                    for k in range(12):
                        u=x+rad*math.cos(k*math.tau/12);v=y+rad*math.sin(k*math.tau/12)
                        hit=ground(u,v)
                        if hit is not None:x=u;y=v;z=hit;break
                    if z is not None:break
            if z is None:
                bpy.data.objects.remove(o,do_unlink=True);continue
        if rng.random()<.11:
            bpy.data.objects.remove(o,do_unlink=True);continue
        old=o.dimensions.copy()
        # Mostly real branching crowns interspersed with captured, more open small shrubs.
        data=rng.choice(scans) if rng.random()<.28 else rng.choice(shrubs)
        sx,sy,sz=dims[data.name];o.data=data
        width=max(.45,min(1.38,max(old.x,old.y)))
        h=max(.34,min(.92,old.z*rng.uniform(.86,1.32)))
        o.scale=(width*rng.uniform(.78,1.05)/sx,width*rng.uniform(.52,.83)/sy,h/sz)
        o.rotation_euler.z+=rng.uniform(-.49,.49)
        o.location=(x,y,z-.023)
    # The old verge flowers and broad flat triangles are replaced at their original viable planting areas.
    samples={}
    for o in list(scene.objects):
        if not o.name.startswith(('院内草花 ','绿地开花草丛 ','墙外三角地 · 成簇的花草')):continue
        for index in range(0,len(o.data.vertices),17):
            p=o.matrix_world@o.data.vertices[index].co;key=(round(p.x/.43),round(p.y/.43))
            if key not in samples:samples[key]=(p.x,p.y)
        bpy.data.objects.remove(o,do_unlink=True)
    grasses=[]
    for j in range(12):
        b=Batch()
        for tuft in range(9+j%5):
            a=rng.random()*math.tau;r=.33*math.sqrt(rng.random()) if tuft else 0
            cx,cy=r*math.cos(a),r*math.sin(a)
            for k in range(rng.randint(11,19)):
                theta=rng.random()*math.tau
                h=rng.uniform(.048,.156)*(1.25 if j%4==0 else 1);w=rng.uniform(.0017,.0044)
                reach=rng.uniform(.27,1.06)*h
                base=vec(cx+rng.uniform(-.017,.017),cy+rng.uniform(-.017,.017),-.012)
                sw=vec(-math.sin(theta)*w,math.cos(theta)*w,0);d=vec(math.cos(theta),math.sin(theta),0)
                prev=None
                for t in (0,.27,.54,.78,1):
                    c=base+d*reach*(t**1.68)+vec(0,0,h*(t*1.24-.28*t*t))
                    half=sw*(1-.93*t*t)
                    row=(c-half,c+half)
                    if prev:
                        b.face([prev[0],prev[1],row[1],row[0]],color,smooth=True)
                    else:color=rng.choices(leafm,[3,10,15,10,4,2])[0]
                    prev=row
            if j%3==1:
                for k in range(5):
                    a=k*2.4+rng.random()*.5
                    leaf(b,vec(cx,cy,.003),a,rng.uniform(.022,.049),rng.uniform(.005,.013),rng.uniform(.14,.59),rng.choice(leafm[1:4]))
            if j%5==0 and tuft%4==0:
                top=vec(cx+.035,cy+.006,rng.uniform(.115,.207))
                b.tube([(cx,cy,-.005),top],.0013,leafm[2],4)
                for k in range(4):
                    q=top+vec(k*.002,0,k*.005);b.ell(q,(.003,.0028,.006),leafm[5],5,4)
        grasses.append(template(b,'混生细草丛 '+str(j+1)))
    n=0
    for x,y in samples.values():
        q=.46+.16*math.sin(x*.57+math.cos(y*.64))+.13*math.cos(y*.75-x*.25)
        if rng.random()>q:continue
        z=ground(x,y)
        if z is None:continue
        size=rng.uniform(.66,1.22)
        rad=.36*size
        if any(ground(x+rad*math.cos(k*math.tau/8),y+rad*math.sin(k*math.tau/8)) is None for k in range(8)):continue
        me=rng.choice(grasses);o=bpy.data.objects.new('坡地细草 '+str(n+1),me)
        plants.objects.link(o);o.parent=root;o.location=(x,y,z)
        o.rotation_euler.z=rng.random()*math.tau;o.scale=(size,size,size*rng.uniform(.80,1.11))
        n+=1
    print('PLANTING',len(hedge),n,flush=True)
