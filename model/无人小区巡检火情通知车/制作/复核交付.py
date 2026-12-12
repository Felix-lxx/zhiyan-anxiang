"""从磁盘重新打开工程，然后在干净场景中导入 GLB；核对米制尺寸、图像、网格与动画。"""
import bpy,bmesh,json,math,struct
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
base=Path(__file__).resolve().parents[1];name=base.name
glb=base/(name+'.glb')
sc=bpy.context.scene;report={}
frames=[1,45,119,145,174,205,269,307,337,369,432,455,495]
def geometry():
    deps=bpy.context.evaluated_depsgraph_get();low=np.full(3,np.inf);high=-low.copy();tri=0;mesh_count=0;no_mat=[];checked={};shape_issues=[];meshstats={}
    for obj in bpy.data.objects:
        if obj.type!='MESH' or any(c.name.startswith('90') for c in obj.users_collection):continue
        ob=obj.evaluated_get(deps);me=ob.data
        if not me.materials or any(m is None for m in me.materials):no_mat.append(obj.name)
        me.calc_loop_triangles();tri+=len(me.loop_triangles);mesh_count+=1
        co=np.zeros(len(me.vertices)*3,dtype='f');me.vertices.foreach_get('co',co);co=co.reshape((-1,3))
        mat=np.asarray(ob.matrix_world);pos=co@mat[:3,:3].T+mat[:3,3]
        low=np.minimum(low,pos.min(axis=0));high=np.maximum(high,pos.max(axis=0))
        if obj.data.name in checked:continue
        checked[obj.data.name]=1
        if obj.library:shape_issues.append(obj.name+' 使用外部库')
        if not np.isfinite(co).all():shape_issues.append(obj.name+' 坐标无效')
        tidx=np.empty(len(me.loop_triangles)*3,dtype=np.int32);me.loop_triangles.foreach_get('vertices',tidx);tp=co[tidx.reshape((-1,3))]
        area=np.linalg.norm(np.cross(tp[:,1]-tp[:,0],tp[:,2]-tp[:,0]),axis=1)*.5
        small=int((area<1.e-12).sum())
        if small:meshstats[obj.name]=small
    return {'网格物件数':mesh_count,'三角面数_含实例':tri,'最小坐标_m':low.tolist(),'最大坐标_m':high.tolist(),'尺寸_m':(high-low).tolist(),'空材质槽':no_mat,'异常数据':shape_issues,'低于1e-12平方米的微三角面':meshstats}
def integrity():
    sc=bpy.context.scene;deps=bpy.context.evaluated_depsgraph_get();issues={};tested=set()
    for o in sc.objects:
        if o.type!='MESH' or any(c.name.startswith('90') for c in o.users_collection) or o.data.name in tested:continue
        tested.add(o.data.name)
        if len(o.data.polygons)==1:continue # deliberately single-sided printed graphic
        mesh=o.evaluated_get(deps).data
        bm=bmesh.new();bm.from_mesh(mesh);edges=sum(not e.is_manifold for e in bm.edges);vol=bm.calc_volume(signed=True)
        if edges or vol<=0:issues[o.name]={'非流形边':edges,'体积':vol}
        bm.free()
    return issues
def snapshot(offset=0):
    sc=bpy.context.scene;res={}
    sel=[o for o in sc.objects if ('轮轴滚动' in o.name or '主销转向' in o.name or o.name.startswith('整车控制'))]
    for f in frames:
        sc.frame_set(f+offset)
        res[f]={o.name:np.array(o.matrix_world).tolist() for o in sel}
    sc.frame_set(1+offset)
    return res
def mesh_tree(ob,back):
    me=ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    mat=back@ob.matrix_world
    return BVHTree.FromPolygons([mat@v.co for v in me.vertices],[tuple(f.vertices) for f in me.polygons])
def min_ground():
    sc.frame_set(1)
    selected=[o for o in sc.objects if '四列交错' in o.name]
    zmin=[]
    for frame in frames:
        sc.frame_set(frame)
        for obj in selected:
            a=obj.matrix_world
            row=np.asarray(a[2])[:3]
            co=np.empty(len(obj.data.vertices)*3,np.float32)
            obj.data.vertices.foreach_get('co',co)
            zmin.append(float((co.reshape((-1,3))*row).sum(axis=1).min()+a.translation.z))
    sc.frame_set(1)
    return {'轮胎数':len(selected),'姿态数':len(frames),'最小高度_m':min(zmin),'最大高度_m':max(zmin)}
