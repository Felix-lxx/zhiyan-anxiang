"""Record the as-built footprints and embedded asphalt base in the accepted scene."""
import json
import tempfile
from pathlib import Path
import bpy
from mathutils import Vector

cache=Path(tempfile.gettempdir())/'zhiyan-aged-surfaces'
cache.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
assets={}
for key,material in [('street','沥青 · 补丁与裂纹'),('walk','旧水泥方砖')]:
    m=bpy.data.materials[material]
    bs=m.node_tree.nodes.get('Principled BSDF')
    image=bs.inputs['Base Color'].links[0].from_node.image
    (cache/(key+'-original.jpg')).write_bytes(image.packed_file.data)
    obj=scene.objects['小区道路与消防车道' if key=='street' else '人行道及楼门铺装']
    assets[key]=[[tuple((obj.matrix_world@obj.data.vertices[k].co).xy) for k in f.vertices] for f in obj.data.polygons]
assets['drain']=[(o.matrix_world.translation.x,o.matrix_world.translation.y) for o in scene.objects if o.name.startswith(('雨水篦子 ','铸铁检查井盖 '))]
def bounds(ob,owner):
    to_owner=owner.matrix_world.inverted()@ob.matrix_world
    pts=[to_owner@v.co for v in ob.data.vertices]
    return [[op(q[k] for q in pts) for k in range(3)] for op in (min,max)]
footprints={}
for ob in scene.objects:
    if ob.type!='MESH' or not ob.name.startswith('Paved perimeter'):continue
    root=ob.parent
    if not root.name.startswith(('01_','02_','04_','05_')):continue
    siblings=list(root.children_recursive)
    walls=[bounds(w,root) for w in siblings if w.name.startswith('Masonry with openings')]
    wall=[[op(pts[j][k] for pts in walls) for k in range(2)] for j,op in enumerate((min,max))]
    doors=sorted([obj.location.x for obj in siblings if '门厅与入户楼梯' in obj.name])
    piers=next(obj for obj in siblings if obj.name.startswith('Entrance pier'))
    a,b=bounds(piers,root)
    xs=sorted(set(round(v.co.x,5) for v in piers.data.vertices))
    posts=[((x+y)/2,(a[1]+b[1])/2) for x,y in zip(xs[::2],xs[1::2])]
    step=next(obj for obj in siblings if obj.name.startswith('Entrance steps'))
    step_min,step_max=bounds(step,root)
    pipes=[]
    for obj in siblings:
        if not obj.name.startswith('Downpipes'):continue
        xlist=sorted(set(round(v.co.x,3) for v in obj.data.vertices if v.co.z<1))
        tubes=[]
        for x in xlist:
            if not tubes or x-tubes[-1][-1]>.125:tubes.append([])
            tubes[-1].append(x)
        pipes.extend([(row[0]+row[-1])/2 for row in tubes])
    info={'extents':bounds(ob,root),'wall':wall,'doors':doors,'posts':posts,'step':step_min[1],'pipes':pipes}
    footprints[root.name[:2]]=info
    print(root.name,info)
assets['houses']=footprints
(cache/'ground-plan.json').write_text(json.dumps(assets),'utf8')
