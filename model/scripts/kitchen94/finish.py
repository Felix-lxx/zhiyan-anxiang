if 'package' in sys.argv:
    S.camera=main
    for material in D.materials:
        if not material.node_tree:continue
        nodes=material.node_tree.nodes
        p=nodes.get('Principled BSDF')
        if not p:continue
        link=p.inputs['Base Color'].links
        for nod in nodes:nod.select=False
        active=link[0].from_node if link and link[0].from_node.type=='TEX_IMAGE' else p
        active.select=True
        nodes.active=active
    # all objects have a first UV set, including solid-color groups
    for a in list(D.objects):
        if a.type!='MESH' or a.data.uv_layers:continue
        d=a.data;uv=d.uv_layers.new(name='UVMap').data
        for f in d.polygons:
            i,j=[(1,2),(0,2),(0,1)][max(range(3),key=lambda k:abs(f.normal[k]))]
            for l in f.loop_indices:
                v=d.vertices[d.loops[l].vertex_index].co
                uv[l].uv=(v[i]+.5,v[j]+.5)
    fn='南巷厨房_1994'
    # Two view layers for the same scene
    firelayer=B.context.view_layer
    firelayer.name='01 起火 | Fire'
    clean=S.view_layers.new('02 日常 | Day')
    for c in (fx,smokec):clean.layer_collection.children[c.name].exclude=True
    clean.use=False
    root['重建依据']='参考图多视角复原。米制，净宽 3.12、进深 4.83、净高 2.78 均为视图估算。'
    root['正面']='从入口看向 +Y，右侧为灶台。'
    S.cycles.samples=64;S.cycles.adaptive_threshold=.045
    S.render.resolution_x=1600;S.render.resolution_y=1200;S.render.resolution_percentage=100
    S.render.filepath='//厨房渲染.png'
    for screen in D.screens:
        for a in screen.areas:
            if a.type=='VIEW_3D':
                v=a.spaces.active;v.clip_start=.01;v.clip_end=150;v.overlay.show_overlays=False;v.overlay.show_extras=False;v.overlay.show_relationship_lines=False
                v.shading.type='SOLID';v.shading.color_type='TEXTURE'
                v.shading.light='STUDIO';v.shading.show_cavity=True;v.shading.cavity_type='WORLD'
                v.shading.show_specular_highlight=True
                v.region_3d.view_perspective='CAMERA';v.region_3d.view_camera_zoom=10
                v.region_3d.view_distance=3.05;v.region_3d.view_location=(0,-1.59,1.16)
    S.name='南巷厨房 · 12s'
    D.texts.new('请先读我.txt').write('南巷厨房 1994\n场景以米为单位，整体根据图像估测。无人物，窗外留白。\nF12 渲染火灾静帧。关闭集合 08 和 09 的相机图标即可渲染日常状态，09b 仅用于 GLB。\n火焰、烟雾为程序化体积动画，时间轴 1 至 289 帧，共 12 秒，24 fps。第 289 帧为第 1 帧的重复端点。连续导出视频用 1 至 288。\n相机 01 主视角、02 锅灶、03 餐区、04 绑带、05 灶墙、06 调料、07 水壶和饭锅、08 餐桌、09 绿萝、10 钢窗、11 柜脚与布巾、12 菜袋、13 六月挂历、14 漏勺与铲斜视、15 挂具正视。\nGLB 使用分层半透明烟与发光火焰网格，体积和布光呈现依赖查看器。')
    B.context.preferences.filepaths.save_version=0
    B.ops.file.pack_all()
    B.ops.wm.save_as_mainfile(filepath=str(out/(fn+'.blend')),compress=True)
    print('PACKED SOURCE',flush=True)
    # Re-route native film and leaf shaders to glTF-compatible core materials on export only
    for k in ['绿萝叶'+str(i) for i in range(6)]+['半透聚乙烯','内折','封口边']:
        mt=mats[k];nt=mt.node_tree;p=nt.nodes.get('Principled BSDF')
        nt.links.new(p.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])
        if not k.startswith('绿萝'):
            p.inputs['Alpha'].default_value=mt.diffuse_color[3]
            mt.surface_render_method='BLENDED'
    faux.hide_viewport=False;faux.hide_render=False
    smokec.hide_viewport=True
    for a in list(D.objects):
        if a.type=='LIGHT' and a.data.type=='AREA':
            a.data.type='POINT';a.data.energy*=.59;a.data.shadow_soft_size=.54
        if a.name.startswith('烟缕'):
            # keep smoke cards within ceiling in portable version
            a.location.z=min(a.location.z,1.214)
    B.context.view_layer.update()
    S.view_layers.remove(clean)
    B.ops.export_scene.gltf(filepath=str(out/(fn+'.glb')),export_format='GLB',export_apply=True,export_cameras=True,export_lights=True,export_animations=True,export_frame_range=True,export_animation_mode='SCENE',export_force_sampling=True,export_morph=True,export_optimize_animation_size=True,export_extras=True,use_visible=True,export_image_format='AUTO',export_yup=True,export_materials='EXPORT')
    print('FINISHED GLB',flush=True)
