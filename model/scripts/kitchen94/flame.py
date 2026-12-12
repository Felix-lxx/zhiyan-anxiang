layer('08 · 起火 | FIRE')
fx=C
fl=group('油锅起火 | Fire',root,(1.358,-1.68,.979))
mat('燃气','4774ed',.35,emit=1.65,alpha=.84)
ring(fl,(0,0,-.107),.071,.006,'燃气')
for j in range(22):
    a=tau*j/22
    line(fl,'火苗',[(u*cos(a),u*sin(a),z) for u,z in [(.068,-.106),(.082,-.095),(.093,-.084)]],[.003,.003,.0005],'燃气',6)
mat('焰心','ffb31a',emit=16,alpha=.67)
fm=mat('火舌',tex='fire.png',cut=True,emit=6)
fp=fm.node_tree.nodes.get('Principled BSDF');ft=next(t for t in fm.node_tree.nodes if t.type=='TEX_IMAGE')
fm.node_tree.links.new(ft.outputs[0],fp.inputs['Emission Color'])
random.seed(5139)
def fire(p,pos,size,h):
    for i in range(13):
        a=i*2.39996;rr=(i/13)**.5
        x=cos(a)*size*rr*.86;y=sin(a)*size*rr*.86
        length=h*r(.513,1.21)*(1-.48*rr**2)
        w=size*r(.097,.24);ph=r(0,tau);st=r(0,tau)
        vs=[];uv=[]
        for j in range(31):
            f=j/30;z=length*f;wt=w*(1-f*.999)**1.44*(1+sin(18*f+ph)*.151)
            xc=x*(1-.28*f)+size*(.209*sin(15*f+ph)+.093*sin(29*f+ph))*f**.65
            yc=y*(1-.41*f)+size*(.136*cos(14*f+st)+.068*sin(28*f+st))*f**.72
            for k in range(13):
                th=tau*k/12;g=wt*(1+.21*sin(3*th+8*f)+.11*sin(5*th-10*f))
                vx=xc+g*cos(th);vy=yc+g*sin(th);vc=min(1,(.126+z*.32)/max(hypot(vx,vy),.001));vs.append((vx*vc,vy*vc,z+wt*.22*sin(th+ph)))
                uv.append((k/12,f))
        b=mesh('焰丝',p,vs,grid(13,31),'火舌',pos,sm=True,uv=uv,thin=True);b.visible_shadow=False
fire(fl,(0,0,-.028),.131,.285)

lamp('火光',(1.345,-1.673,1.083),7.2,(1,.26,.027),.181)


# Transferable low density smoke puffs for glTF only
layer('09b · GLB 轻烟 | Portable')
faux=C
sm=group('烟 | Haze',fl)
for i in range(21):
    t=i/20;sz=.204+.721*t
    a=card(sm,'烟缕',(0,0,0),sz,sz*1.23,'cloud')
    a.location=(-.356*t-.333*t**.5+r(-.22,.22)*t,-.094*t+r(-.19,.19),.313+t*1.356)
    a.rotation_euler=(r(-.63,.63),r(-1.58,1.58),r(-1.57,.46))
faux.hide_render=True;faux.hide_viewport=True
layer('09 · 体积烟 | Cycles')
smokec=C
def puff(c,size,strength,seed):
    n='油烟%02d'%seed
    m=mat(n)
    m.node_tree.nodes.clear()
    def new(k,x,y):
        a=m.node_tree.nodes.new('ShaderNode'+k);a.location=(x,y);return a
    link=m.node_tree.links.new
    t=new('TexCoord',-1150,300)
    dis=new('VectorMath',-910,280);dis.operation='DISTANCE';link(t.outputs['Generated'],dis.inputs[0]);dis.inputs[1].default_value=(.5,.5,.5)
    noise=new('TexNoise',-930,-20);noise.noise_dimensions='4D';link(t.outputs['Generated'],noise.inputs[0]);noise.inputs['W'].default_value=seed*4.16;noise.inputs['Scale'].default_value=3.7;noise.inputs['Detail'].default_value=4;noise.inputs['Roughness'].default_value=.62
    flow(m,noise,t.outputs['Generated'],[0,10,7,6,3,4][seed],.75,.168,seed*11,3.15,-2390,10)
    def mathop(op,x,y,l):
        a=new('Math',l,140);a.operation=op
        for k,v in enumerate([x,y]):
            if type(v) in [float,int]:a.inputs[k].default_value=v
            else:link(v,a.inputs[k])
        return a.outputs[0]
    d=mathop('SUBTRACT',noise.outputs[0],dis.outputs['Value'],-650)
    d=mathop('MAXIMUM',mathop('SUBTRACT',d,.15,-490),0,-327)
    d=mathop('MULTIPLY',d,strength,-157)
    vol=new('VolumePrincipled',52,142);vol.inputs['Color'].default_value=(.223,.22,.213,1);link(d,vol.inputs['Density'])
    outnode=new('OutputMaterial',338,124);link(vol.outputs[0],outnode.inputs['Volume'])
    a=box(fl,n,c,size,n,0);a.display_type='WIRE'
