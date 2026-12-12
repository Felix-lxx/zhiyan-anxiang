"""Final asphalt, activity slab and textured resident vehicle / waste-station pass."""
from pathlib import Path
import math,random,sys,subprocess,tempfile,json
import bpy
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from courtyard_mesh import M,Batch,mat
from resident_sources import models
from courtyard_growing import flower_clump
scene=bpy.context.scene;objects=scene.objects
M.update({m.name:m for m in bpy.data.materials})
p=Path(tempfile.gettempdir())/'zhiyan-reference-detail';p.mkdir(exist_ok=True)
anchor=objects['场地 · 独立地块']
traffic=bpy.data.collections['03 交通标识与停车设施'];cars=bpy.data.collections['08 居民汽车'];court=bpy.data.collections['09 邻里活动及生活设施']
def finish(b,name,col,loc=(0,0,0)):
    ob=b.build(name,col);ob.parent=anchor;ob.location=loc;return ob
def image(name,linear=False):
    im=bpy.data.images.load(str(p/name),check_existing=True)
    if linear:im.colorspace_settings.name='Non-Color'
    if not im.packed_file:im.pack()
    return im
def shader(m):return m.node_tree.nodes.get('Principled BSDF')
def node(m,socket):return shader(m).inputs[socket].links[0].from_node
def remove(n):
    ob=objects.get(n)
    if ob:bpy.data.objects.remove(ob,do_unlink=True)
road=objects['小区道路与消防车道']
road_tris=[[list((road.matrix_world@road.data.vertices[i].co).xy) for i in f.vertices] for f in road.data.polygons]
(p/'wear-geometry.json').write_text(json.dumps(dict(road=road_tris,covers=[[-25.25,-38.05],[-39.1,-29.32],[-18.13,-18.1],[17.25,-12.49],[29.47,-37.9],[23.98,24.1],[7.83,10.6]])),'utf8')
if not all((p/f).exists() for f in ('renew-road-colour.jpg','renew-road-rough.jpg','renew-road-normal.jpg','renew-court-colour.jpg','renew-court-rough.jpg')):
    if not (p/'base-roads.jpg').exists():
        (p/'base-roads.jpg').write_bytes(node(M['沥青 · 补丁与裂纹'],'Base Color').image.packed_file.data)
    subprocess.run(['python',str(HERE/'renew_road_materials.py'),str(p)],check=True)
if not (p/'resident-6-normal.jpg').exists():
    subprocess.run([bpy.app.binary_path,'-b','--python-exit-code','1','-P',str(HERE/'resident_uv.py')],check=True)
    subprocess.run(['python',str(HERE/'resident_finishes.py'),str(p)],check=True)
rm=M['沥青 · 补丁与裂纹']
node(rm,'Base Color').image=image('renew-road-colour.jpg');node(rm,'Roughness').image=image('renew-road-rough.jpg',True)
norm=node(rm,'Normal');im=norm.inputs['Color'].links[0].from_node;im.image=image('renew-road-normal.jpg',True)
uv=rm.node_tree.nodes.new('ShaderNodeUVMap');uv.uv_map='场地';rm.node_tree.links.new(uv.outputs[0],im.inputs['Vector']);norm.inputs['Strength'].default_value=.88
cm=M['旧活动场面层'];node(cm,'Base Color').image=image('renew-court-colour.jpg')
rnode=cm.node_tree.nodes.new('ShaderNodeTexImage');rnode.image=image('renew-court-rough.jpg',True);cm.node_tree.links.new(rnode.outputs[0],shader(cm).inputs['Roughness'])
# Capillary joints and broken edge corners expose dark fill and grass tufts in just a few locations.
rnd=random.Random(451)
b=Batch()
for j in range(92):
    x=rnd.choice([-11.59,-1.46])+rnd.uniform(-.05,.05);y=rnd.uniform(-35.9,-22.2)
    if j%2:x=rnd.uniform(-11.53,-1.5);y=rnd.choice([-36.18,-22.13])+rnd.uniform(-.04,.04)
    scale=rnd.uniform(.030,.13)
    b.face([(x-scale,y,.198),(x+.61*scale,y-.56*scale,.1981),(x+scale,y+.31*scale,.198),(x-.48*scale,y+.64*scale,.1982)],rnd.choice(['畦沟湿土','埂石灰','深苔']))
    if j%9==0:flower_clump(b,x,y,.198,.074,'枯草尖')
