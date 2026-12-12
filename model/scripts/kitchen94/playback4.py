from math import tau,sin,cos,pi
from mathutils import Vector
def setup_play(s):
    s.render.engine='BLENDER_EEVEE'
    s.view_settings.exposure=-1.26
    s.eevee.taa_render_samples=32
    s.eevee.taa_samples=8
    s.eevee.volumetric_tile_size='2'
    s.eevee.volumetric_samples=96
    s.eevee.use_volume_custom_range=True
    s.eevee.volumetric_start=.47
    s.eevee.volumetric_end=3.89
    s.eevee.volumetric_sample_distribution=.62
    s.eevee.use_volumetric_shadows=True
    s.eevee.volumetric_shadow_samples=6
    s.eevee.shadow_ray_count=1
    s.eevee.shadow_step_count=3
    s.eevee.use_taa_reprojection=False
    s.sync_mode='FRAME_DROP'
    s.frame_start=1;s.frame_end=289
    s.frame_preview_start=1;s.frame_preview_end=288;s.use_preview_range=True
    s.render.fps=24;s.render.fps_base=1
    s.camera=D.objects['02 • 炉火']
    s.frame_set(1)
def view4(area,eye,center,lens,mode):
    v=area.spaces.active
    v.clip_start=.009;v.clip_end=50;v.lens=lens
    v.lock_camera=False;v.lock_object=None;v.lock_cursor=False
    v.overlay.show_overlays=False;v.overlay.show_relationship_lines=False
    v.shading.color_type='TEXTURE'
    v.shading.show_object_outline=False
    v.show_gizmo=True
    v.show_region_ui=False;v.show_region_toolbar=False
    reg=v.region_3d;reg.view_perspective='PERSP'
    reg.view_rotation=(Vector(center)-Vector(eye)).to_track_quat('-Z','Y')
    reg.view_location=center;reg.view_distance=(Vector(center)-Vector(eye)).length
    v.shading.type='MATERIAL' if mode=='RENDERED' else mode
    if mode=='RENDERED':
        v.shading.use_scene_lights=True;v.shading.use_scene_world=True
        v.shading.use_scene_lights_render=True;v.shading.use_scene_world_render=True
    area.tag_redraw()
def layout4():
    views=[('Layout','烟火动画',(.112,-2.043,1.481),(1.442,-1.65,1.257),60),
           ('Modeling','门廊衣物',(-.094,-2.217,1.39),(-1.009,.1,1.342),87),
           ('Sculpting','入户门',(.72,-2.053,1.405),(.037,-4.786,1.136),54),
           ('UV Editing','挂具',(.805,-3.215,1.352),(1.538,-2.241,1.343),75),
           ('Texture Paint','全屋漫游',(.052,-4.639,1.102),(.017,-1.29,1.112),43)]
    for src,title,eye,pivot,lens in views:
        ws=D.workspaces.get(src) or D.workspaces.get(title)
        if not ws:continue
        ws.name=title
        for screen in ws.screens:
            for area in screen.areas:
                if area.type=='VIEW_3D':
                    view4(area,eye,pivot,lens,'RENDERED' if src in ['Layout','Modeling','Sculpting'] else 'SOLID')
def flow4():
    for a in D.objects:
        if a.type!='MESH' or not a.name.startswith(('火焰体积','油烟0')):continue
        base=Vector(a.location)
        # Renderable, driven by ordinary transform keys plus animated volume shaders.
        a.display_type='TEXTURED'
        a.visible_shadow=True
        m=a.active_material
        m.diffuse_color=(.9,.34,.048,.01) if a.name.startswith('火') else (.15,.14,.137,.015)
        for frame in range(1,290,3):
            u=((frame-1)%288)*tau/288
            if a.name.startswith('火'):
                mult=1+.074*sin(7*u)+.049*sin(13*u+.7)+.033*sin(17*u+1.1)
                a.scale=(1+.021*sin(11*u),1+.024*cos(9*u),mult)
                a.location=(base[0]+.006*sin(13*u),base[1]+.006*sin(8*u),base[2]+(mult-1)*.2085)
                a.keyframe_insert('scale',frame=frame,group='火舌伸缩')
                a.keyframe_insert('location',frame=frame,group='随热气偏移')
            else:
                j=int(a.name[-1]);q=.018+.005*j
                a.location=(base[0]+q*sin(3*u-j*.81)+q*.32*sin(7*u-j*1.32),base[1]+q*cos(4*u-j*.82),base[2]+.016*sin(5*u-j*.6))
                a.keyframe_insert('location',frame=frame,group='烟羽上升与横向漂移')
        a.animation_data.action.name=a.name+' · 12s'
        a.display_type='WIRE'
    S.frame_set(1)
    for ob in B.context.selected_objects:ob.select_set(False)
    a=next(a for a in D.objects if a.name.startswith('火焰体积'))
    B.context.view_layer.objects.active=a;a.select_set(True)
