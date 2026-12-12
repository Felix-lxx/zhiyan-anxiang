# Correct stochastic alpha coverage in real-time views. Preserve the packed Cycles lighting and actions.
from pathlib import Path
import sys,bpy as B
from mathutils import Vector
from collections import Counter
base=Path(__file__).resolve().parent
exec((base/'dining5.py').read_text('utf-8-sig'))
fn='南巷厨房_1994_餐区降噪.blend'
uvname='漆皮磨损'
def lacquer(j):
    m=D.materials['红木'].copy();m.name='旧红木 · 实色磨损 '+str(j)
    nt=m.node_tree;p=nt.nodes.get('Principled BSDF')
    im=next(a.image for a in D.materials['划痕'+str(j)].node_tree.nodes if a.type=='TEX_IMAGE')
    uv=nt.nodes.new('ShaderNodeUVMap');uv.uv_map=uvname;uv.location=(-1520,810)
    chips=nt.nodes.new('ShaderNodeTexImage');chips.image=im;chips.location=(-1300,820);chips.extension='EXTEND'
    chips.label='漆膜剥落与露木'
    nt.links.new(uv.outputs[0],chips.inputs[0])
    amt=nt.nodes.new('ShaderNodeMath');amt.operation='MULTIPLY';amt.location=(-939,745);amt.inputs[1].default_value=.75
    nt.links.new(chips.outputs[1],amt.inputs[0])
    mix=nt.nodes.new('ShaderNodeMixRGB');mix.location=(-280,649);mix.label='旧漆实色层'
    orig=p.inputs[0].links[0].from_socket
    nt.links.new(amt.outputs[0],mix.inputs[0]);nt.links.new(orig,mix.inputs[1]);nt.links.new(chips.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],p.inputs[0])
    dull=nt.nodes.new('ShaderNodeMath');dull.operation='MULTIPLY_ADD';dull.location=(-280,370);dull.inputs[1].default_value=.28;dull.inputs[2].default_value=.415
    nt.links.new(amt.outputs[0],dull.inputs[0]);nt.links.new(dull.outputs[0],p.inputs['Roughness'])
    nt.nodes.active=orig.node
    return m
def wear():
    mats=[lacquer(j) for j in range(5)]
    decals=[o for o in S.objects if o.name.startswith('露木') and o.type=='MESH' and o.active_material.name.startswith('划痕')]
    assert len(decals)==598
    used=set()
    for decal in decals:
        parent=decal.parent;d=parent.data;quad=decal.data
        assert parent.type=='MESH' and d.users==1 and len(quad.polygons)==1
        loc=[decal.matrix_local@v.co for v in quad.vertices]
        idx=[min(d.vertices,key=lambda v:(v.co-co).length_squared).index for co in loc]
        assert len(set(idx))==4 and max((loc[k]-d.vertices[n].co).length for k,n in enumerate(idx))<.00025
        face=next(p for p in d.polygons if set(p.vertices)==set(idx))
        assert (parent.name,face.index) not in used
        used.add((parent.name,face.index))
        extra=d.uv_layers.get(uvname)
        if extra is None:
            extra=d.uv_layers.new(name=uvname)
            d.uv_layers.active_index=0
            d.uv_layers[0].active_render=True
        coords={idx[l.vertex_index]:quad.uv_layers.active.data[l.index].uv for l in quad.loops}
        for k in face.loop_indices:extra.data[k].uv=coords[d.loops[k].vertex_index]
        m=mats[int(decal.active_material.name[-1])]
        if m.name not in d.materials:d.materials.append(m)
        face.material_index=d.materials.find(m.name)
    B.data.batch_remove(ids=decals)
    print('Replaced decals with opaque surface color',len(used),'faces on',len(set(a for a,b in used)),'wood parts',flush=True)
def glass():
    for m in D.materials:
        if not m.node_tree: continue
        if m.name in ('玻璃','杯','绿玻璃','褐玻璃','青玻璃','白玻璃','黄玻璃','老玻璃','蒜膜','燃气','封口边','内折','半透聚乙烯','火舌','cloud'):
            m.surface_render_method='BLENDED'
            m.use_transparency_overlap=True
    e=S.eevee
    e.taa_samples=32
    e.taa_render_samples=64
    e.use_taa_reprojection=True
    e.use_shadow_jitter_viewport=False
    for a in D.scenes:
        a.cycles.use_preview_denoising=True
        a.cycles.use_denoising=True
        a.cycles.preview_samples=48
        a.cycles.preview_denoising_start_sample=2
    print('Blended',[(m.name,m.surface_render_method) for m in D.materials if m.surface_render_method=='BLENDED'],flush=True)
