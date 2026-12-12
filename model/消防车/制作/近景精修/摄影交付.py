C=collection('棚拍｜不导出')
group('地面',None)
box((0,0,-.055),(480,480,.11),floor)
flush()
sc.world=bpy.data.worlds.new('无缝影棚');sc.world.use_nodes=True
bg=sc.world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.72,.76,.84,1);bg.inputs[1].default_value=.4
nd=sc.world.node_tree.nodes;li=sc.world.node_tree.links.new
lp=nd.new('ShaderNodeLightPath');mix=nd.new('ShaderNodeMixRGB');mix.inputs[1].default_value=(.24,.249,.268,1);mix.inputs[2].default_value=(21,21,21,1)
env=nd.new('ShaderNodeTexEnvironment')
im=bpy.data.images.load(str(M/'贴图'/'工业库房.hdr'));im.pack();env.image=im
tc=nd.new('ShaderNodeTexCoord');mapping=nd.new('ShaderNodeMapping');mapping.inputs['Rotation'].default_value[2]=rad(34)
li(tc.outputs['Generated'],mapping.inputs['Vector']);li(mapping.outputs[0],env.inputs[0])
gain=nd.new('ShaderNodeVectorMath');gain.operation='SCALE';gain.inputs['Scale'].default_value=1.04
li(env.outputs[0],gain.inputs[0]);li(gain.outputs[0],mix.inputs[1])
li(lp.outputs['Is Camera Ray'],mix.inputs[0]);li(mix.outputs[0],bg.inputs[0])
nd=mats[floor].node_tree.nodes;li=mats[floor].node_tree.links.new;bs=nd.get('Principled BSDF')
dist=nd.new('ShaderNodeNewGeometry');r=nd.new('ShaderNodeVectorMath');r.operation='LENGTH';li(dist.outputs['Position'],r.inputs[0])
mp=nd.new('ShaderNodeMapRange');mp.inputs[1].default_value=5;mp.inputs[2].default_value=19;mp.inputs[4].default_value=6.54
li(r.outputs['Value'],mp.inputs[0]);bs.inputs['Emission Color'].default_value=(1,1,1,1);li(mp.outputs[0],bs.inputs['Emission Strength'])
lp=nd.new('ShaderNodeLightPath');mix=nd.new('ShaderNodeMixShader')
blk=nd.new('ShaderNodeBsdfDiffuse');blk.inputs[0].default_value=(.188,.182,.175,1)
li(lp.outputs['Is Camera Ray'],mix.inputs[0]);li(blk.outputs[0],mix.inputs[1]);li(bs.outputs[0],mix.inputs[2]);li(mix.outputs[0],nd.get('Material Output').inputs[0])
sc.render.engine='CYCLES';sc.cycles.sample_clamp_indirect=5;sc.cycles.samples=16;sc.cycles.use_denoising=True;sc.cycles.max_bounces=7;sc.cycles.transmission_bounces=6
if stage>=6:
 cg=bpy.data.node_groups.new('镜头微对比和灯芯散射','CompositorNodeTree')
 sc.compositing_node_group=cg
 cg.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
 rl=cg.nodes.new('CompositorNodeRLayers');rl.location=(-640,0)
 sharpen=cg.nodes.new('CompositorNodeFilter');sharpen.inputs['Type'].default_value='Diamond Sharpen';sharpen.inputs['Factor'].default_value=.032;sharpen.location=(-354,0)
 glare=cg.nodes.new('CompositorNodeGlare');glare.location=(-76,0)
 glare.inputs['Type'].default_value='Fog Glow';glare.inputs['Threshold'].default_value=8.8;glare.inputs['Strength'].default_value=.09;glare.inputs['Size'].default_value=.22
 output=cg.nodes.new('NodeGroupOutput');output.location=(220,0)
 cg.links.new(rl.outputs['Image'],sharpen.inputs['Image']);cg.links.new(sharpen.outputs[0],glare.inputs['Image']);cg.links.new(glare.outputs[0],output.inputs[0])
sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG'
sc.view_settings.exposure=-.04;sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
def light(name,pos,aim,w,h,power,col):
 data=bpy.data.lights.new(name,'AREA');data.energy=power*(.708 if name not in ('空中主光','空中轮廓','梯节长光','仰视柔光') else 1)
 if name in ('风挡侧反光','前围柔光','透窗补光') and hasattr(data,'specular_factor'):data.specular_factor=.055
 data.diffuse_factor=1.0;data.shape='RECTANGLE';data.size=w;data.size_y=h;data.color=col
 o=bpy.data.objects.new(name,data);C.objects.link(o);o.location=pos;o.rotation_euler=(V(aim)-V(pos)).to_track_quat('-Z','Y').to_euler()
