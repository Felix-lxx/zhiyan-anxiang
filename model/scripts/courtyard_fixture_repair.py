"""Ground community furniture by its feet and give its working surfaces weathered finishes."""
import json,math,random
import bpy,bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from courtyard_mesh import Batch,mat,M

def maps(cache,key,name,hexcolor,metal=0):
    return mat(name,hexcolor,.78,metal,cache/(key+'.jpg'),cache/(key+'-n.jpg'),cache/(key+'-r.jpg'))

def surface_tree(o):
    return BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons])

def fixtures(scene,cache):
    for name in ('室外消火栓 01','室外消火栓 03'):
        bpy.data.objects.remove(scene.objects[name],do_unlink=True)
    seatprefix=('木条长椅 ','活动区旁座椅 ','邻里棋桌','木椅 ')
    small=[o for o in scene.objects if o.type=='MESH' and o.name.startswith((*seatprefix,'室外消火栓 ','邻里公告栏 ','乒乓球台及'))]
    grounds=['长椅下铺装条','人行道及楼门铺装','健身场 · 磨耗分缝水泥地坪','拼缝水泥路缘与种植池收边','小区道路与消防车道','草地及外围绿化']
    trees={n:surface_tree(scene.objects[n]) for n in grounds}
    # The strip below each park bench needs vertical sides where it meets softer soil.
    pad=scene.objects[grounds[0]]
    solid=pad.modifiers.new('埋入土中的铺装底层','SOLIDIFY');solid.thickness=.042;solid.offset=-1
    dg=bpy.context.evaluated_depsgraph_get()
    mesh=bpy.data.meshes.new_from_object(pad.evaluated_get(dg));pad.modifiers.clear();pad.data=mesh
    contacts={}
    for o in small:
        pts=[o.matrix_world@v.co for v in o.data.vertices]
        low=min(v.z for v in pts)
        base={(round(p.x,4),round(p.y,4)) for p in pts if p.z<low+.00045}
        hydr=o.name.startswith('室外消火栓')
        origin=o.matrix_world.translation
        if hydr:
            base={(origin.x+.179*math.cos(i*math.tau/24),origin.y+.179*math.sin(i*math.tau/24)) for i in range(24)}
            base.add((origin.x,origin.y))
        start=(2.35,.0) if o.name=='室外消火栓 04' else (0,0)
        candidates=[start]
        for ring in range(1,17):
            for i in range(24):
                candidates.append((start[0]+ring*.13*math.cos(i*math.tau/24),start[1]+ring*.13*math.sin(i*math.tau/24)))
        for dx,dy in candidates:
            heights=[]
            for x,y in base:
                hits=[(hit.z,key) for key,t in trees.items() if (hit:=t.ray_cast((x+dx,y+dy,1),(0,0,-1),2)[0]) is not None]
                if not hits:break
                z,name=max(hits)
                if hydr and name not in (grounds[0],grounds[1]):break
                heights.append(z)
            if len(heights)==len(base) and max(heights)-min(heights)<.0021:break
        else:raise RuntimeError(('footprint incompatible',o.name,base))
        shift=min(heights)-low-.0004
        o.location+=Vector((dx,dy,shift))
        contacts[o.name]=dict(dx=round(dx,4),dy=round(dy,4),dz=round(shift,5),residual=round(max(heights)-min(heights)+.0004,5))
    bpy.context.view_layer.update()
    print('GROUND',contacts,flush=True)
    (cache/'fixtures-ground.json').write_text(json.dumps(contacts,ensure_ascii=False),'utf8')
    wood=maps(cache,'wood','座具 · 风化旧木','89745a')
    steel=maps(cache,'iron','小区设施 · 掉漆旧钢','62645a',.26)
    concrete=M['院墙 · 风蚀水泥帽石']
    finishes={}
    for i,(name,col,kind) in enumerate(json.loads((cache/'coatings.json').read_text('utf8'))):
        metal=.46 if name in ('铝合金','辐条','钢丝','氧化钢板') else .17 if kind in ('paint','hydrant','door') else .005
        finishes[name]=maps(cache,'coat-'+str(i),'磨耗 · '+name,''.join(f'{k:02x}' for k in col),metal)
    for i in range(2):
        mat('公告栏 · 日晒纸张'+str(i),'bbac8e',.88,0,cache/f'notice-{i}.jpg')
    mat('座具 · 氧化螺钉','736957',.67,.46)
    mechanical=[o for o in scene.objects if o.type=='MESH' and o.name.startswith(('自行车 ','电动车 ','楼边停放两轮车','单元入口 '))]
    for i,o in enumerate(sorted(small+mechanical,key=lambda p:p.name)):
        if o.data.users>1:o.data=o.data.copy()
        me=o.data;isSeat=o.name.startswith(seatprefix);isBoard=o.name.startswith('邻里公告栏');isDoor=o.name.startswith('单元入口')
        mode={}
        for j,m in enumerate(me.materials):
            if not m:continue
            n=m.name
            if n=='木条' and (isSeat or isBoard):me.materials[j]=wood;mode[j]='wood'
            elif n in ('钢丝','旧漆钢构','氧化钢板') and (isSeat or isBoard):me.materials[j]=steel;mode[j]='steel'
            elif isBoard and n.startswith('公告画面'):me.materials[j]=M['公告栏 · 日晒纸张'+n[-1]]
            elif (isBoard or o.name.startswith('乒乓')) and n=='水泥路缘':me.materials[j]=concrete;mode[j]='steel'
            elif n in finishes:
                me.materials[j]=finishes[n];mode[j]='color'
        uv=me.uv_layers.active
        if not uv:uv=me.uv_layers.new()
        for p in me.polygons:
            modep=mode.get(p.material_index)
            if not modep:continue
            for k in p.loop_indices:
                x,y,z=me.vertices[me.loops[k].vertex_index].co
                if modep=='wood':u=x/2.25+.183*i;v=(y+.64*z)/.82+.248*i
                elif modep=='steel':u=(x+.53*y)*1.42+.131*i;v=z*1.34+.61*y
                elif o.name.startswith('室外消火栓'):
                    a=math.atan2(y,x);pc=math.atan2(p.center.y,p.center.x)
                    a=pc+(a-pc+math.pi)%math.tau-math.pi
                    u=a/math.tau+.13*i;v=max(.004,min(.993,z/.82))
                elif o.name.startswith('乒乓'):u=x/2.76+.502;v=y/1.55+.501
                else:
                    u=(x+.39*y)*.69+.155*i;v=max(.006,min(.99,z/(2.22 if isDoor else 1.15)+.092*y))
                uv.data[k].uv=(u,v)
        if isSeat or isBoard:
            b=Batch();screw='座具 · 氧化螺钉'
            if isBoard:
                for side in (-1,1):
                    for x in (-1.227,1.223):
                        for z in (.87,1.895):
                            b.ell((x,side*.056,z),(.014,.005,.014),screw,10,6)
                    b.box((0,side*.178,2.048),(2.87,.019,.029),steel.name)
                    # Lift the two edges of a single sun-curled sheet from the display face.
                    sign=-side;idx=int(o.name[-1])-1
                    for a in range(5):
                        for h in range(5):
                            def pt(j,k):
                                u=.35+j*.057;v=.10+k*.119
                                raised=.0015+.013*(j/5)**3*(1-k/5)**3+.003*(k/5)**4
                                return ((u-.5)*2.49*sign,side*(.052+raised),.849+v*1.065),(u,v)
                            group=[pt(a,h),pt(a+1,h),pt(a+1,h+1),pt(a,h+1)]
                            b.face([q[0] for q in group],'公告栏 · 日晒纸张'+str(idx),[q[1] for q in group])
            elif o.name.startswith('木条长椅'):
                for x in (-.74,.74):
                    for j in range(5):b.ell((x,-.190+j*.084,.494),(.008,.008,.0024),screw,8,5)
            else:
                w,h=(.97,.755) if '桌' in o.name else (.52,.443)
                for x in (-w*.39,w*.39):
                    for j in range(5):b.ell((x,w*(j-2)/5,h+.021),(.006,.006,.0023),screw,8,5)
            obj=b.build('旧设施紧固件 · '+o.name,o.users_collection[0])
            if obj:obj.parent=o
            # Round the board ends by millimetres while keeping their aged end grain legible.
            bm=bmesh.new();bm.from_mesh(me);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00006)
            edges=[e for e in bm.edges if e.is_manifold and e.calc_face_angle(0)>.65 and all(f.material_index in mode for f in e.link_faces)]
            if edges:bmesh.ops.bevel(bm,geom=edges,offset=.0025,segments=2,affect='EDGES',clamp_overlap=True)
            bm.to_mesh(me);bm.free()
