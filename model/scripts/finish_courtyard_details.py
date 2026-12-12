"""Run in Blender on the approved 门色与健身区 scene. Build a sibling project or preview without saving."""
import bpy,sys,json,tempfile
from pathlib import Path
from mathutils import Vector
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
cache=Path(tempfile.gettempdir())/'zhiyan-aged-surfaces'
scene=bpy.context.scene
source=Path(bpy.data.filepath)
name='小区场景_全区自由浏览_设施精修_岗亭电杆与车棚'
target=source.with_name(name+'.blend')
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['save']
mode=args[0]
def update_models():
    assert source.stem.endswith('门色与健身区')
    from courtyard_mesh import M
    M.update({m.name:m for m in bpy.data.materials})
    from weather_ground_and_porches import weather_ground
    from weather_streets import weather_streets
    from weather_poles import weather_poles
    from weather_kiosk import weather_kiosk
    from weather_canopy import weather_canopy
    from weather_residential_roofs import weather_roofs
    for f in (weather_ground,weather_streets,weather_roofs,weather_canopy,weather_kiosk,weather_poles):
        f(scene,cache)
    if mode!='test':
        from weather_bikes import weather_bikes
        weather_bikes(scene,cache)
    bpy.context.view_layer.update()
    bpy.data.orphans_purge(do_recursive=True)
    missing=[im.name for im in bpy.data.images if im.users and im.source=='FILE' and not im.packed_file]
    assert not missing,missing
if mode in ('test','save','fulltest'):update_models()

shots={
 'unit':('单元门廊',(10.84,-40.8,2.13),(9.79,-33.04,1.68),49,1160,945),
 'lane':('楼前铺装',(18.7,-42,2.70),(13.32,-33.12,.76),39,1616,748),
 'roof':('楼顶近景',(-13.38,18.04,24.038),(-20.88,28.91,15.778),51,1392,896),
 'booth':('保安亭',(-43.1,15.68,1.90),(-39.45,11.06,1.38),44,1260,1060),
 'post':('电杆横担',(-39.37,17.87,7.82),(-43.13,12.05,5.84),61,1200,908),
 'gate':('西门与电杆',(-35.3,19.1,2.2),(-41.45,11.65,2.66),43,1064,1250),
 'window':('岗亭值班窗',(-38.25,14.45,1.77),(-39.38,11.85,1.31),51,1280,916),
 'canopy':('车棚屋面',(-8.75,-8.60,6.4),(-2.25,-2.95,2.91),50,1420,850),
 'street':('车道与路缘',(-10,-11,5.4),(-4,-8.35,0),39,1360,885),
 'bikes':('棚下车辆',(-10.65,-5.85,1.27),(-4.55,-2.43,.92),42,1560,900),
 'row':('错落停车',(-1.3,-9.05,1.54),(-.1,-2.8,1.02),37,1650,820),
 'bikeclose':('车架近景',(-4.18,-5.67,1.635),(-5.68,-2.96,.799),33,1390,885),
 'pedal':('单车近景',(-1.14,-.26,1.79),(-2.93,-2.82,.799),38,1390,885),
 'aisle':('车棚通道',(-10.95,.08,1.67),(0,0,1.1),38,1550,920),
}
if mode in ('save','test','fulltest','before'):
    for k,(tag,eye,at,lens,w,h) in shots.items():
        n='现场 · '+tag
        data=bpy.data.cameras.new(n)
        ob=bpy.data.objects.new(n,data)
        bpy.data.collections['展示相机与日光'].objects.link(ob)
        ob.location=eye;ob.rotation_euler=(Vector(at)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
        data.lens=lens;data.sensor_fit='HORIZONTAL';data.clip_start=.045;data.clip_end=400
    bpy.context.view_layer.update()
if mode=='save':
    scene.camera=scene.objects['参考图二 · 入口鸟瞰']
    scene['本次精修']='住宅门廊与散水、道路、屋面、中央车棚和车辆、西门岗亭、电杆'
    for area in bpy.context.screen.areas:
        if area.type!='VIEW_3D':continue
        s=area.spaces.active;v=s.region_3d
        s.lock_camera=False;s.lock_object=None;s.use_local_camera=False
        v.lock_rotation=False;v.view_perspective='PERSP';v.view_rotation=scene.camera.rotation_euler.to_quaternion()
        s.clip_start=.065;s.clip_end=1200;s.lens=54;v.view_distance=159;v.view_location=(0,0,3)
        s.overlay.show_overlays=False
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    print('SAVED',target,flush=True)
else:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='CUDA';prefs.get_devices()
    if any(d.type=='CUDA' for d in prefs.devices):
        for d in prefs.devices:d.use=d.type=='CUDA'
        scene.cycles.device='GPU'
    scene.render.engine='CYCLES'
    final=mode=='proof'
    scene.cycles.samples=28 if final else 5
    scene.cycles.use_denoising=True;scene.cycles.use_adaptive_sampling=True
    scene.render.resolution_percentage=100 if final else 48
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
    scene.render.use_persistent_data=True
    for k in (args[1:] or list(shots)):
        if k=='global':
            scene.camera=scene.objects['参考图二 · 入口鸟瞰'];tag='入口鸟瞰';w=2240;h=1260
        else:
            tag,_,_,_,w,h=shots[k];scene.camera=scene.objects['现场 · '+tag]
        scene.render.resolution_x=w;scene.render.resolution_y=h
        path=source.parents[1]/'images'/(name+'_'+tag+'.png') if final else cache/(mode+'-'+k+'.png')
        scene.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        print('PROOF',path,flush=True)
