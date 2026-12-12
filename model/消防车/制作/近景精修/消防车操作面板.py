# Blender 会话内控制面板。手动操作在内存中临时暂停已有动画，不改写关键帧。
import bpy,math
from mathutils import Vector,Matrix,Quaternion
from bpy.props import BoolProperty,FloatProperty,IntProperty
from math import sin,cos,atan2
O=bpy.data.objects
ROOT='消防车｜行驶中心'
def animated():
 if ROOT not in O:return []
 root=O[ROOT]
 return [o for o in [root,*root.children_recursive] if o.animation_data and o.animation_data.action]
def curves(o):return o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves
def at(t):return 1+(t-1)*bpy.context.scene.render.fps/24
def pose(o,frame):
 frame=at(frame)
 for f in curves(o):
  getattr(o,f.data_path)[f.array_index]=f.evaluate(frame)
def manual(on,ctx):
 for o in animated():
  for f in curves(o):f.mute=on
  if on:pose(o,1)
 ctx.scene.frame_set(1)
def drive(wm,ds):
 if ROOT not in O:return
 k=wm.ft_steer*.119
 root=O[ROOT];a=root.rotation_euler.z
 if abs(k)<1e-6:root.location-=Vector((cos(a),sin(a),0))*ds
 else:root.location+=Vector(((sin(a)-sin(a+k*ds))/k,(cos(a+k*ds)-cos(a))/k,0))
 root.rotation_euler.z=a+k*ds
 for s,tag in [(-1,'左'),(1,'右')]:
  for i,d in enumerate([4.60,3.,0.,0.],1):
   name=tag+str(i);f=1+s*1.063*k
   if i<=2:
    yaw=atan2(d*k,f);O[name+'转向节'].rotation_euler.z=yaw
    ln=O[name+'横拉杆'];v=Vector((0,s*1.063,0))+Matrix.Rotation(yaw,3,'Z')@Vector((.205,-s*.233,0))-Vector((.205,0,0))
    ln.rotation_euler.z=atan2(-s*v.x,s*v.y);ln.scale.y=v.length/.83
   O[name+'滚动'].rotation_euler.y-=ds*math.hypot(f,d*k)/.516
 O['方向盘'].rotation_euler=Quaternion(Vector((.49,0,.872)),k*18).to_euler()
def steer(wm,ctx):
 if wm.ft_active:drive(wm,0.)
def truck_setup(wm,ctx):
 if not wm.ft_active:return
 for o in animated():
  n=o.name
  if '帘片' in n:
   t0=1+(curves(o)[0].keyframe_points[0].co.x-1)*24/ctx.scene.render.fps
   p=wm.ft_left if n.startswith('左') else (wm.ft_right if n.startswith('右') else wm.ft_back)
   pose(o,t0+66*p)
  elif n.endswith(('横向支腿','支腿中筒','落脚')):
   pose(o,561+48*min(1,wm.ft_rise*5))
  elif n in ('云梯俯仰','救援吊篮调平') or n.endswith(('变幅缸体','变幅活塞杆','二级缸筒')):
   pose(o,611+76*max(0,(wm.ft_rise-.2)/.8))
  elif n.endswith('节滑梯'):pose(o,681+70*wm.ft_slide*min(1,max(0,(wm.ft_rise-.45)*4)))
  elif n=='转台回转':o.rotation_euler.z=math.radians(wm.ft_turn)*min(1,max(0,(wm.ft_rise-.55)*5))
_views={}
def mirror_view(ctx,lamp=False):
 if not ctx.screen:return
 ctx.view_layer.update()
 tf=O[ROOT].matrix_world @ Matrix.Translation((-6.01,0,0))
 eye=tf@Vector((1.104,-.64,2.263));target=tf@Vector((.345,-1.413,2.339))
 if lamp:eye=tf@Vector((-1.684,-1.58,.97));target=tf@Vector((-.044,-.949,.765))
 for a in ctx.screen.areas:
  if a.type!='VIEW_3D':continue
  v=a.spaces.active;v.lock_camera=False;r=v.region_3d
  if a.as_pointer() not in _views:
   _views[a.as_pointer()]=(v.lens,v.shading.type,v.overlay.show_overlays,v.clip_start)
  v.overlay.show_overlays=False;v.lens=106 if lamp else 68;v.clip_start=.01
  r.view_perspective='PERSP';r.view_rotation=(target-eye).to_track_quat('-Z','Y')
  r.view_location=target;r.view_distance=(target-eye).length
  v.shading.type='RENDERED'
  a.tag_redraw()