def preview_materials():
    # Keep transmission for Cycles. In Eevee use continuous alpha compositing
    # plus dielectric specular reflection without stochastic transmission.
    for m in D.materials:
        if not m.node_tree:continue
        nt=m.node_tree;ns=nt.nodes
        p=ns.get('Principled BSDF')
        if not p:continue
        old=nt.get_output_node('ALL')
        if not old:continue
        leaf=m.name.startswith('绿萝叶')
        liquid=m.name in ('酒液','醋液','辣酱','菜油','酱汁')
        bottle=m.name in ('绿玻璃','褐玻璃','青玻璃','白玻璃','黄玻璃')
        if not (leaf or liquid or bottle or m.name=='杯'):continue
        old.target='CYCLES'
        op=ns.new('ShaderNodeOutputMaterial');op.location=old.location+Vector((0,-1080));op.target='EEVEE'
        op.label='实时预览 · 连续透明'
        surf=ns.new('ShaderNodeBsdfPrincipled');surf.location=op.location-Vector((370,0));surf.label='EEVEE · 低噪玻璃' if not leaf else 'EEVEE · 叶片'
        for a,b in zip(p.inputs,surf.inputs):
            if a.is_linked:nt.links.new(a.links[0].from_socket,b)
            elif hasattr(a,'default_value'):b.default_value=a.default_value
        surf.inputs['Transmission Weight'].default_value=0.
        surf.inputs['Subsurface Weight'].default_value=0.
        if leaf:
            nt.links.new(p.inputs[0].links[0].from_socket,surf.inputs['Emission Color'])
            surf.inputs['Emission Strength'].default_value=.095
        if liquid:
            surf.inputs['Roughness'].default_value=.182
        if bottle:
            surf.inputs['Coat Weight'].default_value=.32
            surf.inputs['Coat Roughness'].default_value=.23
        if m.name=='杯':
            surf.inputs['Alpha'].default_value=.169
            surf.inputs['Coat Weight'].default_value=.24
        nt.links.new(surf.outputs[0],op.inputs['Surface'])
        op.is_active_output=True
        assert nt.get_output_node('CYCLES')==old and nt.get_output_node('EEVEE')==op, m.name
    light=D.lights.new('餐区漫反射 · 预览','AREA')
    light.energy=13.0;light.shape='RECTANGLE';light.size=1.12;light.size_y=1.54
    light.color=(1,.889,.756);light.use_shadow=False
    soft=D.objects.new(light.name,light);S.collection.objects.link(soft)
    soft.location=(.13,-2.701,1.78)
    soft.rotation_euler=(Vector((-1.23,-3.15,1.146))-soft.location).to_track_quat('-Z','Y').to_euler()
def orient(area,eye,focus,lens):
    sp=area.spaces.active;v=sp.region_3d
    v.view_perspective='PERSP';sp.lock_camera=False;sp.clip_start=.01;sp.clip_end=50
    v.view_rotation=(Vector(focus)-Vector(eye)).to_track_quat('-Z','Y')
    v.view_location=focus;v.view_distance=(Vector(focus)-Vector(eye)).length
    sp.lens=lens;sp.overlay.show_overlays=False;sp.show_region_toolbar=False;sp.show_region_ui=False
    sp.shading.type='MATERIAL';sp.shading.use_scene_world=True;sp.shading.use_scene_lights=True
    sp.shading.use_scene_lights_render=True;sp.shading.use_scene_world_render=True
def setup():
    # Keep the timeline on both primary inspection tabs.
    room=D.workspaces['烟火动画']
    fire=D.workspaces['门廊衣物']
    hall=D.workspaces['入户门']
    entry=D.workspaces['Shading']
    room.name='餐区验收';fire.name='烟火动画';hall.name='门廊衣物';entry.name='入户门'
    for ws,eye,focus,lens in [(room,(1.007,-2.758,1.123),(-1.124,-2.596,.997),47.5),
          (fire,(.112,-2.043,1.481),(1.442,-1.65,1.257),60),
          (hall,(-.094,-2.217,1.39),(-1.009,.1,1.342),87),
          (entry,(.72,-2.053,1.405),(.037,-4.786,1.136),54)]:
        for scr in ws.screens:
            for area in scr.areas:
                if area.type=='VIEW_3D':orient(area,eye,focus,lens)
    S.frame_set(1)
    S.frame_preview_start=1;S.frame_preview_end=288;S.use_preview_range=True
    S.sync_mode='FRAME_DROP'
    D.texts['请先读我.txt'].write('\n餐区降噪版\n餐区验收和烟火动画都可在渲染视图中自由移动，空格可播放或暂停。木制家具的漆膜磨损通过第二套 UV 控制。玻璃、瓶罐及杯子的半透明表面已切换为混合透明。\n')
    B.context.preferences.filepaths.save_version=0
    B.ops.wm.save_as_mainfile(filepath=str(out/fn),compress=True)
wear();glass();preview_materials()
B.context.view_layer.update()
if 'save5' in sys.argv:setup()
if 'test5' in sys.argv:
    dining('优化单帧')
    shot('瓶罐检查',(.56,-1.246,1.228),(1.409,-.713,1.005),47,15,1,968)
    shot('播放单帧',(-.032,-2.004,1.541),(1.52,-1.57,1.266),31,75,1,1000)
    dining('优化预览',24)
    shot('餐桌小瓶',(-.352,-1.928,1.065),(-1.146,-1.947,.837),62,1,1,984)
