"""Seat all courtyard lamp flanges on one contiguous paving surface and move their lights with them."""
import math
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def seat_lamps(scene):
    def surface(name):
        o=scene.objects[name]
        return BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],
                                    [tuple(f.vertices) for f in o.data.polygons])
    paving=surface('人行道及楼门铺装')
    curb=surface('拼缝水泥路缘与种植池收边')
    road=surface('小区道路与消防车道');soil=surface('草地及外围绿化')
    lamps=sorted((o for o in scene.objects if o.name.startswith('弯臂庭院路灯 ')),key=lambda o:o.name)
    assert len(lamps)==12
    for o in lamps:
        old=o.location.copy()
        rot=o.matrix_world.to_quaternion()
        corners=[rot@Vector((x,y,0)) for x in (-.183,-.092,0,.092,.183) for y in (-.183,-.092,0,.092,.183)]
        def ht(tree,x,y):
            hit=tree.ray_cast((x,y,.68),(0,0,-1),1)[0]
            return hit.z if hit is not None else None
        def trial(x,y):
            zs=[]
            for p in corners:
                u,v=x+p.x,y+p.y
                z=ht(paving,u,v)
                kerb=ht(curb,u,v)
                if z is None or kerb is not None and kerb>z+.001:return None
                zs.append(z)
            return zs if max(zs)-min(zs)<.001 else None
        initial=[]
        for p in corners:
            xx,yy=old.x+p.x,old.y+p.y
            surfaces=[v for t in (paving,curb,road,soil) if (v:=ht(t,xx,yy)) is not None]
            if surfaces:initial.append(old.z-max(surfaces))
        found=None
        for ring in range(60):
            d=ring*.045
            for j in range(1 if ring==0 else 48):
                a=j*math.tau/48
                xx,yy=old.x+d*math.cos(a),old.y+d*math.sin(a)
                heights=trial(xx,yy)
                if heights is not None:
                    found=Vector((xx,yy,min(heights)-.00045));break
            if found is not None:break
        assert found is not None,o.name
        delta=found-old;o.location=found
        emitter=scene.objects.get('路灯暖光 '+str(int(o.name.split()[-1])))
        if emitter:emitter.location+=delta
        o['底座复核点数']=len(corners)
        o['原底座最大离地米']=round(max(initial),4) if initial else 0.0
        o['底座移位米']=round(delta.xy.length,3)
        final=trial(found.x,found.y)
        assert final is not None and max(abs(z-found.z) for z in final)<.001
        print('LAMP',o.name,round(max(initial or [0]),4),round(delta.xy.length,3),round(found.z,5),flush=True)