def reframe(ctx,high):
 if not ctx.screen:return
 for a in ctx.screen.areas:
  if a.type!='VIEW_3D':continue
  v=a.spaces.active;v.lock_camera=False;r=v.region_3d
  cfg=_views.pop(a.as_pointer(),None)
  if cfg:v.lens,v.shading.type,v.overlay.show_overlays,v.clip_start=cfg
  tf=O[ROOT].matrix_world @ Matrix.Translation((-6.01,0,0))
  r.view_perspective='PERSP';r.view_location=tf@Vector((4,-4.3,9.7) if high else (3.68,0,2.02))
  r.view_rotation=Vector((1,.61 if high else 1.02,-.19)).to_track_quat('-Z','Y')
  r.view_distance=34 if high else 13.1
class FIRE_OT_Control(bpy.types.Operator):
 bl_idname='firetruck.control'
 bl_label='消防车操作'
 op:IntProperty(default=0)
 def execute(self,ctx):
  w=ctx.window_manager
  if self.op in [-1,-2]:
   drive(w,w.ft_step*(1 if self.op==-1 else -1))
  elif self.op==-3:
   w.ft_steer=0
  elif self.op==-4:
   if ctx.screen and ctx.screen.is_animation_playing:bpy.ops.screen.animation_cancel(restore_frame=False)
   w.ft_active=not w.ft_active
   manual(w.ft_active,ctx)
   w.ft_steer=w.ft_rise=w.ft_slide=w.ft_left=w.ft_right=w.ft_back=w.ft_turn=0.
   reframe(ctx,False)
  elif self.op in (-7,-8):mirror_view(ctx,self.op==-8)
  elif self.op in [-5,-6]:
   reframe(ctx,self.op==-6)
  else:
   if w.ft_active:
    w.ft_active=False;manual(False,ctx)
   ctx.scene.frame_set(int(at(self.op)+.5))
   reframe(ctx,self.op==766)
  return {'FINISHED'}
class FIRE_PT_Truck(bpy.types.Panel):
 bl_label='云梯消防车'
 bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='消防车'
 @classmethod
 def poll(cls,ctx):return ROOT in ctx.scene.objects
 def draw(self,ctx):
  w=ctx.window_manager;lay=self.layout
  def btn(row,name,op):row.operator('firetruck.control',text=name).op=op
  btn(lay,'恢复原动画' if w.ft_active else '进入手动操作',-4)
  row=lay.row(align=True);btn(row,'整车视角',-5);btn(row,'云梯全景',-6)
  row=lay.row(align=True);btn(row,'驾驶位看左镜',-7);btn(row,'车灯近景',-8)
  lay.label(text='查看细节后点整车视角恢复预览')
  if not w.ft_active:
   row=lay.row(align=True);btn(row,'待命',1);btn(row,'左转',78);btn(row,'右转',149)
   row=lay.row(align=True);btn(row,'开舱',553);btn(row,'举升',766);btn(row,'收回',961)
   lay.prop(ctx.scene,'frame_current',text='预览帧')
   lay.operator('screen.animation_play',text='播放或暂停')
  else:
   col=lay.column();col.enabled=not any([w.ft_rise,w.ft_left,w.ft_right,w.ft_back])
   col.prop(w,'ft_step')
   col.prop(w,'ft_steer',slider=True)
   row=col.row(align=True);btn(row,'前进',-1);btn(row,'回正',-3);btn(row,'倒车',-2)
   lay.separator()
   for prop in ['ft_left','ft_right','ft_back','ft_rise','ft_turn','ft_slide']:lay.prop(w,prop,slider=True)
   lay.label(text='收回支腿并关闭卷帘后可行驶')
   lay.label(text='保存前请恢复原动画')
def sync_start(sc,*unused):
 if ROOT not in sc.objects:return
 wm=bpy.context.window_manager
 if not wm or wm.ft_active or not bpy.context.screen:return
 if _views:reframe(bpy.context,False)
 for a in bpy.context.screen.areas:
  if a.type=='VIEW_3D':
   v=a.spaces.active
   if v.region_3d.view_perspective!='PERSP':continue
   _playing[a.as_pointer()]=(a,v,min(13.1,v.region_3d.view_distance),v.shading.type)
   if v.shading.type=='RENDERED':v.shading.type='MATERIAL'
