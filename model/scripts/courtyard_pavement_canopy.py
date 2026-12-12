"""Shallow pavement failures and distinct weathered sheets, fixings and cast footings."""
import bpy,math,random,json
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from courtyard_mesh import Batch,mat,M
from courtyard_fixture_repair import maps

def replace_map(m,channel,path):
    tree=m.node_tree;bs=tree.nodes.get('Principled BSDF')
    links=bs.inputs[channel].links
    n=links[0].from_node if links else None
    if channel=='Normal' and n and n.type=='NORMAL_MAP':
        n=n.inputs['Color'].links[0].from_node
    if not n or n.type!='TEX_IMAGE':
        n=tree.nodes.new('ShaderNodeTexImage')
        if channel=='Normal':
            nm=tree.nodes.new('ShaderNodeNormalMap');nm.inputs['Strength'].default_value=.34
            tree.links.new(n.outputs[0],nm.inputs['Color']);tree.links.new(nm.outputs[0],bs.inputs[channel])
        else:tree.links.new(n.outputs[0],bs.inputs[channel])
    im=bpy.data.images.load(str(path),check_existing=True);im.colorspace_settings.name='sRGB' if channel=='Base Color' else 'Non-Color';im.pack();n.image=im
    return n

def street(scene,cache):
    o=scene.objects['小区道路与消防车道'];m=o.data.materials[0]
    for slot,tail in [('Base Color',''),('Normal','-n'),('Roughness','-r')]:
        node=replace_map(m,slot,cache/('streets'+tail+'.jpg'))
        for link in list(node.inputs['Vector'].links):m.node_tree.links.remove(link)
        uv=m.node_tree.nodes.new('ShaderNodeUVMap');uv.uv_map='场地';m.node_tree.links.new(uv.outputs[0],node.inputs['Vector'])
    replace_map(M['旧水泥方砖'],'Base Color',cache/'footpath.jpg')
    for name,fn in [('路标白','white.png'),('路标黄','yellow.png')]:
        mk=M[name];node=replace_map(mk,'Base Color',cache/fn);bs=mk.node_tree.nodes.get('Principled BSDF')
        mk.node_tree.links.new(node.outputs['Alpha'],bs.inputs['Alpha'])
        mk.surface_render_method='DITHERED'
    pits={p['face']:p for p in json.loads((cache/'road.json').read_text('utf8'))['pits']}
    road=Batch()
    for i,f in enumerate(o.data.polygons):
        vs=[o.data.vertices[j].co.copy() for j in f.vertices]
        if i not in pits:road.face(vs,m.name);continue
        d=pits[i];center=Vector(d['center']);ring=[Vector(v) for v in d['outer']]
        inner=[center+(q-center)*.65 for q in ring]
        xy=[v.xy.copy() for v in vs]+ring+inner+[center];z=vs[0].z;n=len(ring)
        depth=[0.]*(3+n)+[-.0076+.0018*math.sin(j*1.3+i) for j in range(n)]+[-.0114]
        ed=[(j,(j+1)%3) for j in range(3)]
        for a in [3,3+n]:ed.extend((a+j,a+(j+1)%n) for j in range(n))
        verts,_,faces,original,_,_=delaunay_2d_cdt(xy,ed,[],0,1e-6)
        for face in faces:
            pts=[(verts[k].x,verts[k].y,z+depth[original[k][0]]) for k in face]
            if (Vector(pts[1])-Vector(pts[0])).cross(Vector(pts[2])-Vector(pts[0])).z<0:pts.reverse()
            road.face(pts,m.name)
    ob=road.build('路面细修',o.users_collection[0]);o.data=ob.data;bpy.data.objects.remove(ob,do_unlink=True);o['浅剥蚀处数']=len(pits)
    print('ROAD pits',len(pits),flush=True)

