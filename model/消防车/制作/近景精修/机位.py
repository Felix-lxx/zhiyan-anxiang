import bpy,sys
from pathlib import Path
from mathutils import Vector as V
D=Path(__file__).resolve().parent;M=D.parents[1];dest=M.parents[1]/'images'/'消防车'/'近景精修'
sc=bpy.context.scene;cam=sc.camera
lights=[o for o in sc.objects if o.type=='LIGHT']
def setup(real):
 sc.render.engine='BLENDER_EEVEE' if real else 'CYCLES'
 if real:
  sc.compositing_node_group=None
  for o in lights:o.hide_render=o.hide_get()
 else:
  p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type='CUDA'
  for dev in p.get_devices_for_type('CUDA'):dev.use=dev.type=='CUDA'
  sc.cycles.device='GPU';sc.cycles.use_denoising=True
def shot(n,eye,target,f,x,y,t=1,samples=24):
 sc.frame_set(t)
 if eye:
  cam.location=eye;cam.rotation_euler=(V(target)-V(eye)).to_track_quat('-Z','Y').to_euler()
  cam.data.shift_x=cam.data.shift_y=0;cam.data.lens=f
 sc.eevee.taa_render_samples=samples;sc.cycles.samples=samples
 sc.render.resolution_x=x;sc.render.resolution_y=y;sc.render.resolution_percentage=100
 sc.render.filepath=str(dest/(n+'.png'))
 bpy.ops.render.render(write_still=True)
def roof(n,samples=24,scale=1):shot(n,(.492,-5.072,5.965),(2.476,-.928,2.584),54,int(1074*scale),int(438*scale),1,samples)
def locker(n,samples=24,scale=1):shot(n,(4.592,-8.247,1.971),(5.372,-1.037,1.417),41,int(1264*scale),int(643*scale),1524,samples)
