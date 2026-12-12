def aim(a,target):a.rotation_euler=(V(target)-a.location).to_track_quat('-Z','Y').to_euler()
def cam(n,loc,tar,lens,shift=0):
    d=D.cameras.new(n);d.lens=lens;d.shift_y=shift;d.clip_start=.022
    a=obj(n,d,None,loc);aim(a,tar);return a
def lamp(n,loc,e,color,size,target=None):
    d=D.lights.new(n,'AREA' if target else 'POINT');d.energy=e;d.color=color
    if target:d.shape='DISK';d.size=size
    else:d.shadow_soft_size=size
    a=obj(n,d,None,loc)
    if target:aim(a,target)
    return a
layer('10 · 镜头及采光 | Cameras')
main=cam('01 • 全景',(.052,-4.695,1.088),(.032,0,1.088),25.18,-.023)
close=cam('02 • 炉火',(-.032,-2.004,1.541),(1.52,-1.57,1.266),31)
reverse=cam('03 • 餐区',(1.03,-.656,1.51),(-1.062,-2.876,1.08),26)
S.camera=main
lamp('天光',(.5,-.124,1.96),119,(.652,.75,1),1.23,(-.45,-2.2,.42))
lamp('吊灯',(.064,-1.13,2.537),19,(1,.68,.365),.124)
lamp('过道反光',(-1.19,.85,1.93),6.7,(.76,.85,1),.52)
lamp('入口漫射',(.13,-4.29,1.95),16,(.94,.912,1),1.69,(.6,-1.49,.88))
S.world=D.worlds.new('白昼');S.world.color=(.46,.46,.46)
S.render.engine='CYCLES';S.cycles.use_denoising=True;S.cycles.max_bounces=7;S.cycles.volume_step_rate=2.0;S.cycles.diffuse_bounces=4
S.cycles.transparent_max_bounces=16;S.cycles.sample_clamp_indirect=4
S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast'
S.view_settings.exposure=-.98
S.render.resolution_x=1600;S.render.resolution_y=1200;S.render.resolution_percentage=100
S.cycles.samples=96
def preview(name,camera,width=800,samples=5):
    S.camera=camera;S.render.resolution_x=width;S.render.resolution_y=int(width*.75);S.cycles.samples=samples
    S.render.filepath=str(pic/(name+'.png'))
    B.ops.render.render(write_still=True)
if 'layout' in sys.argv:
    preview('layout',main)
    preview('check',close,640,4)





if 'cuda' in sys.argv:
    pref=B.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='CUDA'
    for device in pref.get_devices_for_type('CUDA'):device.use=device.type=='CUDA'
    S.cycles.device='GPU'
    S.render.use_persistent_data=True


detail=cam('04 • 椅背结',(-.137,-3.685,.666),(-.48,-3.154,.473),63)
if 'seat' in sys.argv:
    preview('椅背结',detail,816,9)
    preview('餐区细节',cam('验收',(.05,-3.99,1.07),(-.876,-2.419,.846),39),824,9)

spot=cam('05 • 灶墙',(.066,-1.46,1.376),(1.554,-1.57,1.254),33)
pantry=cam('06 • 酱醋',(.56,-1.246,1.228),(1.409,-.713,1.005),51)
enamel=cam('07 • 锅具',(.352,-2.671,1.413),(1.383,-2.209,1.08),46)
food=cam('08 • 早茶',(-.034,-3.449,1.184),(-1.083,-2.277,.9),53)
if 'breakfast' in sys.argv:preview('餐桌器物',food,944,12);S.camera=main
if 'waretest' in sys.argv:
    for n,a in [('灶墙无烟',spot),('调料特写',pantry),('壶与饭锅',enamel)]:
        preview(n,a,890,9)
    if 'tabletest' in sys.argv:preview('餐桌器物',food,920,10)
    S.camera=main


green=cam('09 • 绿萝',(-.227,-4.349,1.568),(-1.058,-2.949,1.696),48)
sashes=cam('10 • 钢窗',(.093,-2.416,1.654),(.383,-.016,1.901),38)
D.objects['天光'].visible_glossy=True
if 'greencheck' in sys.argv:
    for n,c in [('窗边',sashes),('绿萝',green),('日常全景',main)]:preview(n,c,960,10)
    S.camera=main



lower=cam('11 • 柜脚与挂巾',(-.35,-2.213,.952),(1.14,-1.48,.56),32)
groceries=cam('12 • 菜袋',(.311,-3.155,.555),(.994,-2.684,.295),49)
newyear=cam('13 • 挂历',(-.17,-1.83,1.65),(-1.436,-1.295,1.58),36)
bounce=lamp('门口侧光',(.212,-3.842,1.18),6.3,(.81,.872,1),.237,(.95,-2.72,.26))
bounce.data.shape='RECTANGLE';bounce.data.size_y=1.1
groceries.data.dof.use_dof=True;groceries.data.dof.focus_distance=(V((.961,-2.684,.251))-groceries.location).length
groceries.data.dof.aperture_fstop=6.7
if 'latest' in sys.argv:
    for n,c in [('新版全景',main),('菜袋',groceries),('柜脚毛巾',lower),('挂历',newyear)]:preview(n,c,864,8)
    S.camera=main

if 'market' in sys.argv:
    preview('菜袋测试',groceries,840,16); S.camera=main

if 'under' in sys.argv:
    trial=cam('封口验收',(.65,-3.015,.017),(.998,-2.664,.143),54)
    preview('袋底检查',trial,780,17);S.camera=main

oblique=cam('14 • 漏勺与铲',(.805,-3.215,1.352),(1.55,-2.237,1.345),52)
straight=cam('15 • 挂具正面',(.626,-2.282,1.333),(1.559,-2.304,1.322),39)
if 'hooks' in sys.argv:
    for n,c in [('挂具斜看',oblique),('挂具正面',straight),('灶墙与挂具',spot)]:
        preview(n,c,820,8)
    S.camera=main
