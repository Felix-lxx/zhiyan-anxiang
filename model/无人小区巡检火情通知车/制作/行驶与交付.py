# Coordinated low-speed manoeuvres. Integrate at the tandem bogie centre, with Ackermann steering and distinct wheel speeds.
sc.frame_start=1;sc.frame_end=495;sc.sync_mode='FRAME_DROP'
bogie=(AX[1]+AX[2])/2; wb=bogie-AX[0]
def ease(t):return t*t*(3-2*t)
def ramp(f,a,b):return ease(max(0,min(1,(f-a)/(b-a))))
def displacement(f):
    return sum(d*ramp(f,a,b) for a,b,d in [(1,45,1.65),(51,119,-2.75),(147,205,2.55),(211,269,-2.55),(311,369,2.55),(374,432,-2.55),(459,495,1.10)])
def steer_angle(f):
    return radians(29)*(ramp(f,125,145)-2*ramp(f,274,307)+ramp(f,435,455))
poses={};yaw=0;cx=bogie;cy=0;rolling={(k,s):0 for k,s,_ in rollers}
for f in range(1,sc.frame_end+1):
    ds=displacement(f)-displacement(max(1,f-1));ang=steer_angle(f);curv=math.tan(ang)/wb;dyaw=ds*curv
    cx-=ds*cos(yaw+dyaw/2);cy-=ds*sin(yaw+dyaw/2);yaw+=dyaw
    root.location=(cx-bogie*cos(yaw),cy-bogie*sin(yaw),.00023);root.rotation_euler.z=yaw
    root.keyframe_insert('location',frame=f,group='车体位移');root.keyframe_insert('rotation_euler',index=2,frame=f,group='车体航向')
    for s,o in steering:
        o.rotation_euler.z=math.atan2(wb*curv,1+s*(TRACK-.079)*curv)
        o.keyframe_insert('rotation_euler',index=2,frame=f,group='阿克曼转向')
    for k,s,o in rollers:
        # Fixed tandem tyres accommodate the slight lateral scrub of a real three-axle chassis.
        ratio=1+s*TRACK*curv
        if k==0:ratio=math.hypot(ratio,(AX[k]-bogie)*curv)
        rolling[k,s]-=ds*ratio/R
        o.rotation_euler.y=rolling[k,s];o.keyframe_insert('rotation_euler',index=1,frame=f,group='轮轴滚动')
for o in [root]+[o for _,o in steering]+[o for _,_,o in rollers]:
    act=o.animation_data.action;act.name='行驶演示 · '+o.name
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for key in fc.keyframe_points:key.interpolation='LINEAR'
for f,t in [(1,'① 直行前进'),(51,'② 直线倒车'),(125,'③ 左打方向'),(147,'左转前进'),(211,'沿弧线回退'),(274,'④ 向右打方向'),(311,'右转前进'),(374,'沿弧线回退'),(435,'回正'),(459,'直行归位')]:
    sc.timeline_markers.new(t,frame=f)
root['型号']='FP-U06'
root['尺寸说明']='整车按多视图比例估算；车轮外径 0.784 m；前中轴距 1.630 m；中后轴距 0.830 m。'
root['动画说明']='24 fps · 1–495 帧。前进、后退、左转、右转、回正归位。前轴双主销单独转向，中、后轴固定。'
sc.frame_set(1);bpy.context.view_layer.update()
# Product studio. Hidden in the modelling viewport, available to offline cameras.
floorMat=material('影棚 · 暖灰白地台','e3e3e1',.81)
block('影棚地台',(0,0,-.060),(200,200,.120),floorMat,studio,bev=0)
world=bpy.data.worlds.new('中性柔光环境');world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.56,.60,.66,1)
world.node_tree.nodes['Background'].inputs[1].default_value=.27;sc.world=world
# Studio falloff: keep the tyre contact patch under real studio lighting and lift the distant sweep.
fn=floorMat.node_tree.nodes;fl=floorMat.node_tree.links
geo=fn.new('ShaderNodeNewGeometry');length=fn.new('ShaderNodeVectorMath');length.operation='LENGTH'
fl.new(geo.outputs['Position'],length.inputs[0])
fade=fn.new('ShaderNodeMapRange');fade.inputs['From Min'].default_value=2.3;fade.inputs['From Max'].default_value=12.0;fade.interpolation_type='SMOOTHERSTEP'
fl.new(length.outputs['Value'],fade.inputs['Value'])
em=fn.new('ShaderNodeEmission');em.inputs['Color'].default_value=(1,1,1,1);em.inputs['Strength'].default_value=3
mix=fn.new('ShaderNodeMixShader');camera_ray=fn.new('ShaderNodeLightPath');mask=fn.new('ShaderNodeMath');mask.operation='MULTIPLY';fl.new(camera_ray.outputs['Is Camera Ray'],mask.inputs[0]);fl.new(fade.outputs['Result'],mask.inputs[1]);fl.new(mask.outputs[0],mix.inputs[0]);fl.new(fn.get('Principled BSDF').outputs[0],mix.inputs[1]);fl.new(em.outputs[0],mix.inputs[2]);fl.new(mix.outputs[0],fn.get('Material Output').inputs['Surface'])
wn=world.node_tree.nodes;wl=world.node_tree.links
rays=wn.new('ShaderNodeLightPath');back=wn.new('ShaderNodeBackground');back.inputs['Color'].default_value=(1,1,1,1);back.inputs['Strength'].default_value=3
wm=wn.new('ShaderNodeMixShader');wl.new(rays.outputs['Is Camera Ray'],wm.inputs[0]);wl.new(wn.get('Background').outputs[0],wm.inputs[1]);wl.new(back.outputs[0],wm.inputs[2]);wl.new(wm.outputs[0],wn.get('World Output').inputs[0])