finish(b,'活动场 · 破边、缝泥与零星草芽',court)
# Localised aggregate spills and cracks are baked on the road. Thin corner patches extend into the pavement at gullies.
for ob in list(scene.objects):
    if ob.name.startswith('混凝土挡轮器'):remove(ob.name)
b=Batch()
for x,y,X,Y in [(-44.38,-28.30,-39.30,-23.30),(-27.80,-44.38,-17.80,-39.30)]:
    if x<-40:b.box((x+.15,(y+Y)/2,.005),(.086,Y-y,.005),'路标白')
    else:b.box(((x+X)/2,y+.15,.005),(X-x,.086,.005),'路标白')
finish(b,'停车场靠外侧的磨损车位边线',traffic)
# Each static GLB mesh is centred on its tyre contact plane before sizing and positioning it in the site.
def resident(key,variant,name,col,position,gltf_dims,angle):
    bpy.ops.import_scene.gltf(filepath=str(models[key]))
    imported=list(bpy.context.selected_objects);ob=next(o for o in imported if o.type=='MESH')
    mat0=ob.data.materials[0];mat0.name=name+' · 实测表面'
    tex=node(mat0,'Base Color');tex.image=image(f'resident-{variant}-colour.jpg')
    pack=next(n for n in mat0.node_tree.nodes if n.type=='TEX_IMAGE' and n.image and n!=tex and ('orm' in n.image.name.lower() or 'metallicroughness' in n.image.name.lower()))
    pack.image=image(f'resident-{variant}-orm.jpg',True)
    bs=shader(mat0);bs.inputs['Coat Weight'].default_value=.14 if key=='wheelie' else .26;bs.inputs['Coat Roughness'].default_value=.27
    normal_src=node(mat0,'Normal');normal_src.inputs['Strength'].default_value=.60 if key=='wheelie' else .55
    normal_src.inputs['Color'].links[0].from_node.image=image(f'resident-{variant}-normal.jpg',True)
    verts=[ob.matrix_world@v.co for v in ob.data.vertices]
    low=Vector([min(v[k] for v in verts) for k in range(3)]);high=Vector([max(v[k] for v in verts) for k in range(3)])
    mid=Vector(((low.x+high.x)/2,(low.y+high.y)/2,low.z))
    factors=[gltf_dims[i]/(high[i]-low[i]) for i in range(3)]
    ob.data.transform(Matrix.Diagonal(Vector((*factors,1)))@Matrix.Translation(-mid)@ob.matrix_world)
    ob.parent=None;ob.matrix_world=Matrix.Identity(4)
    for c in list(ob.users_collection):c.objects.unlink(ob)
    col.objects.link(ob);ob.parent=anchor;ob.location=position;ob.rotation_mode='XYZ';ob.rotation_euler=(0,0,angle);ob.name=name;ob.data.name=name+' · 三维网格'
    ob['来源']='https://mint.gg/free-3d-models/'+{'family':'1990s-family-sedan','luxury':'1990s-luxury-sedan','wheelie':'wheeled-trash-bin'}[key]
    ob['许可']='CC0 1.0';ob['场景处理']='按场地尺寸校准，重绘颜色、粗糙度与磨损'
    for o in imported:
        if o!=ob and o.name in bpy.data.objects:bpy.data.objects.remove(o,do_unlink=True)
    return ob
for j,(key,dims) in enumerate([('family',(1.75,4.40,1.43)),('luxury',(1.79,4.58,1.45)),('family',(1.78,4.49,1.43)),('luxury',(1.78,4.54,1.41))]):
    n='居民轿车 0'+str(j+1);old=objects[n];pos=old.location.copy();angle=old.rotation_euler.z;remove(n)
    # Match the visible tail ends to the parking aisle in the three reference views.
    resident(key,j,n,cars,(pos.x,pos.y,.004),dims,angle-math.pi/2)