light('左柔光',(-3,-5,8),(2,0,1.4),5,3.9,865,(1,.966,.925))
light('右轮廓',(4.1,3.5,8.4),(4,0,1.8),9,1.53,985,(.91,.96,1))
light('长条柔光',(5,-3,7),(5,0,1),8,.67,455,(1,1,1))
light('尾灯箱',(11,-2.8,6.5),(7,0,1.8),3,3,415,(1,.961,.912))
light('车头条灯',(-3,.25,5.9),(0,0,1.5),.56,3.8,205,(1,1,1))
light('侧身长反光',(7,-5,4.7),(2,-1,1.55),5,.32,89,(1,.976,.933))
light('车身轮廓线',(-.4,3.7,6.9),(2,0,2),.38,4.2,135,(1,1,1))
light('下围轮辋',(2,-6,.95),(3,0,.8),4.8,.49,101,(1,.94,.88))
light('前围柔光',(-5.8,-2.8,3.86),(.1,0,1.66),3.2,2.5,275,(1,.972,.956))
light('风挡侧反光',(-4.7,3.95,4.81),(.1,0,2.42),2.5,.46,41,(.86,.935,1))
light('透窗补光',(1.32,3.6,2.45),(.66,0,1.8),2.15,1.38,99,(1,.96,.925))
light('门窗水平灯',(6.1,-3.621,3.039),(1.12,-1.24,2.25),3.84,.083,26,(1,.998,.95))
light('窗顶灯带',(2.2,2.65,4.11),(.411,.15,1.72),3.59,.092,40,(1,1,.94))
camdata=bpy.data.cameras.new('产品摄影');cam=bpy.data.objects.new('左前参考机位',camdata);C.objects.link(cam);sc.camera=cam
def look(pos,aim,lens=76,ortho=0,shift=(0,0)):
 cam.location=pos;cam.rotation_euler=(V(aim)-V(pos)).to_track_quat('-Z','Y').to_euler()
 for ob in C.objects:
  if ob.type=='MESH':ob.hide_render=bool(ortho)
 camdata.type='ORTHO' if ortho else 'PERSP';camdata.lens=lens;camdata.shift_x,camdata.shift_y=shift
 if ortho:camdata.ortho_scale=ortho
def main():
 a=rad(44.7);d=20.49;target=V((3.973,0,1.773));look(target-V((d*cos(a),d*sin(a),0)),target,79,shift=(-.062,.027))
main()
for a in bpy.context.screen.areas:
 if a.type=='VIEW_3D':
  sp=a.spaces.active;sp.overlay.show_overlays=False;sp.lock_camera=False;sp.clip_end=1000
  sp.shading.type='SOLID';sp.shading.color_type='MATERIAL';sp.shading.show_cavity=True;sp.shading.cavity_type='WORLD'
  r=sp.region_3d;r.view_location=(3.72,0,2.021);r.view_distance=13.1;r.view_rotation=(V((1,1,-.284))).to_track_quat('-Z','Y');r.view_perspective='PERSP'
for o in C.objects:o.hide_set(True)
sc.frame_set(1)
def render(name,width=1400,height=788,samples=12):
 sc.render.resolution_x=width;sc.render.resolution_y=height;sc.cycles.samples=samples
 sc.render.filepath=str(out/(name+'.png'))
 bpy.ops.render.render(write_still=True)
out=I/'精细版' if stage==8 else I/('第一阶段' if stage==1 else '第'+str(stage)+'阶段')
out.mkdir(exist_ok=True,parents=True)
sc.render.resolution_x=1920;sc.render.resolution_y=1080
for f in D.glob('*.py'):bpy.data.texts.load(str(f))
for f in fonts.values():bpy.data.fonts.remove(f)
backup=D/'可恢复版本';backup.mkdir(exist_ok=True)
save=backup/('第%d阶段.blend'%stage) if stage<8 else (D/'材质装配基模.blend' if mode=='基模' else M/'消防车.blend')
if save.exists():shutil.copy2(save,backup/(save.stem+time.strftime('_%H%M%S')+'.blend'))
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(save),compress=True)
if mode not in ('保存','基模'):
 try:
  prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='CUDA'
  for dev in prefs.get_devices_for_type('CUDA'):dev.use=dev.type=='CUDA'
  sc.cycles.device='GPU'
 except:pass
 if mode=='处理器':sc.cycles.device='CPU'
 if mode=='开舱':
  sc.frame_set(553);main();camdata.lens=80.7;camdata.shift_x=-.042
  for ob in bpy.data.objects:
   if '门徽·' in ob.name or ob.name.startswith('救援字样'):ob.hide_render=True
  render('舱室自检',1672,941,18)
 elif mode not in ('调低','复拍'):render('左前试拍',1672,941,24)
 if stage==1:
  for name,pos,w,h,scale in [('正面',(-13,0,2),840,1000,5.05),('左侧',(3.8,-16,2),1640,830,10.05),('背面',(17,0,2),840,1000,5.05)]:
   look(pos,(3.8,0,2),ortho=scale);render(name,w,h,12)
 if stage==8 and mode in ('定稿','复拍','全图'):part('最终输出')
 if mode=='调低':
  code=(D/'最终输出.py').read_text(encoding='utf-8-sig')
  exec(code[:code.index('sc.frame_set(1)')]+code[code.index('sc.frame_set(766)'):code.index('sc.frame_set(1)',code.index('sc.frame_set(766)'))])
