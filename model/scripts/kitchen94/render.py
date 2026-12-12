from pathlib import Path
import bpy as b,sys,time
src=Path(__file__).resolve().parent
pic=src.parents[2]/'images'/'厨房火灾'/'终版验收'
pic.mkdir(parents=True,exist_ok=True)
(pic/'sequence').mkdir(exist_ok=True)
S=b.context.scene
S.render.use_persistent_data=True
S.cycles.volume_step_rate=2.7
S.cycles.use_animated_seed=False
S.cycles.samples=6
S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG'
if 'cuda' in sys.argv:
    pref=b.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='CUDA'
    for d in pref.get_devices_for_type('CUDA'):d.use=d.type=='CUDA'
    S.cycles.device='GPU'
def frame(n,c,w,s,j):
    S.frame_set(j)
    S.cycles.samples=s;S.camera=next(a for a in S.objects if a.type=='CAMERA' and a.name.startswith(c))
    S.render.resolution_x=w;S.render.resolution_y=int(w*.75)
    S.render.filepath=str(pic/(n+'.png'))
    t=time.time()
    b.ops.render.render(write_still=True)
    print('RENDERED',n,time.time()-t,flush=True)
if 'proof' in sys.argv:
    frame('起火全景','01',1440,22,1)
    frame('锅灶近景','02',1056,20,76)
    for c in b.data.collections:
        if c.name.startswith(('08','09')):c.hide_render=True
    frame('餐区','03',904,12,1)
    frame('日常全景','01',1080,12,1)
if 'speed' in sys.argv or 'clip' in sys.argv:
    (pic/'sequence').mkdir(exist_ok=True)
    S.cycles.volume_step_rate=3.3; S.cycles.max_bounces=4;S.cycles.diffuse_bounces=2
    if 'speed' in sys.argv:
        frames=[1,2,3,4,289]
    else:frames=range(1,289)
    for i in frames:frame('sequence/frame%04d'%i,'02',544,4,i)
if 'tiny' in sys.argv:
    S.cycles.volume_step_rate=4; S.cycles.max_bounces=2;S.cycles.diffuse_bounces=1;S.cycles.volume_bounces=0
    S.cycles.volume_max_steps=100
    S.render.use_border=True;S.render.use_crop_to_border=True
    S.render.border_min_x=.31;S.render.border_max_x=.77;S.render.border_min_y=.122;S.render.border_max_y=.964
    for i in [1,2,289]:
        frame('sequence/seam%04d'%i,'02',576,3,i)

if 'ee' in sys.argv:
    for m in b.data.materials:
        if m.use_nodes and m.name in ['stain','leak','scuff','dirt','film','玻璃','杯','塑料']:m.surface_render_method='BLENDED'
    for a in b.data.lights:
        if a.name in ['天光','入口漫射','火光']:a.use_shadow=False
    s=S.camera
    S.view_settings.exposure=-1.24
    try:S.render.engine='BLENDER_EEVEE'
    except TypeError:S.render.engine='BLENDER_EEVEE_NEXT'
    S.eevee.taa_render_samples=6
    S.eevee.volumetric_tile_size='2';S.eevee.volumetric_samples=96;S.eevee.use_volume_custom_range=True;S.eevee.volumetric_start=.67;S.eevee.volumetric_end=2.12
    S.eevee.use_volumetric_shadows=True
    for i in (range(1,289) if 'movie' in sys.argv else [1,2,3]):
        frame('sequence/loop%04d'%i,'02',704,4,i)



if 'final' in sys.argv:
    frame('起火全景','01',1488,22,1)
    frame('锅灶近景','02',1088,18,76)
    for c in b.data.collections:
        if c.name.startswith(('08','09')):c.hide_render=True
    frame('菜袋','12',1192,48,1)
    frame('椅背结','04',1000,14,1)
    frame('餐区','03',1040,12,1)
    frame('日常全景','01',1280,18,1)
    for i,n in enumerate(['灶墙无烟','调料特写','壶与饭锅','餐桌器物','绿萝','窗边','柜脚毛巾','菜袋','挂历'],5):
        if i!=12:frame(n,'%02d'%i,976,15,1)


if 'inspect' in sys.argv:
    frame('起火全景','01',1440,16,1)
    frame('锅灶近景','02',1120,14,76)
    for c in b.data.collections:
        if c.name.startswith(('08','09')):c.hide_render=True
    frame('灶墙无烟','05',976,11,1)
    frame('日常全景','01',1216,12,1)
    frame('壶与饭锅','07',900,10,1)
    frame('柜脚毛巾','11',976,12,1)
    frame('调料特写','06',912,10,1)
if 'rail' in sys.argv:
    for c in b.data.collections:
        if c.name.startswith(('08','09')):c.hide_render=True
    frame('挂具斜看','14',1056,16,1)
    frame('挂具正面','15',1056,15,1)
