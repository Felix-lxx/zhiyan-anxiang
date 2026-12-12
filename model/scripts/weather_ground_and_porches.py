"""Replace the plain aprons and stone on the original five porches; keep every doorway and door height."""
import bpy,bmesh,random,math,json
from mathutils import Vector
from courtyard_fixture_repair import maps
from courtyard_mesh import Batch

def bounds(pts):
    return [Vector([fn(p[i] for p in pts) for i in range(3)]) for fn in (min,max)]

def bevel(o,d):
    bm=bmesh.new();bm.from_mesh(o.data)
    edges=[e for e in bm.edges if e.is_manifold and e.calc_face_angle(0)>.66]
    if edges:
        bmesh.ops.bevel(bm,geom=edges,offset=d,segments=2,affect='EDGES',profile=.58,clamp_overlap=True)
    bm.normal_update();bm.to_mesh(o.data);bm.free();o.data.update()

def worn_stairs(o,doors,top,edge,rng):
    b=Batch();me=o.data
    for i in range(0,len(me.polygons),6):
        vs=[me.vertices[v].co for j in range(i,i+6) for v in me.polygons[j].vertices]
        a,c=bounds(vs)
        assert c.x-a.x>1.9 and .10<c.y-a.y<.26,(o.name,tuple(a),tuple(c))
        u0=rng.uniform(.29,.64);v0=rng.uniform(.17,.89)
        width=c.x-a.x
        chips=[(rng.uniform(.09,.91),rng.uniform(.005,.024),rng.uniform(.003,.014)) for _ in range(rng.randrange(3,9))]
        prev=None
        for j in range(121):
            s=j/120;x=a.x+width*s
            wear=.005*math.exp(-((s-.5)/.18)**2)
            nick=sum(h*math.exp(-((s-u)/r)**2) for u,r,h in chips)*rng.uniform(.72,1.16)
            nose=.004+rng.uniform(0,.002)+wear+nick
            y=a.y;z=c.z
            profile=[(x,y,a.z),(x,y,z-nose),(x,y+.37*nose,z-.30*nose),(x,y+nose,z),(x,c.y,z),(x,c.y,a.z)]
            def coat(pt):
                return (.5+(pt[0]-(a.x+c.x)*.5)/6.4+u0*.075-.034,v0+(pt[1]-y)/3.4)
            def rise(pt):
                return (u0+(pt[0]-a.x)/7.45,.03+.865*(pt[2]-a.z)/(c.z-a.z))
            if prev is not None:
                for k in range(6):
                    ix=(k+1)%6;pts=[prev[k],profile[k],profile[ix],prev[ix]]
                    fn=coat if k in (2,3,5) else rise
                    b.face(pts,top.name if fn==coat else edge.name,[fn(v) for v in pts])
            if j in (0,120):
                pts=profile if j==0 else profile[::-1]
                b.face(pts,edge.name,[(u0+(p[1]-y)/7.45,rise(p)[1]) for p in pts])
            prev=profile
    obj=b.build('踏步施工轮廓',o.users_collection[0])
    o.data=obj.data
    bpy.data.objects.remove(obj,do_unlink=True)
    o.data.name=o.name+' · 磨圆与剥角'
    bm=bmesh.new();bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000025)
    bm.normal_update();bm.to_mesh(o.data);bm.free();o.data.update()
    o['磨损踏步数']=3*len(doors)

def curb(o,side,top,rng):
    me=o.data
    me.materials.clear()
    me.materials.append(side);me.materials.append(top)
    uv=me.uv_layers.active or me.uv_layers.new()
    for i in range(0,len(me.polygons),5):
        up=me.polygons[i];assert up.normal.z>.98
        u=rng.uniform(.02,.82);v=rng.uniform(.065,.88)
        pts=[me.vertices[k].co for k in up.vertices]
        t=max((q-p for p,q in zip(pts,pts[1:]+pts[:1])),key=lambda d:d.length).normalized()
        n=Vector((-t.y,t.x,0));org=up.center
        for j in range(5):
            f=me.polygons[i+j];f.material_index=int(j==0)
            for li in f.loop_indices:
                pt=me.vertices[me.loops[li].vertex_index].co;delta=pt-org
                dist=delta.dot(t);offset=delta.dot(n)
                if j==0:coord=(u+dist/6.4,v+offset/3.4)
                else:coord=(u+(dist+offset)/7.45,.048+.916*pt.z/org.z)
                uv.data[li].uv=coord
    me.update()
    o['有独立磨损的路缘石段']=len(me.polygons)//5