def surface_maps():
    for m in D.materials:
        if not m.node_tree:continue
        p=m.node_tree.nodes.get('Principled BSDF')
        if not p:continue
        ls=p.inputs[0].links
        if ls and ls[0].from_node.type=='TEX_IMAGE':m.node_tree.nodes.active=ls[0].from_node
    for a in list(D.objects):
        if a.type!='MESH' or a.data.uv_layers:continue
        d=a.data;uv=d.uv_layers.new(name='UVMap').data
        for f in d.polygons:
            i,j=[(1,2),(0,2),(0,1)][max(range(3),key=lambda k:abs(f.normal[k]))]
            for l in f.loop_indices:
                v=d.vertices[d.loops[l].vertex_index].co
                uv[l].uv=(v[i]+.5,v[j]+.5)
def lights4(s2=None):
    # Use separate lights for responsive preview without affecting Cycles shadows.
    if s2:
        for o in list(S.objects):
            if o.type!='LIGHT':continue
            src=o.users_collection[0];src.objects.unlink(o)
            s2.collection.objects.link(o)
            pv=o.copy();pv.data=o.data.copy();pv.name=o.name+' · 工作灯'
            S.collection.objects.link(pv)
            if o.name in ('天光','入口漫射','火光','门外走道透光','小窗漫射'):pv.data.use_shadow=False
    else:
        for o in S.objects:
            if o.type=='LIGHT' and o.name in ('天光','入口漫射','火光','门外走道透光','小窗漫射'):o.data.use_shadow=False
def native_scene():
    S.frame_set(1)
    s2=S.copy()
    s2.name='02 · 影视渲染 | Cycles'
    s2.camera=D.objects['01 • 全景'];s2.use_fake_user=True
    s2.render.engine='CYCLES';s2.cycles.samples=96
    s2.view_settings.exposure=-.98
    S.name='01 · 烟火动画 | EEVEE'
    lights4(s2);setup_play(S);layout4()
    D.texts['请先读我.txt'].write('\n\n门廊精修版\n默认场景为 EEVEE，顶部烟火动画标签是 3D 渲染视口，空格播放或暂停。若重开后进入实体显示，按 Z 选渲染。\n01 到 288 帧循环，24 fps。289 帧为重复端点。火焰体积和油烟对象既有位置关键帧也有材质内的湍流关键帧。\n切换到 02 影视渲染场景可以在同一批模型上使用 Cycles 和全屋相机。\n')
    print('Scenes',[(s.name,len(s.objects),s.render.engine) for s in D.scenes],flush=True)
    B.context.preferences.filepaths.save_version=0
    B.ops.file.pack_all()
    B.ops.wm.save_as_mainfile(filepath=str(out/(fn+'.blend')),compress=True)
if 'pack4' in sys.argv or 'sample4' in sys.argv:
    flow4()
    surface_maps()
    if 'pack4' in sys.argv:native_scene()
    if 'sample4' in sys.argv:
        lights4();setup_play(S)
        S.eevee.taa_render_samples=8
        S.render.resolution_x=720;S.render.resolution_y=540;S.render.resolution_percentage=100
        for i in [1,25,118,289]:
            S.frame_set(i)
            S.render.filepath=str(pic/('EEVEE检查%03d.png'%i));B.ops.render.render(write_still=True)
