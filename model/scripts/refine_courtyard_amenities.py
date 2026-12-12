"""Build the complete inspection version from the previously saved global scene."""
from pathlib import Path
import sys,tempfile,math,bpy
from mathutils import Vector
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from courtyard_mesh import M
from courtyard_wall_clearance import repair_caps,wall_plant_clearance,wall_objects
from courtyard_entry_repair import entrances
from courtyard_fixture_repair import fixtures
from courtyard_pavement_canopy import street,canopy
cache=Path(tempfile.gettempdir())/'zhiyan-amenities'
scene=bpy.context.scene
M.update({m.name:m for m in bpy.data.materials})
repair_caps(scene,cache);wall_plant_clearance(scene);entrances(scene,cache)
from courtyard_bench_clearance import reseat_benches
from courtyard_hydrant_casting import hydrants
reseat_benches(scene)
fixtures(scene,cache);street(scene,cache);canopy(scene,cache);hydrants(scene,cache)
for o in scene.objects:
    if o.type!='LIGHT':continue
    if o.data.type=='SUN':
        o.rotation_euler=Vector((-.58,.55,-1.1)).to_track_quat('-Z','Y').to_euler()
        o.data.angle=math.radians(2.05);o.data.energy=2.8
    elif o.data.type=='POINT' and '单元入口' not in o.name and o.data.energy>=100:o.data.energy=4
# Soften daylight fill under canopies without changing the dark ground-glass background.
world=scene.world.node_tree
mix=next(n for n in world.nodes if n.type=='MIX_SHADER')
day=mix.inputs[1].links[0].from_node
if day.type=='BACKGROUND':
    day.inputs['Strength'].default_value=.56
    day.inputs['Color'].default_value=(.79,.845,.92,1)
studio=bpy.data.collections['展示相机与日光']
def cam(name,eye,at,lens=46):
    data=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,data);studio.objects.link(o);o.location=eye
    o.rotation_euler=(Vector(at)-Vector(eye)).to_track_quat('-Z','Y').to_euler();data.lens=lens;data.clip_end=500;return o
cam('验收 · 棚面与柱基',(-14.8,-12.3,8.4),(0,-.2,1.35),41)
cam('验收 · 柱脚与棚下车辆',(-8.60,-5.48,.88),(-5.71,-3.70,.64),36)
cam('验收 · 公告栏与桌椅',(9.64,-5.18,2.94),(16.94,-2.65,1.16),44)
cam('验收 · 庭院道路',(-19.25,-20.17,5.55),(-10.90,-8.70,.02),46)
hy=scene.objects['室外消火栓 04'];p=hy.location.copy()
cam('验收 · 消火栓与长椅',p+Vector((.90,-2.35,.96)),p+Vector((0,.06,.47)),46)
for i,o in enumerate(sorted([o for o in scene.objects if '门厅与入户楼梯' in o.name],key=lambda o:o.name)):
    def point(x,y,z):return o.matrix_world@Vector((x,y,z))
    cam(f'验收 · 楼门{i+1}',point(-.47,-5.25,1.58),point(.01,.16,1.34),40)
for i,w in enumerate([w for w in wall_objects(scene) if w.get('缺口局部位置') is not None]):
    u=w['缺口局部位置'];s=1 if 'y1' in w.name or '菜园' in w.name else -1
    def point(x,y,z):return w.matrix_world@Vector((x,y,z))
    cam('验收 · 压顶'+str(i+1),point(u-1.23,s*4.22,2.27),point(u+.05,0,1.57),48)
# Frontal reference checks use the actual in-scene objects.
leaf=scene.objects['单元入口 2 · 开启钢门'];jamb=scene.objects['单元入口 2 · 门厅与入户楼梯']
def local(q):return jamb.matrix_world@Vector(q)
cam('对照 · 旧绿漆单元门',local((.01,-4.10,1.53)),local((0,.11,1.23)),51)
cam('对照 · 铸铁消防栓',p+Vector((.34,-1.64,.64)),p+Vector((0,0,.47)),46)
bpy.context.view_layer.update()
scene.camera=scene.objects['参考图二 · 入口鸟瞰']
for sc in bpy.data.screens:
    for a in sc.areas:
        if a.type!='VIEW_3D':continue
        sp=a.spaces.active
        if not sp.region_3d:continue
        sp.lock_camera=False;sp.lock_object=None;sp.use_local_camera=False
        sp.region_3d.lock_rotation=False;sp.region_3d.view_perspective='PERSP'
        sp.region_3d.view_rotation=scene.camera.rotation_euler.to_quaternion()
        sp.region_3d.view_distance=150;sp.region_3d.view_location=(0,0,3);sp.clip_end=1200
scene['本次验收']='五处开启单元门、二十处车棚独基、三处落地消火栓、六段无藤围墙、全区路面与公共设施'
bpy.ops.object.select_all(action='DESELECT')
# Drop unreferenced previous versions of the textures before packing the new source.
bpy.data.orphans_purge(do_recursive=True)
scene.render.filepath='//../images/小区场景_全区自由浏览_设施精修_全景鸟瞰.png'
bpy.context.preferences.filepaths.save_version=0
dst=Path(bpy.data.filepath).with_name('小区场景_全区自由浏览_设施精修.blend')
bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True)
print('SAVED',dst,flush=True)
