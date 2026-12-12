"""Read-only Blender audit at the selected frame. All tests use world metres.
Run: blender -b file.blend --python-exit-code 1 -P gapcheck.py
BVH overlap flags surface contacts to inspect, including tangency. Internal
connections within a single prop, e.g. handle to pot, are excluded by design.
"""
from functools import lru_cache
from itertools import combinations, product
from mathutils.bvhtree import BVHTree
import bpy

scene=bpy.context.scene
dg=bpy.context.evaluated_depsgraph_get()
objects=list(scene.objects)
missing=[]
def parts(items):
    return [a for a in items if a.type=='MESH' and len(a.data.polygons)]
def subtree(label):
    a=scene.objects.get(label)
    if not a:
        missing.append(label)
        return []
    return parts([a,*a.children_recursive])
def stems(items,*names):
    return parts(a for a in items if a.name.split('.')[0] in names)
@lru_cache(None)
def points(a):
    evaluated=a.evaluated_get(dg)
    mat=evaluated.matrix_world.copy()
    return [mat@v.co for v in evaluated.data.vertices]
@lru_cache(None)
def bounds(a):
    return tuple((min(axis),max(axis)) for axis in zip(*points(a)))
@lru_cache(None)
def tree(a):
    d=a.evaluated_get(dg).data
    d.calc_loop_triangles()
    return BVHTree.FromPolygons(points(a),[tuple(t.vertices) for t in d.loop_triangles],all_triangles=True)
def owner(a):
    return f'{a.parent.name if a.parent else ""}/{a.name}'
def contacts(one,two):
    for a,b in product(one,two):
        if a==b:continue
        if any(max(x,l)>min(y,h) for (x,y),(l,h) in zip(bounds(a),bounds(b))):continue
        hit=tree(a).overlap(tree(b))
        if hit:yield f'{owner(a)} <> {owner(b)} ({len(hit)})'
total=0
def check(label,pairs):
    global total
    found=[];n=0
    for one,two in pairs:
        if not one or not two:missing.append(label);continue
        n+=1
        found.extend(contacts(one,two))
    if not n:missing.append(label)
    total+=len(found)
    print(f'GAP {label}: {n} group pairs, {len(found)} contacts',*found[:12],sep=' | ',flush=True)

tools=[subtree(s) for s in ('漏勺','锅铲','汤勺','小汤匙','宽铲')]
check('tools',combinations(tools,2))
if all(tools):
    spans=[(min(bounds(a)[1][0] for a in t),max(bounds(a)[1][1] for a in t)) for t in tools]
    print('GAP projected clearances along rail (mm)',[round((a[0]-b[1])*1000,2) for a,b in zip(spans,spans[1:])])
pots=[subtree(s) for s in ('备用锅','双耳铁锅','水壶','电饭锅')]
check('cookware',combinations(pots,2))
check('tools x cookware',product(tools,pots))
bottles=[subtree(s+'瓶') for s in ('陈醋','生抽','菜籽油','黄酒','辣酱','味精','胡椒')]
check('bottles',combinations(bottles,2))
check('bottles x cookware',product(bottles,pots))
towels=[subtree(s) for s in ('灶下棉巾','洗碗巾')]
fixtures=stems(objects,'水槽台面','金属包边板','搁杆','承灶板','冲压外壳','弯把','门扇','屉面','旋钮','拨片','垫片')
check('towels x counter',[(t,fixtures) for t in towels])
bag=subtree('菜袋')
skin=stems(bag,'袋身')
produce=[a for a in bag if a.name.startswith(('青椒','甜椒','土豆','白蒜')) or (a.active_material and 'produce' in a.active_material.name)]
if not produce:
    produce=[a for a in bag if a!=skin[0] and not a.name.startswith(('麻花','挂钉','提手','封口','袋口','扭结','接缝','包边'))] if skin else []
print('GAP bag test bodies', [a.name for a in produce][:20])
produce_groups=[parts(a.children_recursive) for a in scene.objects if a.type=='EMPTY' and a.name.startswith(('青椒梗','甜椒梗','土豆梗','白蒜梗'))]
if produce_groups:
    produce=[a for g in produce_groups for a in g]
    check('produce group pairs',combinations(produce_groups,2))
if len(skin)==1:
    shell=tree(skin[0])
    from mathutils import Vector
    # A single nearest normal has an ambiguous sign at a sharp crease; cast three distinct rays.
    dirs=[Vector(q).normalized() for q in [(0.289,0.072,1),(-.654,.74,-.381),(.483,-.815,-.212)]]
    def inside(p,dir0):
        origin=p
        crossings=0
        for _ in range(64):
            hit=shell.ray_cast(origin,dir0,.65)[0]
            if hit is None:return crossings%2
            crossings+=1
            origin=hit+dir0*.000002
        return -1
    fails=0;cnt=0
    for a in produce:
        outside=[q for q in points(a) if sum(inside(q,d) for d in dirs)<2]
        cnt+=len(points(a));fails+=len(outside)
        if outside:print('GAP outside film',owner(a),len(outside),'verts',tuple(outside[0]))
    print('GAP film inside',cnt-fails,'of',cnt,'outside',fails)
check('bag x produce',[(skin,produce)])
check('bag x stool',[(skin,stems(objects,'凳面','凳脚','横撑'))])
print(f'GAP total object pairs touching: {total}. Missing inputs: {sorted(set(missing))}',flush=True)

# Check rail attachments and actual camera screen-space silhouettes.
rail=scene.objects['挂钩']
hooks=stems(rail.children,'钢挂钩')
bar=stems(rail.children,'圆形挂杆')
outlet=stems(objects,'插座','插头','软线')
wall=subtree('手贴釉砖')+stems(objects,'灶墙底灰')
check('tools x wall',[(t,wall) for t in tools])
check('tools x sockets',[(t,outlet) for t in tools])
check('tools x hooks',[(t,hooks) for t in tools])
check('hooks x bar',[(hooks,bar)])
import numpy as np
for ci in [1,2,5,14,15]:
    cc=next(a for a in scene.objects if a.type=='CAMERA' and a.name.startswith('%02d '%ci))
    projection=np.array(cc.calc_matrix_camera(dg,x=1440,y=1080)@cc.matrix_world.inverted())
    def span(group):
        p=np.array([tuple(pt)+(1.,) for obj in group for pt in points(obj)])@projection.T
        x=720*(1+p[:,0]/p[:,3])
        return [round(float(min(x)),2),round(float(max(x)),2)]
    spans=[span(t) for t in tools]
    print('VIEW 1440px',ci,spans,'min horizontal gaps',[round(b[0]-a[1],1) for a,b in zip(spans,spans[1:])])