for n in ('垃圾收集点 · 蓝色翻盖分类桶','垃圾收集点 · 绿色翻盖分类桶'):remove(n)
basket=objects['垃圾收集点 · 敞口木条桶'];basket.location.x=-18.45;basket.location.y=-33.91;basket.scale=(1.07,1.10,1.12)
for j,(x,color,dims) in enumerate([(-17.55,'蓝',(.70,.71,1.155)),(-16.76,'深灰',(.67,.69,1.105)),(-15.97,'绿',(.72,.75,1.178))]):
    ob=resident('wheelie',4+j,'垃圾收集点 · '+color+'色翻盖分类桶',court,(x,-33.98+rnd.uniform(-.05,.05),.136),dims,[.019,-.037,.062][j])
    # Conform the printed sticker to the slightly bulging kerb-facing front panel.
    mesh=ob.data;tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(f.vertices) for f in mesh.polygons])
    b=Batch();w=.181;h=.188
    def surface(i,k):
        px=(i/4-.5)*w;pz=dims[2]*.633+(k/4-.5)*h
        hit=tree.ray_cast((px,-1,pz),(0,1,0),2)[0]
        return (px,hit.y-.0023 if hit else -dims[1]/2,pz)
    for i in range(4):
        for k in range(4):
            b.face([surface(i,k),surface(i+1,k),surface(i+1,k+1),surface(i,k+1)],'分类印刷1' if j==2 else '分类印刷0',[(i/4,k/4),((i+1)/4,k/4),((i+1)/4,(k+1)/4),(i/4,(k+1)/4)])
    label=b.build('桶身分类印记 '+color,court);label.parent=ob
# Remove the flat secondary plank under the four bins and vary the wet kerb grit where bins are rolled.
b=Batch()
for j in range(67):
    x=rnd.uniform(-19.4,-15.65);y=rnd.uniform(-35.03,-34.68)
    q=rnd.uniform(.014,.043)
    b.face([(x-q,y,.013),(x+q*.38,y-q*.45,.015),(x+q,y+q*.10,.014),(x+.1*q,y+q*.46,.016)],rnd.choice(['遗落枯叶','枯草尖','埂石灰']))
finish(b,'垃圾点路沿 · 枯叶和碎石',traffic)
# The inspected parking aisle has a distinct rust-coloured inspection cover between the bins and the two cars.
mat('井圈 · 氧化铁','72594a',.88,.18)
b=Batch();x,y=-21.83,-36.61
for rad,z0,z1,material in [(.452,.003,.006,'钣金接缝'),(.392,.006,.012,'井圈 · 氧化铁'),(.336,.012,.017,'铸铁')]:
    b.tube([(x,y,z0),(x,y,z1)],rad,material,44)
for rad in (.282,.321):
    b.tube([(x+rad*math.cos(i*math.tau/42),y+rad*math.sin(i*math.tau/42),.020) for i in range(43)],.006,'井圈 · 氧化铁',6)
for i in range(-3,4):
    for j in range(-3,4):
        if i*i+j*j>=11:continue
        xx=x+i*.073;yy=y+j*.073
        b.beam((xx-.025,yy-.018,.019),(xx+.025,yy+.018,.019),.009,.006,'井圈 · 氧化铁')
finish(b,'停车区 · 锈蚀检查井盖与沥青收边',traffic)
# Default view in the saved document is the user's requested inspection area.
cam=objects['细节 · 停车场与分类桶'];scene.camera=cam
for a in bpy.context.screen.areas:
    if a.type=='VIEW_3D':
        sp=a.spaces.active;sp.region_3d.view_perspective='CAMERA';sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion();sp.region_3d.view_camera_zoom=0
        sp.shading.type='RENDERED';sp.shading.use_scene_world_render=True;sp.shading.use_scene_lights_render=True;sp.overlay.show_overlays=False
scene.render.filepath='//../images/小区场景_旧路面与停车区精修_车辆与垃圾桶.png'
for ob in bpy.context.selected_objects:ob.select_set(False)
bpy.context.view_layer.objects.active=None
bpy.context.preferences.filepaths.save_version=0;bpy.ops.outliner.orphans_purge(do_recursive=True);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(HERE.parent/'小区场景_旧路面与停车区精修.blend'),compress=True)
print('SAVED LATEST',len(scene.objects),flush=True)
