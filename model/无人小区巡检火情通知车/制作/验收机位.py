# 比照主图和局部图的机位。底部机位在渲染脚本中单独布灯。
def set_view(cam,eye,centre,focal):
    cam.location=eye
    aim(cam,centre)
    cam.data.lens=focal
set_view(headcam,(-3.52,-2.11,1.868),(-.24,0,1.791),80)
set_view(wheelcam,(-4.60,-2.58,.87),(-1.52,-.20,.643),70)
camera('近景 · 扩音器折弯托架',(-2.301,-1.789,1.593),(-.32,-.57,1.595),100)
camera('近景 · 车首喷雾器',(-3.758,-2.673,1.787),(-1.16,-.01,1.442),103)
camera('近景 · 双目云台',(-2.811,-1.84,1.618),(-.173,0,1.851),89)
camera('底盘 · 前悬与传动',(-2.71,-2.08,-5.27),(-.08,0,.493),38)
camera('底盘 · 正投影',(-.025,0,-5),(-.025,0,.400),44)
camera('近景 · 轮胎与减振',(-2.79,-2.67,.712),(-1.104,-.762,.496),51)
area('柔光板 · 底盘',(-2.0,-1.3,-2.2),(-.3,0,.4),330,3.8,1.1)
area('底盘 · 后桥侧光',(3.4,1.2,-1.6),(.9,0,.25),225,2.4,1.5)
for obj in studio.objects:
    if obj.name in ('柔光板 · 底盘','底盘 · 后桥侧光'):obj.hide_render=True
# Darken the lateral fill so the studio strip reads on the rolled steel.
bpy.data.lights['柔光箱 · 左前'].energy=494
bpy.data.lights['侧壁补光'].energy=190
bpy.data.lights['长条箱 · 车顶描边'].energy=400
area('前沿窄高光',(-4.56,-.70,2.77),(-.79,0,.93),85,3.3,.26)




# Confine the penumbra of the lens glare to the brightest lamp elements.
comp=bpy.data.node_groups.new('影棚 ｜ 前大灯轻微镜内散射','CompositorNodeTree')
sc.compositing_node_group=comp
comp.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
src=comp.nodes.new('CompositorNodeRLayers')
# Use only the emitters for the small-lens scatter. No halo from the white floor/sky.
surface_pass=sc.view_layers[0].aovs.add()
surface_pass.name='车灯光芯'
surface_pass.type='COLOR'
for name,weight,shade in [('辅助灯 · 高亮芯片',4.34,(1,.98,.90)),('辅助灯 · 混光透镜',2.25,(1,.98,.90)),
        ('灯具 ｜ LED投射核心',1.37,(.86,.96,1)),('灯具 ｜ 聚光区',.47,(.86,.96,1)),
        ('灯具 ｜ 日行灯乳白光导',.19,(.86,.96,1)),('侧标灯 · 橙光灯芯',.9,(1,.47,.08))]:
    mat=bpy.data.materials[name]
    tap=mat.node_tree.nodes.new('ShaderNodeOutputAOV')
    tap.location=(90,-450);tap.aov_name=surface_pass.name
    tap.inputs[0].default_value=(*[v*weight for v in shade],1)
comp.nodes.remove(src)
src=comp.nodes.new('CompositorNodeRLayers')
src.location=(-560,0)
last=src.outputs['Image']
for j,(size,strength) in enumerate([(14,.63),(36,.34)]):
    halo=comp.nodes.new('CompositorNodeBlur')
    halo.name='光学柔化'+str(j);halo.location=(-300,-190-j*210)
    halo.inputs['Size'].default_value=(size,size)
    comp.links.new(src.outputs['车灯光芯'],halo.inputs['Image'])
    ad=comp.nodes.new('ShaderNodeMix');ad.data_type='RGBA';ad.blend_type='ADD'
    ad.location=(-75+225*j,90)
    ad.inputs[0].default_value=strength
    comp.links.new(last,ad.inputs[6]);comp.links.new(halo.outputs[0],ad.inputs[7])
    last=ad.outputs[2]
out=comp.nodes.new('NodeGroupOutput')
out.location=(410,0);comp.links.new(last,out.inputs['Image'])
camera('车头 · 参考近景',(-7.73,-5.92,1.70),(-1.20,-.018,.808),131)
camera('局部 · 前悬与雾灯',(-7.745,-5.567,1.364),(-1.584,-.401,.491),322)
camera('局部 · 左前大灯',(-5.728,-3.784,1.585),(-1.622,-.563,.961),173)
area('底部银色反光板',(-3.03,-.34,.45),(-1.08,-.42,.447),16,2.30,.26)
area('前侧描边',(-2.93,-3.98,2.40),(-1.08,-.43,.987),62,2.60,.53)
area('肩线反射带',(.08,3.42,5.48),(-1.08,-.30,1.10),115,4.80,.62)

area('轮毂窄光',(-.96,-3.2,1.31),(-1.22,-.75,.50),52,1.42,.35)
area('轮桥斜光',(-3.67,.94,.95),(-1.23,-.49,.39),24,.87,1.65)
area('压顶大柔光',(-.13,.03,5.35),(0,0,0),135,5.8,5.5)
camera('车头 · 正面装配',(-8.1,0,.88),(-1.28,0,.811),99)
