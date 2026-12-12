# 帧号为整车时间线，所有控制烘焙为节点局部变换
def key(o,k,t,v):
 setattr(o,k,v);o.keyframe_insert(data_path=k,frame=t)
def rot(o,t,v):key(o,'rotation_euler',t,v)
def pos(o,t,v):key(o,'location',t,v)
def smooth(x):
 x=max(0,min(1,x));return x*x*(3-2*x)
def ramp(t,a,b):return smooth((t-a)/(b-a))
def pulse(t,a,b,c,d):return ramp(t,a,b)-ramp(t,c,d)
def bind(o):return piv[o]-piv[o.parent]
timeline={1:'待命',25:'前进',61:'左转',136:'右转',216:'停车',241:'倒车循迹',456:'归位',464:'开卷帘',561:'放支腿',611:'举升',663:'回转与伸梯',751:'作业',787:'缩梯',855:'落梯',899:'关帘收腿',961:'待命复位'}
for t,n in timeline.items():sc.timeline_markers.new(n,frame=t)
# 后双桥中点作等效轴心，速度沿前进方向为正
state=[];angle=0;loc=V((6.01,0,0));spin={(i,s):0. for i,s,o in wheels}
for t in range(1,229):
 k=.119*(pulse(t,41,68,86,114)-pulse(t,114,142,160,187))
 ds=.049*pulse(t,18,49,187,216)
 m=angle+ds*k*.5;loc-=V((cos(m),sin(m),0))*ds;angle+=ds*k
 for i,s,o in wheels:
  f=1+s*1.063*k
  spin[i,s]-=ds*math.hypot(f,(6.01-axles[i])*k if i<2 else 0)/R
 state.append((loc.copy(),angle,k,spin.copy()))
for t in range(1,457):
 p,ang,k,sp=state[min(t-1,456-t)]
 pos(root,t,p);rot(root,t,(0,0,ang))
 for (i,s),o in steers.items():
  rot(o,t,(0,0,atan2((6.01-axles[i])*k,1+s*1.063*k)))
 for ln,i,s in links:
  a=steers[i,s].rotation_euler.z
  vec=V((0,s*1.063,0))+Matrix.Rotation(a,3,'Z')@V((.205,-s*.233,0))-V((.205,0,0))
  rot(ln,t,(0,0,atan2(-s*vec.x,s*vec.y)));key(ln,'scale',t,(1,vec.length/.83,1))
 for i,s,o in wheels:rot(o,t,(0,sp[i,s],0))
 rot(sw,t,Quaternion(V((.49,0,.872)),k*18).to_euler())
# 帘片沿竖直轨道进入螺旋截面，底把手停在楣梁下
def coil(v):
 if v<=0:return (0,v,0)
 r=.123;h=.022/(2*pi)
 theta=(r-sqrt(max(.0003,r*r-2*h*v)))/h
 return r-(r-h*theta)*cos(theta),(r-h*theta)*sin(theta),theta
mins={}
for o,s,z,top,i in curtains:mins[o.parent]=min(mins.get(o.parent,10),z)
for o,s,z,top,i in curtains:
 delay=i*4
 for t in list(range(461+delay,528+delay))+list(range(861-delay,928-delay)):
  u=pulse(t,461+delay,527+delay,861-delay,927-delay)
  d,dz,theta=coil(z+u*(top-mins[o.parent]-.057)-top)
  pos(o,t,bind(o)+V((-d if not s else 0,-s*d,top+dz-z)))
  rot(o,t,(s*theta,0 if s else -theta,0))
for t in range(471,962):
 for jack,foot,s in legs:
  pos(jack,t,bind(jack)+V((0,s*.89*pulse(t,561,586,931,960),0)))
  sleeve=bpy.data.objects[jack.name.replace('横向支腿','支腿中筒')]
  pos(sleeve,t,bind(sleeve)-V((0,0,.109*pulse(t,586,609,903,931))))
  pos(foot,t,bind(foot)-V((0,0,.2075*pulse(t,586,609,903,931))))
 a=rad(56)*pulse(t,611,687,843,899);y=rad(68)*pulse(t,656,723,793,843)
 reach=4.03*pulse(t,681,751,787,839)
 rot(turn,t,(0,0,y));rot(pitchNode,t,(0,a,0));rot(basket,t,(0,-a,0))
 for j,o in enumerate(ext):
  pos(o,t,bind(o)+V((-reach,0,reach*slope)))
 for barrel,piston,middle,u,v in hyd:
  aim=pivot+Matrix.Rotation(a,3,'Y')@(v-pivot)-u
  da=atan2(aim.z,-aim.x)-atan2((v-u).z,-(v-u).x)
  rot(barrel,t,(0,da,0));rot(piston,t,(0,da-a,0));rot(middle,t,(0,da,0))
  pos(middle,t,bind(middle)+aim.normalized()*max(0,(aim.length-(v-u).length)*.65))
for o in bpy.data.objects:
 if o.animation_data and o.animation_data.action:
  ac=o.animation_data.action;ac.name='演示·'+o.name
  for layer in ac.layers:
   for strip in layer.strips:
    for bag in strip.channelbags:
     for f in bag.fcurves:
      for p in f.keyframe_points:p.interpolation='LINEAR'
sc.frame_set(1)
