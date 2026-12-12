"""温和的分区磨耗。颜色、法线、粗糙度和金属度通道共用米制 UV。"""
import numpy as np
def apply_surface_maps():
    satin=material('设备外框 · 黑镍','303033',.38,.63)
    tube=material('护杠 · 经磨耗的发黑钢','373735',.40,.64)
    linkage=material('前桥 ｜ 经磨耗的锌铝镀层','60605c',.46,.63)
    pan_steel=material('前桥 ｜ 下护板冲压钢','514e4a',.44,.71)
    for obj in list(chassis.objects):
        if '上下三角叉臂' in obj.name or '前下护板' in obj.name:
            for i,m in enumerate(obj.data.materials):
                if m==steel:obj.data.materials[i]=pan_steel if '前下护板' in obj.name else linkage
    groups=[
        (linkage,'叉臂镀层',.3584,.3584,.83),
        (pan_steel,'深灰护底',.471,.471,.81),
        (red,'翼板消防红',2.048,1.28,.56),
        (graph,'石墨舱板',2.048,1.28,.77),
        (deck,'机盖灰漆',1.037,1.037,.79),
        (satin,'设备黑镍',.532,.532,1.0),
        (rail,'设备黑镍',.532,.532,.92),
        (tube,'防撞管钢',.522,.522,.82),
        (fend,'耐磨轮眉',1.014,.507,1.0),
        (dark,'底盘黑钢',.85,.85,1.1),
        (iron,'铸铁壳',.553,.553,.83),
        (steel,'磨砂合金',.44,.44,.94),
        (wheelmetal,'轮圈铸钢',.407,.407,1.1),
        (rubber,'硫化胎侧',.635,.635,1.12),
        (blockrub,'越野胎块',.533,.533,1.22)]
    size={}
    for mat,label,wu,wv,strength in groups:
        nt=mat.node_tree
        bs=nt.nodes.get('Principled BSDF')
        def node(kind,location):
            o=nt.nodes.new(kind);o.location=location;return o
        for n in list(nt.nodes):
            if n.type=='TEX_IMAGE':nt.nodes.remove(n)
        def bitmap(channel,position,linear):
            im=bpy.data.images.load(str(TEX/(label+'_'+channel+'.png')),check_existing=True)
            if linear:im.colorspace_settings.name='Non-Color'
            if not im.packed_file:im.pack()
            tex=node('ShaderNodeTexImage',position)
            tex.image=im;tex.label=channel;tex.width=280
            return tex.outputs['Color']
        link=nt.links.new
        link(bitmap('底色',(-790,460),False),bs.inputs['Base Color'])
        split=node('ShaderNodeSeparateColor',(-380,120))
        link(bitmap('粗糙度金属度',(-790,100),True),split.inputs['Color'])
        link(split.outputs['Green'],bs.inputs['Roughness'])
        link(split.outputs['Blue'],bs.inputs['Metallic'])
        normal=node('ShaderNodeNormalMap',(-390,-220))
        normal.inputs['Strength'].default_value=strength
        link(bitmap('法线',(-790,-265),True),normal.inputs['Color'])
        link(normal.outputs['Normal'],bs.inputs['Normal'])
        size[mat]=(wu,wv)
    # The local tangent projection keeps brushed finishes locked to each wheel and each moving assembly.
    visited=set()
    for obj in sc.objects:
        if obj.type!='MESH' or obj.data in visited:continue
        me=obj.data;visited.add(me)
        if not me.uv_layers or not len(me.polygons) or not me.materials:continue
        if obj.name.startswith(('前防撞杠','前杠','保险杠','绞盘','后保险杠','牵引','拖耳')) or '防撞' in obj.name:
            for i,m in enumerate(me.materials):
                if m==rail:me.materials[i]=tube
        if equip in obj.users_collection:
            for i,m in enumerate(me.materials):
                if m==graph:me.materials[i]=satin
        if not any(m in size for m in me.materials):continue
        # Existing texture frame axes are orthogonal to each face. Scale by real-world tile size.
        layer=me.uv_layers.active
        uv=np.empty((len(me.loops),2),np.float32)
        layer.data.foreach_get('uv',uv.ravel())
        count=len(me.polygons)
        slots=np.empty(count,np.int32);me.polygons.foreach_get('material_index',slots)
        lengths=np.empty(count,np.int32);me.polygons.foreach_get('loop_total',lengths)
        indices=np.repeat(slots,lengths)
        offset=np.array([.46,.52],dtype='f')
        for idx,m in enumerate(me.materials):
            if m not in size:continue
            mask=indices==idx
            uv[mask]=uv[mask]/(3*np.array(size[m]))+offset
        if any(m in (red,graph) for m in me.materials) and (hull in obj.users_collection or rear in obj.users_collection):
            for poly in me.polygons:
                m=me.materials[poly.material_index]
                if m not in (red,graph) or abs(poly.normal.z)>.72:continue
                u,v,n=axes(poly.normal)
                for j in poly.loop_indices:
                    p=obj.matrix_world@me.vertices[me.loops[j].vertex_index].co
                    uv[j]=(p.dot(u)/2.048+.46,(p.z-.32)/1.28)
        layer.data.foreach_set('uv',uv.ravel())
    # The original two grain maps are superseded by the full surface sets above.
    for im in list(bpy.data.images):
        if im.users==0 and im.name in ('轮眉耐磨涂层.png','轮胎橡胶与微尘.png'):bpy.data.images.remove(im)
bpy.context.view_layer.update()
apply_surface_maps()



# Keep bevels below the smallest local feature, including the bolt recesses on the optical head.
for obj in sc.objects:
    if equip not in obj.users_collection:continue
    mod=obj.modifiers.get('加工圆角')
    if not mod:continue
    for _ in range(8):
        if smallest_triangle(obj)>1.e-12:break
        mod.width*=.54