def clearance():
    sc.frame_set(1);obs=sc.objects;body=next(o for o in obs if o.name.startswith('整车控制'));out=[]
    guards=[o for o in obs if ('折面车壳' in o.name or '折线护翼' in o.name or '一体护翼' in o.name or '前防撞杠' in o.name or '防滑登车踏板' in o.name or '轮仓 ｜' in o.name or '前悬 ｜' in o.name or '悬架 ｜' in o.name or '前翼板 ｜' in o.name or '辅助灯座 ｜' in o.name or '灯座 ｜' in o.name)]
    blockers=[(o.name,mesh_tree(o,body.matrix_world.inverted())) for o in guards]
    tyres=[o for o in obs if '四列交错' in o.name or '充气胎体' in o.name or '包肩交错护块' in o.name]
    samples=sorted(set([1,132,136,141,145,199,279,286,292,298,303,307,353]+list(range(125,146))+list(range(274,308))+list(range(435,456))+list(range(146,270,7))+list(range(308,433,7))))
    report['前轮扫掠采样帧数']=len(samples)
    for frame in samples:
        sc.frame_set(frame);back=body.matrix_world.inverted()
        for w in tyres:
            if '前轮' not in w.name and frame!=1:continue
            wt=mesh_tree(w,back)
            for n,bt in blockers:
                c=len(wt.overlap(bt))
                if c:out.append([frame,w.name,n,c])
    sc.frame_set(1);return out
def images():
    return [{'图像':i.name,'内嵌':bool(i.packed_file),'像素':list(i.size)} for i in bpy.data.images if i.type=='IMAGE' and (i.packed_file or (i.source=='FILE' and i.filepath))]
report['Blender版本']=bpy.app.version_string
report['预览目录']=str(base.parents[1]/'images'/base.name)
report['车底与车顶说明']='前独立双叉臂、中后整体驱动桥。悬架按平路姿态建模。车顶装置分别以耳轴为原点，管线采用固定形态。'
sc.frame_set(1);report['工程']=geometry();report['实体网格复核']=integrity();report['工程贴图']=images()
report['胎面与轮眉、侧踏板、车体、前杠及悬架的相交采样']=clearance()
report['轮胎接地复核']=min_ground()
report['自由视角']=[{'视图':a.spaces.active.region_3d.view_perspective,'相机锁定':a.spaces.active.lock_camera} for a in bpy.context.screen.areas if a.type=='VIEW_3D']
report['贴图采样']={n.image.name:[n.extension,n.interpolation] for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image}
ref=snapshot()
with glb.open('rb') as stream:
    stream.seek(12);n,k=struct.unpack('<II',stream.read(8));doc=json.loads(stream.read(n))
a=doc['animations'][0];report['嵌入图像数']=len([i for i in doc.get('images',[]) if 'bufferView' in i])
report['材质通道']={m.get('name',''):list(m.get('pbrMetallicRoughness',{}))+list(k for k in m if k=='normalTexture') for m in doc['materials']}
report['GLB动画']={'名称':a['name'],'通道数':len(a['channels']),'首秒':min(doc['accessors'][s['input']]['min'][0] for s in a['samplers']),'末秒':max(doc['accessors'][s['input']]['max'][0] for s in a['samplers'])}
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene;sc.render.fps=24
bpy.ops.import_scene.gltf(filepath=str(glb),merge_vertices=False)
offset=int(round(report['GLB动画']['首秒']*24))-1
sc.frame_set(1+offset);report['重导GLB']=geometry();report['GLB贴图']=images();imp=snapshot(offset)
report['核对帧']=frames
errors={}
for f in frames:
    for n,mat in ref[f].items():
        if n not in imp[f]:errors[n]='缺少控制节点';continue
        a=np.asarray(mat);b=np.asarray(imp[f][n]);err=float(np.max(np.abs(a-b)))
        if err>4e-4:errors[f'{f} / {n}']=round(err,6)
report['姿态矩阵差异大于0.0004的采样']=errors
report['工程与导入的尺寸最大差_m']=max(abs(a-b) for a,b in zip(report['工程']['尺寸_m'],report['重导GLB']['尺寸_m']))
report['建模比例说明']='参考图没有尺寸标注。轮胎外径、车宽、车高、轴距及内部装配空间均按图中比例估算。'
report['行驶模型']='前轴双主销阿克曼转向，中后轴固定。六轮按行程和转弯半径滚动。实际轮胎侧向变形未模拟。'
report['UV说明']='丝印使用独立平面UV；其他表面采用面局部米制投影，微纹理按材质平铺。'
(base/'制作'/'交付复核.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('AUDIT',report['工程']['尺寸_m'],report['工程与导入的尺寸最大差_m'],len(errors),'contacts',len(report['胎面与轮眉、侧踏板、车体、前杠及悬架的相交采样']),flush=True)
