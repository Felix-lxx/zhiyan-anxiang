"""Move intersecting benches with their paving strips; check the entire seat and backrest."""
import math,bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from courtyard_fixture_repair import surface_tree
def reseat_benches(s):
    benches=sorted((o for o in s.objects if o.name.startswith('木条长椅 ')),key=lambda o:o.name)
    pad=s.objects['长椅下铺装条'];towalk=surface_tree(s.objects['人行道及楼门铺装']);soil=surface_tree(s.objects['草地及外围绿化'])
    kerb=surface_tree(s.objects['拼缝水泥路缘与种植池收边'])
    def bbox(o):
        ps=[o.matrix_world@Vector(v) for v in o.bound_box]
        return tuple(min(p[k] for p in ps) for k in range(3)),tuple(max(p[k] for p in ps) for k in range(3))
    blocks=[]
    for root in s.objects:
        if root.type!='EMPTY' or not root.name.startswith(('01_','02_','03_','04_','05_')):continue
        walls=[bbox(obj) for obj in root.children_recursive if obj.name.startswith('Masonry with openings')]
        if walls:blocks.append(([min(l[k] for l,h in walls) for k in (0,1)],[max(h[k] for l,h in walls) for k in (0,1)]))
    locations={o:o.matrix_world.translation.copy() for o in benches}
    clusters={o:[] for o in benches}
    for v in pad.data.vertices:
        p=pad.matrix_world@v.co
        o=min(benches,key=lambda o:(locations[o].xy-p.xy).length)
        clusters[o].append(v)
    parts=[]
    for p in s.objects:
        if p.type!='MESH' or p==pad or p in benches or p.name.startswith(('坡地细草 ','草地及外围','人行道及','拼缝水泥','小区道路','临街路面','场地切片','场地基座')):continue
        a,b=bbox(p)
        if b[2]>.16 and a[2]<1.22:parts.append((p,a,b))
    trees={}
    for o in benches:
        start=locations[o];a,c=bbox(o)
        vs=[o.matrix_world@v.co for v in o.data.vertices];fs=[tuple(p.vertices) for p in o.data.polygons]
        near=[(p,l,h) for p,l,h in parts if max(l[0]-c[0],l[1]-c[1],a[0]-h[0],a[1]-h[1])<13.8]
        def conflict(dx,dy):
            candidates=[p for p,l,h in near if max(l[0]-c[0]-dx,l[1]-c[1]-dy,a[0]+dx-h[0],a[1]+dy-h[1])<.08 and l[2]<c[2]+.03]
            if o.name.endswith('09'):
                # Reserve solid space from the ground up for the seat. Pots cannot sit underneath it.
                from mathutils.bvhtree import BVHTree as Tree
                gx=(a[0]+c[0])/2+dx;gy=(a[1]+c[1])/2+dy
                for pot,l,h in near:
                    if not ('陶盆' in pot.name or '盆栽' in pot.name or '两轮车' in pot.name or 'Entrance ' in pot.name):continue
                    if max(l[0]-c[0]-dx,l[1]-c[1]-dy,a[0]+dx-h[0],a[1]+dy-h[1])>.33:continue
                    if pot not in trees:trees[pot]=surface_tree(pot)
                    for xx in (a[0]+dx-.25,gx,c[0]+dx+.25):
                        for yy in (a[1]+dy-.25,gy,c[1]+dy+.25):
                            if trees[pot].ray_cast((xx,yy,1.49),(0,0,-1),1.36)[0] is not None:return True
            if not candidates:return False
            mesh=BVHTree.FromPolygons([Vector((v.x+dx,v.y+dy,v.z)) for v in vs],fs,epsilon=.040)
            for p in candidates:
                if p not in trees:trees[p]=surface_tree(p)
                if mesh.overlap(trees[p]):return True
            return False
        if not conflict(0,0):continue
        footprint={(v.co.x,v.co.y) for v in clusters[o]}
        footprint.update(((start.x,start.y),(start.x+.5,start.y),(start.x-.5,start.y)))
        for step in range(1,57):
            found=False
            for ang in range(32):
                dx=step*.23*math.cos(ang*math.tau/32);dy=step*.23*math.sin(ang*math.tau/32)
                if o.name.endswith('09') and (step*.23<3.45 or dy<.32 and abs(dx)<2.9):continue
                if any(max(l[0]-c[0]-dx,a[0]+dx-h[0],l[1]-c[1]-dy,a[1]+dy-h[1])<.30 for l,h in blocks):continue
                hits=[]
                for x,y in footprint:
                    p=(x+dx,y+dy,.85);direction=(0,0,-1)
                    if kerb.ray_cast(p,direction,1)[0] is not None:break
                    hit=towalk.ray_cast(p,direction,1)[0] or soil.ray_cast(p,direction,1)[0]
                    if hit is None:break
                    hits.append(hit.z)
                if len(hits)!=len(footprint) or max(hits)-min(hits)>.021:continue
                if any((Vector((start.x+dx,start.y+dy))-loc.xy).length<2.50 for other,loc in locations.items() if other!=o):continue
                if conflict(dx,dy):continue
                found=True;break
            if found:break
        else:raise RuntimeError(('no conflict-free bench location',o.name))
        print('BENCH',o.name,round(dx,3),round(dy,3),flush=True)
        o.location.x+=dx;o.location.y+=dy;locations[o]=o.location.copy()
        for v in clusters[o]:v.co.x+=dx;v.co.y+=dy
    pad.data.update();bpy.context.view_layer.update()
