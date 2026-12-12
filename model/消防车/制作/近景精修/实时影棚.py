# Cycles 保留离线摄影。用同一组灯位在视口以 EEVEE 实时预览。
sc.render.engine='CYCLES'
sc.cycles.preview_samples=18;sc.cycles.use_preview_denoising=True
sc.cycles.preview_denoising_start_sample=2
sc.cycles.samples=40
sc.cycles.device='GPU'
sc.eevee.taa_samples=24;sc.eevee.taa_render_samples=12;sc.eevee.use_taa_reprojection=True
sc.eevee.use_raytracing=False
sc.eevee.shadow_ray_count=1;sc.eevee.shadow_step_count=4
sc.eevee.shadow_resolution_scale=.65
sc.eevee.use_shadow_jitter_viewport=False
C=bpy.data.collections['棚拍｜不导出']
for o in C.objects:
 if o.type=='CAMERA':continue
 o.hide_set(False);o.hide_select=True
 if o.type=='LIGHT':
  o.data.use_shadow=True
  if o.name not in ('左柔光','右轮廓','长条柔光','尾灯箱','前围柔光','风挡侧反光','车头条灯','侧身长反光','门窗水平灯'):
   o.hide_set(True)
# 实时渲染专用的接地环境遮蔽，离线光线追踪使用原始漫反射。
m=material['棚面'];n=m.node_tree.nodes;link=m.node_tree.links.new
co=n.new('ShaderNodeTexCoord');co.object=bpy.data.objects['消防车｜行驶中心'];co.location=(-980,-600)
off=n.new('ShaderNodeVectorMath');off.operation='ADD';off.inputs[1].default_value=(8.01,3,0);off.location=(-750,-600)
scale=n.new('ShaderNodeVectorMath');scale.operation='MULTIPLY';scale.inputs[1].default_value=(1/12,1/6,0);scale.location=(-510,-600)
img=bpy.data.images.load(str(M/'贴图'/'精细表面'/'棚面环境遮蔽.png'));img.colorspace_settings.name='Non-Color';img.pack()
tex=n.new('ShaderNodeTexImage');tex.image=img;tex.extension='EXTEND';tex.location=(-290,-600)
flr=n.new('ShaderNodeBsdfDiffuse');flr.location=(320,-620)
mult=n.new('ShaderNodeVectorMath');mult.operation='SCALE';mult.inputs['Scale'].default_value=1.02;mult.location=(80,-620)
oo=n.new('ShaderNodeOutputMaterial');oo.target='EEVEE';oo.location=(650,-620)
link(co.outputs['Object'],off.inputs[0]);link(off.outputs[0],scale.inputs[0]);link(scale.outputs[0],tex.inputs[0])
link(tex.outputs[0],mult.inputs[0]);link(mult.outputs[0],flr.inputs[0]);link(flr.outputs[0],oo.inputs[0])
# 影棚远端渐亮，消除平面与白背景之间的硬分界。
center=n.new('ShaderNodeVectorMath');center.operation='ADD';center.inputs[1].default_value=(2,0,0);center.location=(-690,-1010)
radius=n.new('ShaderNodeVectorMath');radius.operation='LENGTH';radius.location=(-420,-1010)
fall=n.new('ShaderNodeMapRange');fall.interpolation_type='SMOOTHERSTEP';fall.location=(-180,-1010)
fall.inputs[1].default_value=5;fall.inputs[2].default_value=33;fall.inputs[4].default_value=1
far=n.new('ShaderNodeEmission');far.inputs[1].default_value=8.4;far.location=(130,-1010)
fade=n.new('ShaderNodeMixShader');fade.location=(620,-730);oo.location=(930,-710)
link(co.outputs['Object'],center.inputs[0]);link(center.outputs[0],radius.inputs[0]);link(radius.outputs[1],fall.inputs[0])
link(fall.outputs[0],fade.inputs[0]);link(flr.outputs[0],fade.inputs[1]);link(far.outputs[0],fade.inputs[2]);link(fade.outputs[0],oo.inputs[0])
exec((D/'预览光.py').read_text(encoding='utf-8-sig'))
studio(sc,[ob for ob in C.objects if ob.type=='LIGHT'])
# 实时棚面控制硬投影的占比，保留车轮接触阴影
ambient=n.new('ShaderNodeEmission');ambient.inputs[1].default_value=1.18;ambient.location=(210,-1340)
mix=n.new('ShaderNodeMixShader');mix.location=(442,-1220);mix.inputs[0].default_value=.72
link(mult.outputs[0],ambient.inputs[0]);link(flr.outputs[0],mix.inputs[1]);link(ambient.outputs[0],mix.inputs[2]);link(mix.outputs[0],fade.inputs[1])
for area in bpy.context.screen.areas:
 if area.type!='VIEW_3D':continue
 v=area.spaces.active;v.clip_end=1000;v.lock_camera=False
 v.overlay.show_overlays=False
 s=v.shading;s.show_object_outline=False;s.show_cavity=False
 s.type='MATERIAL';s.use_scene_world=True;s.use_scene_lights=True
 s.use_compositor='DISABLED'
 v.region_3d.view_perspective='PERSP';v.region_3d.view_distance=13.1
sc.frame_set(1)
for f in D.glob('*.py'):
 tx=bpy.data.texts.get(f.name)
 if tx:tx.clear();tx.write(f.read_text(encoding='utf-8-sig'))
 else:bpy.data.texts.load(str(f))
bpy.context.preferences.filepaths.save_version=0
sc.render.filepath='//../../images/消防车/近景精修/整车左前45度.png'
bpy.ops.wm.save_as_mainfile(filepath=str(M/'消防车精修.blend'),compress=True)
log('保存完成')