puff((-.029,0,.388),(.604,.629,.956),27.5,1)
puff((-.231,.039,.805),(.91,.864,1.237),17,2)
puff((-.407,.012,1.219),(1.21,1.3,1.39),8.3,3)
puff((-.714,-.017,1.619),(2.075,1.84,.728),8.7,4)
puff((-.161,.02,1.428),(1.25,1.35,1.37),8,5)
if False:
    preview('fire',main,880,5)
    preview('stove',close,720,5)



# Offline rendering uses a separate turbulent volume. Mesh flames only for export.
for a in list(fx.objects):
    if a.name.startswith('焰丝') or a.name.startswith('罩口卷焰'):
        faux.objects.link(a);fx.objects.unlink(a)
def burn(c,size,s,phase):
    name='火焰体积 | '+str(phase)
    m=mat(name);m.node_tree.nodes.clear();link=m.node_tree.links.new
    def nd(n,x,y=0):
        a=m.node_tree.nodes.new('ShaderNode'+n);a.location=(x,y);return a
    def bindings(a,l):
        for k,v in enumerate(l):
            if isinstance(v,(float,int,tuple)):a.inputs[k].default_value=v
            else:link(v,a.inputs[k])
    def calc(op,x,y,l,v=0):
        a=nd('Math',l,v);a.operation=op;bindings(a,[x,y]);return a.outputs[0]
    def vec(op,x,y,l,v):
        a=nd('VectorMath',l,v);a.operation=op;bindings(a,[x,y]);return a.outputs[0]
    def turb(pt,sc,ph,l,v):
        a=nd('TexNoise',l,v);a.noise_dimensions='4D';link(pt,a.inputs[0]);a.inputs['Scale'].default_value=sc;a.inputs['W'].default_value=ph
        a.inputs['Detail'].default_value=3.4;a.inputs['Roughness'].default_value=.55
        return a
    t=nd('TexCoord',-2900).outputs['Generated']
    xyz=nd('SeparateXYZ',-2690,-550);link(t,xyz.inputs[0]);z=xyz.outputs[2]
    n1=turb(t,3.6,phase,-2650,520)
    flow(m,n1,t,23,.97,.164,2.92,3.7,-4096,1080)
    trans=vec('SUBTRACT',n1.outputs['Color'],(.5,.5,.5),-2460,500)
    warp=vec('MULTIPLY',trans,(.47,.47,.12),-2240,481)
    p=vec('ADD',t,warp,-2030,345)
    n2=turb(vec('MULTIPLY',p,(1.2,1.21,.291),-1840,350),4.37,phase+.585,-1650,383)
    flow(m,n2,p,28,.642,.092,1.645,5.41,-3100,1670)
    cen=nd('VectorMath',-1780,0);cen.operation='DISTANCE'
    bindings(cen,[vec('MULTIPLY',p,(1,1,0),-1955,85),(.5,.5,0)])
    rr=nd('VectorMath',-2390,-226);rr.operation='DISTANCE'
    bindings(rr,[vec('MULTIPLY',t,(1,1,0),-2630,-247),(.5,.5,0)])
    growth=calc('MULTIPLY',z,.348,-1570,-154)
    edge=calc('ADD',cen.outputs['Value'],growth,-1320,0)
    field=calc('SUBTRACT',calc('MULTIPLY',n2.outputs[0],.814,-1330,365),edge,-1150,144)
    d=calc('ABSOLUTE',calc('SUBTRACT',field,.127,-971,149),0,-795,132)
    shell=calc('MAXIMUM',0,calc('SUBTRACT',1,calc('MULTIPLY',d,62,-601,180),-409,171),-220,150)
    clamp=calc('MINIMUM',calc('ADD',.356,calc('MULTIPLY',z,.45,-1723,-668),-1517,-628),.47,-1335,-595)
    md=calc('SUBTRACT',clamp,rr.outputs['Value'],-1020,-438)
    weight=calc('MINIMUM',1,calc('MAXIMUM',0,calc('MULTIPLY',md,14,-789,-447),-560,-452),-383,-436)
    life=calc('SUBTRACT',1,z,-1353,-872)
    life=calc('POWER',life,1.39,-1091,-839)
    gas=calc('MULTIPLY',weight,life,-19,-366)
    fire=calc('MULTIPLY',gas,shell,199,142)
    energy=calc('MULTIPLY',fire,s,370,113)
    ramp=nd('ValToRGB',377,-222);link(gas,ramp.inputs[0]);cr=ramp.color_ramp
    cr.elements[0].color=(1,.029,0,1);cr.elements[1].color=(1,.374,.003,1)
    cr.elements.new(.4).color=(1,.119,.0002,1)
    vol=nd('VolumePrincipled',687,145);vol.inputs['Density'].default_value=0
    link(energy,vol.inputs['Emission Strength']);link(ramp.outputs[0],vol.inputs['Emission Color'])
    dest=nd('OutputMaterial',1030,130);link(vol.outputs[0],dest.inputs['Volume'])
    b=box(fl,name,c,size,name,0);b.display_type='WIRE'
    if phase>2:b.rotation_euler.x=pi
burn((.0,.0,.171),(.414,.418,.417),837,1.757)




mat('热油','271306',.24,.18)
cy(fl,'锅中油',(0,0,-.04),.16,.004,'热油',64)
if 'test' in sys.argv:
    preview('烟火修订',close,812,12)
    S.frame_set(53);preview('全景修订',main,972,8)
    pass
