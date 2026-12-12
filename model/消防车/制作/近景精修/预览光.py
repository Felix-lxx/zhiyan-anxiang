def studio(sc,lights):
 import bpy
 col=bpy.data.collections['棚拍｜不导出']
 sc.eevee.shadow_ray_count=2;sc.eevee.shadow_step_count=5;sc.eevee.shadow_resolution_scale=1
 sc.eevee.use_shadow_jitter_viewport=False;sc.eevee.taa_samples=64
 for ob in list(lights):
  if ob.hide_get():continue
  ob.hide_set(True)
  q=ob.copy();q.data=ob.data.copy();col.objects.link(q)
  q.name='预览反光·'+ob.name;q.data.name=q.name
  q.hide_render=True;q.hide_set(False);q.hide_select=True
  a=q.data;a.use_shadow=False
  a.diffuse_factor=.09;a.specular_factor=.83
  # 柔光大板提供连续反射。窄光源负责漫反射和投影。
  if ob.name not in ('左柔光','右轮廓','长条柔光','尾灯箱','前围柔光'):continue
  k=ob.copy();k.data=ob.data.copy();col.objects.link(k)
  k.hide_render=True;k.hide_set(False);k.hide_select=True
  k.name='预览投影·'+ob.name;k.data.name=k.name
  d=k.data;d.use_shadow=True;d.size=.17;d.size_y=.14;d.specular_factor=0.
  d.diffuse_factor=.77;d.shadow_filter_radius=2.5
