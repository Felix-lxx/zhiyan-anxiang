# glTF uses joint-free shapes with periodic travelling deformation
if 'package' in sys.argv:
    S.frame_set(1)
    for i,a in enumerate(o for o in faux.objects if o.name.startswith('焰丝')):
        a.shape_key_add(name='Basis')
        waves=[]
        for k in range(6):
            sk=a.shape_key_add(name='卷动%02d'%k)
            for j,v in enumerate(a.data.vertices):
                x,y,z=v.co;f=(j//13)/30
                u=tau*k/6;rad=atan2(y,x)
                sk.data[j].co.x+=f**1.35*(.042*sin(u+1.5*i-9*f)+.009*sin(2*u+i-21*f))
                sk.data[j].co.y+=f**1.41*(.031*cos(u+1.5*i-8*f)+.013*cos(2*u-i-19*f))
                sk.data[j].co.z+=f*z*.156*sin(2*u-i-6*f)
            waves.append(sk)
        for j in range(289):
            u=(j%288)/288*tau
            a.scale=(1,1,1+.215*sin(17*u+i*.73)+.13*sin(32*u+i*1.78)+.09*sin(42*u+1.5*i))
            a.keyframe_insert('scale',frame=j+1)
            for k,sk in enumerate(waves):
                sk.value=max(0,1-abs(((6*((19+i%5)*u/tau)+i*.82-k+3)%6)-3))
                sk.keyframe_insert('value',frame=j+1)
    for i,a in enumerate(o for o in faux.objects if o.name.startswith('烟缕')):
        initial=a.rotation_euler.copy()
        a.visible_shadow=False
        for j in range(289):
            u=(j%288)/288
            t=(3*u+i/21)%1
            s0=.2+i*.721/20
            size=(.253+t*.81)*min(1,t*8,(1-t)*7)/s0
            a.scale=(size,size,size)
            a.location=(-.52*t-.193*sin(t*pi*.62)+t*.139*sin(i*17+4*t),.167*t*cos(i+7*t),.183+t*1.435)
            a.rotation_euler.y=initial.y+.55*sin(2*pi*t+.8*i)
            for prop in ('scale','location','rotation_euler'):a.keyframe_insert(prop,frame=j+1)
    for j in range(289):
        u=(j%288)*tau/288
        light=D.objects['火光']
        light.data.energy=9.6+1.58*sin(19*u)+.88*sin(23*u)+.66*sin(41*u)
        light.location=(1.345+.018*sin(u*21),-1.673+.014*cos(17*u),1.08+.017*sin(29*u))
        light.data.keyframe_insert('energy',frame=j+1)
        light.keyframe_insert('location',frame=j+1)
    S.timeline_markers.new('起火 · 开始',frame=1)
    S.timeline_markers.new('回环 · 与第 1 帧重合',frame=289)
    S.frame_set(1)
