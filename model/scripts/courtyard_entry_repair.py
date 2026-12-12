"""Replace photo-backed entrance recesses with open steel doors and short stair halls."""
import math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from courtyard_mesh import Batch,mat,M
def entrances(scene,cache):
    plaster='门厅 · 泛黄灰泥'; dado='门厅 · 旧灰绿墙裙'; floor='门厅 · 水磨石'
    panel='单元门 · 灰绿旧漆'; frame='单元门 · 墨绿门框'; rubber='单元门 · 密封胶条'
    mat(plaster,'bcb8a6',.93);mat(dado,'889080',.89)
    mat(floor,'938f7f',.83,0,cache/'coping.jpg',cache/'coping-n.jpg',cache/'coping-r.jpg')
    mat(panel,'687467',.57,.19);mat(frame,'424f49',.64,.24);mat(rubber,'413e35',.84)
    mat('单元门 · 细磨砂玻璃','8d9c96',.36,.05)
    bs=M['单元门 · 细磨砂玻璃'].node_tree.nodes.get('Principled BSDF')
    bs.inputs['Transmission Weight'].default_value=.27;bs.inputs['Alpha'].default_value=.79
    handle='门厅 · 旧拉手';mat(handle,'9b9a8d',.40,.68)
    bulb=mat('门厅 · 乳白罩','d5c5a4',.48)
    bs=bulb.node_tree.nodes.get('Principled BSDF');bs.inputs['Emission Color'].default_value=(.83,.65,.40,1);bs.inputs['Emission Strength'].default_value=.75
    from courtyard_entry_joinery import finishes
    finishes(cache)
    from courtyard_reference_door import install_materials,assemble
    install_materials(cache)
    floor='门厅 · 磨石踏步'
    frame='单元门 · 钢框'
    homes=[o for o in scene.objects if o.type=='EMPTY' and o.name.startswith(('01_','02_','04_','05_'))]
    count=0
    for owner in homes:
        rel=owner.matrix_world.inverted()
        door=next(o for o in owner.children_recursive if o.name.startswith('Entry door'))
        coll=door.users_collection[0]
        coords=np.array([tuple(rel@door.matrix_world@v.co) for v in door.data.vertices])
        xs=sorted(set(coords[:,0]));groups=[[]]
        for x in xs:
            if groups[-1] and x-groups[-1][-1]>4:groups.append([])
            groups[-1].append(x)
        wall_y=coords[:,1].min();zbase=coords[:,2].min();H=coords[:,2].max()-zbase
        bpy.data.objects.remove(door,do_unlink=True)
        for o in owner.children_recursive:
            if o.type!='MESH' or not o.name.startswith(('Entrance steps','Entrance drip edge','Entrance landing','Entrance roof','Entrance pier')):continue
            # Replace projection-mapped shadows on the piers, treads and roof with unlit mineral textures.
            if o.data.users>1:o.data=o.data.copy()
            for j in range(len(o.data.materials)):o.data.materials[j]=M[floor]
            uv=o.data.uv_layers.active
            for p in o.data.polygons:
                inds=[k for k in range(3) if k!=max(range(3),key=lambda k:abs(p.normal[k]))]
                for k in p.loop_indices:
                    v=o.data.vertices[o.data.loops[k].vertex_index].co
                    uv.data[k].uv=(v[inds[0]]*.79+.08,v[inds[1]]*.79+.23)
        for group in groups:
            count+=1;xl,xr=min(group),max(group);W=xr-xl;xc=(xr+xl)/2;z=zbase
            jamb=Batch();leaf=Batch();inside=Batch()
            hinge,jy,active=assemble(jamb,leaf,inside,cache,W,H,count)
            for batch,name,loc,ang in [(jamb,'门框、亮窗与对讲机',(xc,wall_y,z),0),(inside,'门厅与入户楼梯',(xc,wall_y,z),0),(leaf,'开启钢门',(xc+hinge,wall_y+jy,z),math.radians((56,68,49,62,54)[count-1]))]:
                o=batch.build(f'单元入口 {count} · '+name,coll);o.parent=owner;o.location=loc;o.rotation_euler.z=ang
                o['单元入口']=count
            # A modest practical fixture makes the inside of the real recess legible in daytime.
            l=bpy.data.lights.new('楼梯间壁灯漫射','AREA');l.energy=11;l.color=(1,.92,.80);l.shape='RECTANGLE';l.size=.46;l.size_y=.20;l.specular_factor=0
            o=bpy.data.objects.new(f'单元入口 {count} · 顶灯',l);bpy.data.collections['展示相机与日光'].objects.link(o)
            o.location=owner.matrix_world@Vector((xc+.08,wall_y+4.21,z+2.27))
            aim=(owner.matrix_world.to_3x3()@Vector((-.32,-.38,-1.0))).normalized()
            o.rotation_euler=aim.to_track_quat('-Z','Y').to_euler()
            # A large courtyard bounce softens the deep porch shade without a bright reflection on the door.
            fill=bpy.data.lights.new('廊下漫反射补光','AREA');fill.shape='DISK';fill.size=3.2;fill.specular_factor=0;fill.energy=63;fill.color=(.93,.96,1)
            light=bpy.data.objects.new(f'单元入口 {count} · 廊下天光',fill);bpy.data.collections['展示相机与日光'].objects.link(light)
            light.visible_glossy=False;light.visible_transmission=False
            light.location=owner.matrix_world@Vector((xc-.68,wall_y-2.86,z+2.5))
            light.rotation_euler=(owner.matrix_world.to_3x3()@Vector((.17,1,-.35))).to_track_quat('-Z','Y').to_euler()
            bpy.context.view_layer.update()
            # Test the opening beyond the latch edge through the lower hall, including the existing building shell.
            check=(owner.matrix_world@Vector((xc+hinge+active*.91,wall_y-.12,z+1.43)),(owner.matrix_world.to_3x3()@Vector((0,1,0))).normalized())
            hit,pt,_,_,who,_=scene.ray_cast(bpy.context.evaluated_depsgraph_get(),*check,distance=2.05)
            assert not hit,(owner.name,count,who.name if who else None,pt[:])
            entry_leaf=scene.objects[f'单元入口 {count} · 开启钢门']
            entry_leaf['开启角度说明']='关闭时为 0，绕自身局部 Z 轴可向门厅打开至约 78 度'
            entry_leaf.rotation_euler.z=0
    assert count==5