def weather_ground(scene,cache):
    plan=json.loads((cache/'ground-plan.json').read_text('utf8'))['houses']
    rng=random.Random(9151)
    pier=maps(cache,'court-column','楼门 · 柱脚返碱与滴流','898576')
    trim=maps(cache,'court-fascia','楼门 · 雨棚旧抹灰与渗水线','80796c')
    toe=maps(cache,'court-curb','路缘与踢面 · 起砂水泥','7b746a')
    paving=maps(cache,'court-landing','门廊 · 踏步露砂与通行磨面','807769')
    curb(scene.objects['拼缝水泥路缘与种植池收边'],toe,paving,rng)
    deck={k:maps(cache,'court-apron-'+k,'住宅散水 · '+k+'号楼浇筑缝与落水印','888174') for k in plan}
    count=0
    for o in list(scene.objects):
        if o.type!='MESH' or o.parent is None or o.parent.name[:2] not in plan:continue
        name=o.name.split('.')[0]
        if name not in ['Entrance pier','Entrance roof','Entrance drip edge','Entrance steps','Entrance landing','Paved perimeter']:continue
        key=o.parent.name[:2];info=plan[key];doors=info['doors']
        cap=deck[key];me=o.data
        if name=='Entrance steps':
            worn_stairs(o,doors,paving,toe,rng);count+=len(doors);continue
        if name=='Paved perimeter':
            a,c=map(Vector,info['extents'])
            uv=me.uv_layers.active or me.uv_layers.new()
            me.materials.clear();me.materials.append(cap);me.materials.append(toe)
            for f in me.polygons:
                f.material_index=0 if abs(f.normal.z)>.5 else 1
                for li in f.loop_indices:
                    q=me.vertices[me.loops[li].vertex_index].co
                    uv.data[li].uv=((q.x-a.x)/(c.x-a.x),(q.y-a.y)/(c.y-a.y)) if not f.material_index else ((q.x+q.y)/7.45,.02+.95*(q.z-a.z)/(c.z-a.z))
            me.update();continue
        a,c=bounds([v.co for v in me.vertices]);me.materials.clear()
        uv=me.uv_layers.active or me.uv_layers.new()
        xoffset={u:rng.uniform(.245,.717) for u in doors}
        if name.startswith('Entrance roof') or name.startswith('Entrance drip'):
            xoffset={u:.5+.16*math.sin(u+int(key)) for u in doors}
        for f in me.polygons:
            h=abs(f.normal.z)>.62;u=min(doors,key=lambda x:abs(f.center.x-x));side=abs(f.normal.x)>.5
            if name=='Entrance pier':material=pier
            elif name=='Entrance landing':material=paving if h else toe
            else:material=paving if h and f.normal.z>0 else trim
            if me.materials.find(material.name)<0:me.materials.append(material)
            f.material_index=me.materials.find(material.name)
            for li in f.loop_indices:
                q=me.vertices[me.loops[li].vertex_index].co
                k=(q.z-a.z)/(c.z-a.z)
                dx=q.x-u;dy=q.y-a.y
                if h:
                    co=(.5+dx/6.4,.06+.87*dy/max(.04,c.y-a.y))
                elif name=='Entrance pier':
                    co=(xoffset[u]+(dx+dy)/5.8,.003+.985*k)
                elif name=='Entrance landing':
                    co=(xoffset[u]+(dx+dy)/7.45,.025+.942*k)
                else:
                    s=.698+.294*k if name.startswith('Entrance drip') else .011+.687*k
                    co=(xoffset[u]+(dy if side else dx)/8.2,s)
                uv.data[li].uv=co
        me.update()
        bevel(o,.008 if name=='Entrance pier' else (.004 if name=='Entrance drip edge' else .006))
    assert count==5
    print('Updated four aprons, five entrances, curb segments and tread nosings.',flush=True)