def aim(obj,target):
    obj.rotation_euler=(V(target)-obj.location).to_track_quat('-Z','Y').to_euler()
def area(name,pos,target,power,size,size_y):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='RECTANGLE';d.size=size;d.size_y=size_y
    o=bpy.data.objects.new(name,d);studio.objects.link(o);o.location=pos;aim(o,target)
area('柔光箱 · 左前',(-4.3,-3.6,6.4),(0,0,.9),840,5.4,3.1)
area('灯带 · 右前轮廓',(-2.7,3.6,4.1),(-.7,0,1),310,4.2,2.0)
area('长条箱 · 车顶描边',(3.2,1.8,5.0),(.5,0,1.1),900,4.4,2.1)
area('侧壁补光',(1.3,-4.4,2.6),(.6,0,.9),140,3.5,1.6)
def camera(name,pos,target,focal):
    d=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,d);studio.objects.link(o);o.location=pos;aim(o,target);d.lens=focal;d.clip_start=.035;return o
hero=camera('全貌 · 左前三分之四',(-9.14,-6.91,1.54),(-.251,0,1.024),82.0)
rearcam=camera('全貌 · 右后三分之四',(6.20,6.85,2.96),(.04,0,.970),62)
headcam=camera('近景 · 云台与火情广播',(-2.19,-2.55,2.00),(-.16,0,1.788),77)
wheelcam=camera('近景 · 前轮与防撞总成',(-3.61,-3.28,1.33),(-1.11,-.41,.654),70)
motioncam=camera('行驶全程 · 固定观察位',(-6.8,-9.2,5.5),(-.62,0,1.00),49)
stage('验收机位.py')
sc.camera=hero
for o in studio.objects:o.hide_set(True)
sc.render.engine='CYCLES';sc.cycles.samples=40;sc.cycles.use_denoising=True
sc.cycles.use_adaptive_sampling=True;sc.cycles.adaptive_threshold=.07
sc.render.resolution_x=1672;sc.render.resolution_y=941;sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB'
sc.view_settings.view_transform='Khronos PBR Neutral'
sc.view_settings.look='None'
sc.render.film_transparent=False
sc.render.filepath='//../../images/'+NAME+'/全貌_左前.png'
def free_view():
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                sp=area.spaces.active;reg=sp.region_3d;reg.view_rotation=hero.rotation_euler.to_quaternion()
                reg.view_distance=4.80;reg.view_location=(-.05,0,1.02);reg.view_perspective='PERSP';sp.lens=53
                sp.lock_camera=False;sp.clip_start=.015;sp.clip_end=500
                sp.overlay.show_overlays=False;sp.shading.type='MATERIAL'
                sp.shading.studio_light='city.exr';sp.shading.studiolight_rotate_z=.57
                sp.shading.studiolight_background_alpha=0;sp.shading.studiolight_intensity=1.38
free_view()
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=root
# All dependent bitmaps are embedded. Relative paths also point to this vehicle's own texture folder.
for im in bpy.data.images:
    if im.packed_file and im.filepath:im.filepath='//贴图/'+Path(im.filepath).name
target_folder=Path(os.environ.get('FP06_DEST',str(BASE)))
bpy.ops.wm.save_as_mainfile(filepath=str(target_folder/(NAME+'.blend')),relative_remap=False,compress=True)
for c in [controls,hull,chassis,wheels,front,rear,equip,graphics]:
    for o in c.objects:o.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(target_folder/(NAME+'.glb')),export_format='GLB',use_selection=True,export_apply=True,export_texcoords=True,export_normals=True,export_materials='EXPORT',export_animations=True,export_animation_mode='ACTIVE_ACTIONS',export_nla_strips_merged_animation_name='行驶演示_前进后退左转右转',export_force_sampling=True,export_frame_range=True,export_frame_step=1,export_optimize_animation_size=True,export_extras=True)
print('ASSET_COMPLETE',flush=True)