def canopy(scene,cache):
    island=scene.objects['中央圆角岛 18.5 × 11.5 m']
    slab=island.data.materials[0]
    for slot,tail in [('Base Color',''),('Normal','-n'),('Roughness','-r')]:
        replace_map(slab,slot,cache/('covered-floor'+tail+'.jpg'))
    stone=M['院墙 · 风蚀水泥帽石']
    metal=M['小区设施 · 掉漆旧钢']
    grout=mat('车棚独基 · 水泥坐浆','77746a',.95,0,cache/'coping.jpg',cache/'coping-n.jpg')
    bolt=mat('车棚独基 · 氧化锚杆','70624b',.63,.47)
    for idx,sign in enumerate((-1,1)):
        side='南' if sign<0 else '北';o=scene.objects[side+'棚 · 14.5 × 3.6 m'];me=o.data
        sheet=me.materials.get('棚面 · '+side+'棚锌板')
        for slot,tail in [('Base Color',''),('Normal','-n'),('Roughness','-r')]:replace_map(sheet,slot,cache/(f'canopy-{idx}'+tail+'.jpg'))
        sheet.node_tree.nodes.get('Principled BSDF').inputs['Metallic'].default_value=.24
        b=Batch();rng=random.Random(546+idx);cl=o.users_collection[0]
        # Replace the existing cuboid concrete-only faces with site-cast footings.
        import bmesh
        bm=bmesh.new();bm.from_mesh(me)
        ix=me.materials.find('水泥路缘')
        bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index==ix],context='FACES')
        bm.to_mesh(me);bm.free()
        old=[m.name for m in me.materials]
        for j,name in enumerate(old):
            if name in ('旧漆钢构','氧化钢板','镀锌折板','棚顶内面'):
                me.materials[j]=metal
        uv=me.uv_layers.active
        for p in me.polygons:
            name=old[p.material_index]
            if name not in ('旧漆钢构','氧化钢板','镀锌折板','棚顶内面'):continue
            for k in p.loop_indices:
                x,y,z=me.vertices[me.loops[k].vertex_index].co
                uv.data[k].uv=((x+.38*y)*.72+.27*idx,(y*.69 if abs(p.normal.z)>.62 else z*1.18)+.118*x)
        for xc in (-6.9,-3.45,0,3.45,6.9):
            for yc in (2.95*sign-1.49,2.95*sign+1.49):
                wide=.138+rng.uniform(.001,.009);deep=.136+rng.uniform(.001,.008)
                shave=[rng.uniform(.003,.011) for _ in range(4)]
                # Two flat faces under the plate. Slightly spalled arisses are outside its bearing area.
                def outline(w,d,z):
                    out=[]
                    for j,(sx,sy) in enumerate([(-1,-1),(1,-1),(1,1),(-1,1)]):
                        p=(xc+sx*w,yc+sy*d);cut=shave[j]
                        if sx==sy:out.extend([(p[0],p[1]-sy*cut,z),(p[0]-sx*cut,p[1],z)])
                        else:out.extend([(p[0]-sx*cut,p[1],z),(p[0],p[1]-sy*cut,z)])
                    return out
                rings=[outline(wide+.006,deep+.006,.150),outline(wide,deep,.166),outline(wide-.002,deep-.003,.252),outline(wide-.010,deep-.011,.264)]
                for j in range(3):
                    for k in range(8):
                        nxt=(k+1)%8;pts=[rings[j][k],rings[j][nxt],rings[j+1][nxt],rings[j+1][k]]
                        b.face(pts,stone.name,[(3.3*(x+y),4*z+.16*idx) for x,y,z in pts])
                b.face(rings[-1],stone.name,[(3*x,3*y) for x,y,z in rings[-1]])
                b.box((xc,yc,.2649),(.197,.197,.0022),grout.name)
                # Hex nuts on the existing plate, with visible thread ends on alternate anchors.
                for sx in (-1,1):
                    for sy in (-1,1):
                        x=xc+sx*.072;y=yc+sy*.072
                        b.tube([(x,y,.2920),(x,y,.2941)],.014,bolt.name,14)
                        b.tube([(x,y,.2940),(x,y,.3107)],.010,bolt.name,6)
                        b.tube([(x,y,.3105),(x,y,.314)],.0059,bolt.name,10)
        from courtyard_canopy_panels import replace_panels
        replace_panels(o,sign,idx,sheet.name)
        ob=b.build(side+'棚 · 现浇柱墩及垫浆',cl);ob.parent=o.parent;ob['独立柱基数']=10
    print('SHELTERS foundations 20',flush=True)
