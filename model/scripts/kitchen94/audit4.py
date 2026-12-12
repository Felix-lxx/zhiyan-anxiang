import bpy as b,bmesh,math,sys,json
from pathlib import Path
from mathutils import Vector
folder=Path(__file__).resolve().parents[2]/'厨房火灾'
glb='glb' in sys.argv
if glb:
    b.ops.wm.read_factory_settings(use_empty=True)
    b.ops.import_scene.gltf(filepath=str(folder/'南巷厨房_1994_门廊精修.glb'),import_pack_images=True)
s=b.context.scene
if glb:s.frame_end=289
s.frame_set(1);dg=b.context.evaluated_depsgraph_get()
report=dict(version=b.app.version_string,files=['南巷厨房_1994_门廊精修.blend','南巷厨房_1994_门廊精修.glb'],count=len(s.objects),meshes=0,triangles=0,openSurfaces=[],nonmanifold=[],inverted=[],uvMissing=[],degenerate=[],unpacked=[],frames=[s.frame_start,s.frame_end],images=[],cameras=[],shots=['起火全景.png','锅灶近景.png','日常全景.png','餐区.png','椅背结.png','柜脚毛巾.png','菜袋.png','挂历.png'])
for a in s.objects:
    if a.type=='CAMERA':report['cameras'].append(a.name)
    if a.type!='MESH':continue
    v=a.evaluated_get(dg)
    d=v.data;d.calc_loop_triangles()
    report['meshes']+=1;report['triangles']+=len(d.loop_triangles)
    if not d.uv_layers: report['uvMissing'].append(a.name)
    if a.get('sheet'): report['openSurfaces'].append(a.name);continue
    g=bmesh.new();g.from_mesh(d)
    if glb:bmesh.ops.remove_doubles(g,verts=g.verts[:],dist=1.e-7)
    if any(not e.is_manifold for e in g.edges):report['nonmanifold'].append(a.name)
    if g.calc_volume(signed=True)<=0:report['inverted'].append(a.name)
    g.free()
    cnt=sum(1 for t in d.loop_triangles if t.area<1.e-13)
    if cnt:report['degenerate'].append([a.name,cnt])
for t in b.data.images:
    if not t.source=='FILE' or not t.users:continue
    report['images'].append(t.name)
    if not t.packed_file:report['unpacked'].append(t.name)
for k in ['双耳铁锅','油锅起火 | Fire','磨旧陶砖','01 • 全景']:
    a=b.data.objects.get(k)
    if a:report[k]=[list(a.matrix_world.translation),list(a.dimensions)]
report['scope']='Native and portable models. Meter scale based on perspective. Rigid mesh topology and evaluated UV presence. Sheet details excluded from solid tests. glTF split vertex seams are expected. No physical simulation.'
if glb:
    report['actions']=len(b.data.actions)
    s.camera=b.data.objects.get('01 • 全景')
    s.render.engine='CYCLES';s.cycles.samples=5;s.cycles.max_bounces=5;s.cycles.transparent_max_bounces=48
    s.render.resolution_percentage=100;s.render.resolution_x=720;s.render.resolution_y=540
    s.view_settings.exposure=-.86
    s.render.filepath=str(folder.parents[1]/'images'/'厨房火灾'/'终版验收'/'门廊精修'/'GLB重导.png')
    b.ops.render.render(write_still=True)
for k,v in report.items():print(k,len(v) if isinstance(v,list) and len(v)>12 else v)
(folder/('audit4_glb.json' if glb else 'audit4_blend.json')).write_text(json.dumps(report,indent=2,ensure_ascii=False),'utf-8')
assert not report['unpacked'] and report['meshes']>1800 and len(report['cameras'])==15
