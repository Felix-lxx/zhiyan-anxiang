"""Check the actual scene saved to disk and its assembled GLB, including unchanged road sections."""
import json
import math
import struct
import sys
from pathlib import Path
import bpy
from mathutils import Vector

root=Path(__file__).resolve().parents[1]
stem=Path(bpy.data.filepath).stem
polished='精修' in stem
global_scene='全区自由浏览' in stem
detailed_cars=global_scene or '旧路面与停车区' in stem
glb=root/(stem+'.glb')
xy=[(-23.58,29.34),(7.08,31.62),(37.32,37.80),(30.48,5.10),(17.04,-27.78)]
def near(a,b,eps=.018):
    assert abs(a-b)<eps,(a,b)
def check_scene(imported):
    scene=bpy.context.scene
    names={o.name for o in scene.objects}
    common=('乒乓球台及金属网','邻里公告栏 1','西侧入口 · 值班岗亭','院后水泥电杆、横担与三线')
    details=('健身场 · 双杠','菜畦 · 参差砖埂和畦沟','菜畦 · 青菜葱苗与爬豆',('菜园与停车区之间的旧墙' if global_scene else '爬山虎 · 车场面三裂叶与墙顶叶毯'),'垃圾收集点 · 敞口木条桶','临街陶盆 · 错落盆沿与盆土','林下伸展杠') if polished else ('攀爬云梯','八方菜畦 · 畦埂和砖边','畦内分行青菜与葱叶','菜园墙头 · 垂挂爬藤')
    for n in common+details:
        assert n in names,n
    for i,(x,y) in enumerate(xy):
        ob=next(o for o in scene.objects if o.type=='EMPTY' and o.name.startswith(f'0{i+1}_'))
        near(ob.matrix_world.translation.x,x);near(ob.matrix_world.translation.y,y)
    road=scene.objects['小区道路与消防车道']
    corners=[road.matrix_world@Vector(c) for c in road.bound_box]
    for dim in range(2):near(max(c[dim] for c in corners)-min(c[dim] for c in corners),88.8)
    pts=[road.matrix_world@v.co for v in road.data.vertices]
    poly=[[pts[i] for i in f.vertices] for f in road.data.polygons]
    def width(x,y,dx,dy):
        intervals=[]
        for face in poly:
            vals=[((p.x-x)*dx+(p.y-y)*dy,(p.y-y)*dx-(p.x-x)*dy) for p in face]
            cuts=[]
            for j,(a,b) in enumerate(vals):
                c,d=vals[(j+1)%len(vals)]
                if abs(b)<.000001:cuts.append(a)
                if b*d<0:cuts.append(a+(c-a)*b/(b-d))
            if len(cuts)>1:intervals.append((min(cuts),max(cuts)))
        spans=[]
        for a,b in sorted(intervals):
            if spans and a<spans[-1][1]+.001:spans[-1][1]=max(b,spans[-1][1])
            else:spans.append([a,b])
        return next(b-a for a,b in spans if a<=0<=b)
    for line,nominal in [((-25,-25,2**-.5,-2**-.5),7.2),((-11.6,0,1,0),4.8),((29.5,-12.48,0,1),4.8),
                          ((-38.1,23.4,1,0),8.8),((23.4,-38.1,0,1),8.8)]:
        near(width(*line),nominal)
    assert sum(n.startswith('邻里公告栏 ') for n in names)==2
    assert sum(n.startswith('垃圾收集点 · ' if polished else '带轮分类桶 ') for n in names)==(4 if detailed_cars else 3)
    assert sum(n.startswith('居民轿车 0') for n in names)==4
    assert sum(n.startswith('黑黄减速带 ') for n in names)>=3
    assert sum(n.startswith('消防车停靠位地面字 ') for n in names)==2
    if detailed_cars:
        for prefix,count in [('居民轿车 0',4),('垃圾收集点 · ',4)]:
            found=[o for o in scene.objects if o.name.startswith(prefix)]
            assert len(found)==count,(prefix,len(found))
            for o in found:
                corners=[o.matrix_world@Vector(v) for v in o.bound_box]
                bottom=min(q.z for q in corners)
                if prefix.startswith('居民'):
                    near(bottom,.004,.008)
                    spans=sorted(max(q[k] for q in corners)-min(q[k] for q in corners) for k in (0,1))
                    assert 1.70<spans[0]<2.04 and 4.32<spans[1]<4.72,(o.name,spans)
                    assert len(o.data.polygons)>5000,(o.name,len(o.data.polygons))
                elif '翻盖' in o.name:
                    near(bottom,.136,.008)
                    assert len(o.data.polygons)>5000,o.name
        assert '停车区 · 锈蚀检查井盖与沥青收边' in names
    if global_scene:
        from mathutils.bvhtree import BVHTree
        def at_surface(name):
            o=scene.objects[name]
            return BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
        assert not any('爬山虎' in n or '垂挂爬藤' in n for n in names)
        walls=[o for o in scene.objects if o.name.startswith('分段院墙 ')]
        assert len(walls)==5 and sum(o.get('真实压顶缺口数',0) for o in walls)==2
        assert len([n for n in names if n.startswith('电动车 ')])==17
        assert len([n for n in names if n.startswith('自行车 ')])==6
        assert len([n for n in names if n.startswith('坡地细草 ')])>600
        lamps=[o for o in scene.objects if o.name.startswith('弯臂庭院路灯 ')]
        assert len(lamps)==12
        paving=at_surface('人行道及楼门铺装')
        for o in lamps:
            low=min(v.co.z for v in o.data.vertices)
            for vert in o.data.vertices:
                if abs(vert.co.z-low)>.0003:continue
                p=o.matrix_world@vert.co
                hit=paving.ray_cast((p.x,p.y,1),(0,0,-1),1.2)[0]
                assert hit is not None and abs(p.z-hit.z)<.001,(o.name,p[:])
        bays=[(-44.4,-39.3,-28.3,-25.8),(-44.4,-39.3,-25.8,-23.3),(-27.8,-25.3,-44.4,-39.3),(-20.3,-17.8,-44.4,-39.3)]
        for i,(a,b,c,d) in enumerate(bays):
            car=scene.objects[f'居民轿车 {i+1:02d}']
            corners=[car.matrix_world@Vector(v) for v in car.bound_box]
            assert all(a<p.x<b and c<p.y<d for p in corners),car.name
        assert '棚下地坪' in scene.objects['中央圆角岛 18.5 × 11.5 m'].data.materials[0].name
        if '设施精修' in stem:
            assert sum('· 开启钢门' in n for n in names)==5
            assert not any(n.startswith('Entry door') for n in names)
            assert len([n for n in names if n.startswith(('南棚分片 ','北棚分片 '))])==26
            assert sum(o.get('独立柱基数',0) for o in scene.objects)==20
            assert road.get('浅剥蚀处数')==6
            if '门色与健身区' in stem:
                targets=('双脚漫步机 A','双向肩部活动轮','林下伸展杠','健身场 · 双杠','健身场 · 连排蓝柱拉伸杠','乒乓球台及金属网')
                assert sum(scene.objects[n].get('接地复核点数',0) for n in targets)==352
                for n in targets:
                    obj=scene.objects[n]
                    assert len(obj.data.polygons)>900 and obj.get('底座埋深毫米',0)>19,(n,len(obj.data.polygons))
                assert sum('宽扇绿漆' in m.name for m in bpy.data.materials)>0
            hydrants=[o for o in scene.objects if o.name.startswith('室外消火栓 ')]
            assert len(hydrants)==3
            for o in hydrants:
                assert len(o.data.polygons)>2500 and o.get('栓体构造'),o.name
                corners=[o.matrix_world@v.co for v in o.data.vertices]
                low=min(p.z for p in corners)
                for p in corners:
                    if p.z>low+.0003:continue
                    q=paving.ray_cast((p.x,p.y,2),(0,0,-1),2.2)[0]
                    assert q is not None and abs(p.z-q.z)<.0013,(o.name,p[:])
            for o in [o for o in scene.objects if o.name.startswith('木条长椅 ')]:
                t=at_surface(o.name)
                for n in ('临街陶盆 · 错落盆沿与盆土','临街陶盆 · 月季雏菊和观叶植物','菜园与停车区之间的旧墙'):
                    assert not t.overlap(at_surface(n)),(o.name,n)
        if not imported:
            vs=[a.spaces.active for a in bpy.context.screen.areas if a.type=='VIEW_3D']
            assert vs and all(sp.region_3d.view_perspective=='PERSP' and not sp.lock_camera for sp in vs)
    if not imported:
        assert scene.camera.name==('细节 · 停车场与分类桶' if '旧路面与停车区' in stem else '参考图二 · 入口鸟瞰')
        assert bpy.data.collections['楼位占位 · 场地视图专用'].hide_render
        assert all(im.packed_file for im in bpy.data.images if im.users and im.source=='FILE')
    else:assert not any(n.startswith('预留楼座') for n in names)
    print('VERIFIED', 'GLB' if imported else 'BLEND','objects',len(names),'speed bumps',sum(n.startswith('黑黄减速带 ') for n in names),'new trees',sum(n.startswith('补植庭院乔木 ') for n in names),flush=True)

check_scene(False)
with glb.open('rb') as f:
    magic,version,size,js,kind=struct.unpack('<4sIIII',f.read(20))
    assert magic==b'glTF' and version==2 and size==glb.stat().st_size
    g=json.loads(f.read(js))
    assert all('bufferView' in image for image in g['images'])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(glb))
check_scene(True)
