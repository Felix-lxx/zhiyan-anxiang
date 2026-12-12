# 原 24 Hz 运动按时间做保形三次插值，保持停点和原有位置。曲线按 60 Hz 烘焙。
import bpy,numpy as np
sc=bpy.context.scene
def newframe(t):return int((t-1)*2.5+.5)+1
def sample(x,y,u):
 if np.ptp(y)<1e-10:return np.full_like(u,y[0])
 dx=np.diff(x);slope=np.diff(y)/dx
 d=np.zeros_like(y)
 ok=slope[:-1]*slope[1:]>0
 p=slope[:-1][ok];q=slope[1:][ok]
 a=(dx[:-1]*2+dx[1:])[ok];b=(dx[1:]*2+dx[:-1])[ok]
 d[1:-1][ok]=(a+b)/(a/p+b/q)
 j=np.clip(np.searchsorted(x,u,side='right')-1,0,len(x)-2)
 t=np.clip((u-x[j])/dx[j],0,1);w=t*t*(3-2*t)
 return y[j]*(1-w)+y[j+1]*w+t*(1-t)*dx[j]*(d[j]*(1-t)-d[j+1]*t)
def process():
 if sc.render.fps!=24:return
 for ac in bpy.data.actions:
  for l in ac.layers:
   for s in l.strips:
    for bag in s.channelbags:
     for f in bag.fcurves:
      pts=f.keyframe_points
      a=np.empty(len(pts)*2,dtype='f');pts.foreach_get('co',a)
      x,y=a.reshape(-1,2).astype(float).T
      if len(x)<2:continue
      stamps=np.arange(newframe(x[0]),newframe(x[-1])+1)
      # 无变化的长暂停段只留端点，便于编辑
      if np.ptp(y)<1e-10:stamps=stamps[[0,-1]]
      else:
       for k in np.nonzero(np.diff(x)>2)[0]:
        if abs(y[k+1]-y[k])<1e-8:
         stamps=stamps[(stamps<=newframe(x[k]))|(stamps>=newframe(x[k+1]))]
      v=sample(x,y,1+(stamps-1)*.4);v[0]=y[0];v[-1]=y[-1]
      pts.clear();pts.add(len(v));pts.foreach_set('co',np.stack([stamps,v],1).astype('f').ravel())
      pts.foreach_set('interpolation',np.full(len(v),bpy.types.Keyframe.bl_rna.properties['interpolation'].enum_items['LINEAR'].value,dtype='i'))
      f.update()
 for marker in sc.timeline_markers:marker.frame=newframe(marker.frame)
 sc.render.fps=60;sc.frame_end=2401;sc.sync_mode='FRAME_DROP'
 sc.frame_set(1)
process()
