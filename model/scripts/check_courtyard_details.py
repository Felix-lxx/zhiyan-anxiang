"""Reopen the saved scene, repeat site acceptance checks and compare the reimport with it."""
from pathlib import Path
import bpy, json, runpy, tempfile
from mathutils import Vector
from mathutils.bvhtree import BVHTree

path=Path(bpy.data.filepath)
crossings='岗亭玻璃与路面' in path.stem
cache=Path(tempfile.gettempdir())/'zhiyan-aged-surfaces'
native=bpy.context.scene
light_names=[o.name for o in native.objects if o.type in ('LIGHT','CAMERA')]
world=native.world.name
look=(native.view_settings.view_transform,native.view_settings.look,native.view_settings.exposure)
assert sum(o.name.startswith('棚灯 · 旧灯管漫射') for o in native.objects)==8
def audit():
    sc=bpy.context.scene
    bpy.context.view_layer.update()
    assert sum(o.get('电杆根数',0) for o in sc.objects)==8
    assert sum(o.get('磨损踏步数',0) for o in sc.objects)==15
    assert sum('号楼 · 管根与机房卷材泛水' in o.name for o in sc.objects)==4
    assert sum(o.get('接地复核点数',0) for o in sc.objects)>=352
    assert all(n in sc.objects for n in ['西侧入口 · 值班岗亭','岗亭 · 檐沟及排水','岗亭 · 值班台与灯具'])
    booth=sc.objects['西侧入口 · 值班岗亭']
    assert abs(booth.matrix_world.translation.y-11.06)<.001
    bikes=[o for o in sc.objects if o.name.startswith(('电动车 ','自行车 '))]
    assert len(bikes)==23
    assert sum(o.get('停车')=='车尾向外' for o in bikes)==10
    fixed=[o for o in sc.objects if o.name.startswith(('北棚 · 14','南棚 · 14','南棚 · 现浇','北棚 · 现浇'))]
    assert len(fixed)==4
    def tree(o):
        return BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
    obstacles=[(o.name,tree(o)) for o in fixed]
    gap=[10.,10.]
    poses={}
    for o in bikes:
        b=tree(o)
        for name,t in obstacles:
            assert not b.overlap(t),(name,o.name)
        obstacles.append((o.name,b))
        q=[o.matrix_world@v.co for v in o.data.vertices]
        low=min(v.z for v in q)
        assert abs(low-.155)<.001,(o.name,low)
        sign=int(o.matrix_world.translation.y>0)
        gap[sign]=min(gap[sign],min(abs(v.y) for v in q))
        poses[o.name]=[round(x,4) for x in o.matrix_world.translation]+[round(low,4),o['停车偏角']]
    print('Checked vehicle intersections, supports, contact and orientation',len(bikes),gap,flush=True)
    if crossings:
        surface=tree(sc.objects['小区道路与消防车道'])
        lengths=[]
        for o in sorted((o for o in sc.objects if o.name.startswith('黑黄减速带 ')),key=lambda x:x.name):
            groups=o['分块数'];lengths.append(groups)
            assert o['沉头螺栓数']==groups*2
            pts=[o.matrix_world@v.co for v in o.data.vertices]
            assert min(p.z for p in pts)<.00003 and .041<max(p.z for p in pts)<.062
            x0=min(v.co.x for v in o.data.vertices);x1=max(v.co.x for v in o.data.vertices)
            for j in range(groups):
                for y in (-.12,0,.12):
                    p=o.matrix_world@Vector((x0+(x1-x0)*(j+.5)/groups,y,.12))
                    q=surface.ray_cast(p,(0,0,-1),.22)[0]
                    assert q is not None and -.00055<=q.z<=.001,(o.name,j,q)
        assert lengths==[18,12,18,17],lengths
        assert booth['独立窗玻璃']==6
        window=next(m for m in booth.data.materials if '透明窗玻璃' in m.name)
        shader=next(n for n in window.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        assert shader.inputs['Transmission Weight'].default_value>.92
        assert sc.objects.get('岗亭 · 挂钟和交接班档案')
        assert sc.objects['拼缝水泥路缘与种植池收边']['局部崩角石段']==168
        print('VERIFIED 195 pavement hits, 65 segments, six transmitting panes, curb stones',flush=True)
    return {'棚下车辆坐标、底部高度与偏角':poses,'两排车辆之间最窄净距（米）':round(sum(gap),3),'电杆':8,'屋面':4,'门廊':5,'车位朝外的车尾数':10,'岗亭中心点':[round(v,3) for v in booth.matrix_world.translation]}
initial=audit()
res=runpy.run_path(str(Path(__file__).with_name('verify_courtyard.py')))
after=audit()
assert initial==after,(initial,after)
g=res['g']
initial.update({'工程':path.name,'交换模型':path.with_suffix('.glb').name,'内嵌图像':len(g['images']),'独立网格':len(g['meshes']),'两轮车与地锁、立柱及相邻车辆的相交对数':0,'重导入位置与朝向复核':'通过'})
if crossings:
    initial['岗亭和路面']={'减速带分块':[18,12,18,17],'路面落地采样':195,'局部崩角路缘石':168,'窗玻璃':6}
(path.parents[1]/'images'/(path.stem+'_核验.json')).write_text(json.dumps(initial,ensure_ascii=False,indent=2),'utf8')
print('VERIFIED POSES',flush=True)
# Render only the actual imported meshes, restoring the same world, lights and cameras.
sc=bpy.context.scene
with bpy.data.libraries.load(str(path),link=False) as (src,dest):
    dest.objects=light_names
    dest.worlds=[world]
for o in dest.objects:
    if o:sc.collection.objects.link(o)
sc.world=dest.worlds[0]
sc.view_settings.view_transform=look[0];sc.view_settings.look=look[1];sc.view_settings.exposure=look[2]
sc.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='CUDA';prefs.get_devices()
if any(d.type=='CUDA' for d in prefs.devices):
    for d in prefs.devices:d.use=d.type=='CUDA'
    sc.cycles.device='GPU'
sc.cycles.samples=5;sc.cycles.use_denoising=True
sc.render.image_settings.file_format='PNG';sc.render.resolution_percentage=100;sc.render.use_persistent_data=True
checks=[('棚下车辆',780,450),('保安亭',630,530),('楼顶近景',696,448),('楼前铺装',808,374)]
if crossings:
    sc.cycles.max_bounces=9;sc.cycles.transmission_bounces=9
    checks=[('保安亭',620,540),('车道与步道',770,425),('减速带',730,405),('减速块细节',640,410)]
for tag,w,h in checks:
    sc.camera=sc.objects['现场 · '+tag]
    sc.render.resolution_x=w;sc.render.resolution_y=h
    sc.render.filepath=str(cache/('glb-'+tag+'.png'))
    bpy.ops.render.render(write_still=True)