def follow(sc,*unused):
 if not _playing or ROOT not in sc.objects:return
 root=O[ROOT];t=sc.frame_current
 # 播放中只移动观察中心和观看距离，不锁定观察角度
 def ease(a,b):
  f=min(1.,max(0.,(t-a)/(b-a)))
  return f*f*(3.-2.*f)
 def track():
  focus=root.matrix_world@Vector((-2.33,0,2.02))
  if t<=1500 or t>=2260:return focus,0.
  k=ease(1500,1840)-ease(1960,2260)
  mid=(O['救援吊篮调平'].matrix_world.translation+Vector((3.7,0,.67)))*.5
  return focus.lerp(mid,min(1.,(ease(1500,1650)-ease(2160,2260)))),k
 focus,k=track()
 for a,v,d,_ in list(_playing.values()):
  try:
   r=v.region_3d;r.view_location=focus;r.view_distance=max(8,d)*(1-k)+max(36,d)*k
  except ReferenceError:pass
def sync_end(sc,*unused):
 for a,v,d,kind in list(_playing.values()):
  try:
   if kind=='RENDERED':v.shading.type=kind
  except ReferenceError:pass
 _playing.clear()
_playing={}
def register():
 for cls in [FIRE_OT_Control,FIRE_PT_Truck]:
  old=getattr(bpy.types,cls.__name__,None)
  if old:bpy.utils.unregister_class(old)
  bpy.utils.register_class(cls)
 w=bpy.types.WindowManager;w.ft_active=BoolProperty(default=False,options={'SKIP_SAVE'})
 w.ft_step=FloatProperty(name='步长（米）',min=.02,max=3,default=.4)
 w.ft_steer=FloatProperty(name='右转  ↔  左转',min=-1,max=1,update=steer)
 for key,name in [('left','左侧卷帘'),('right','右侧卷帘'),('back','尾部卷帘'),('rise','支腿与举升'),('slide','伸梯')]:
  setattr(w,'ft_'+key,FloatProperty(name=name,min=0,max=1,update=truck_setup))
 w.ft_turn=FloatProperty(name='回转角（度）',min=-68,max=68,update=truck_setup)
register()
if not bpy.app.background:
 for ls,fn in [(bpy.app.handlers.animation_playback_pre,sync_start),(bpy.app.handlers.frame_change_post,follow),(bpy.app.handlers.animation_playback_post,sync_end)]:
  for cb in list(ls):
   if getattr(cb,'_firetruck',False):ls.remove(cb)
  fn._firetruck=True;ls.append(fn)
if '测试' in __import__('sys').argv:
 wm=bpy.context.window_manager
 bpy.ops.firetruck.control(op=-4);wm.ft_steer=1
 bpy.ops.firetruck.control(op=-1);bpy.context.view_layer.update()
 print('前进',O[ROOT].location[:],O['左1转向节'].rotation_euler.z)
 bpy.ops.firetruck.control(op=-2);bpy.ops.firetruck.control(op=-3)
 wm.ft_left=1;wm.ft_rise=1;wm.ft_slide=1;wm.ft_turn=68;bpy.context.view_layer.update()
 print('举升',O['救援吊篮调平'].matrix_world.translation[:],O['左泵舱帘片01'].matrix_world.translation[:])
 assert abs(O['救援吊篮调平'].matrix_world.translation.z-19.596)<.01
 bpy.ops.firetruck.control(op=-4);bpy.context.scene.frame_set(int(at(766)+.5))
 assert abs(O['救援吊篮调平'].matrix_world.translation.z-19.596)<.01
 print('操作与还原测试完成')
else:
 reframe(bpy.context,False)

if not bpy.app.background:
 def check_view():
  from pathlib import Path
  import json
  ctx=bpy.context
  if not ctx.screen:return .4
  views=[a.spaces.active for a in ctx.screen.areas if a.type=='VIEW_3D']
  if not views:return .4
  reframe(ctx,False)
  state={'工程':bpy.data.filepath,'已注册面板':hasattr(bpy.types,'FIRE_PT_Truck'),'视图':[(v.region_3d.view_perspective,v.lock_camera,v.region_3d.view_distance,v.shading.type,v.shading.use_scene_world) for v in views]}
  (Path(__file__).parent/'窗口核验.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
 bpy.app.timers.register(check_view,first_interval=1)
