"""Vegetables and a thin, gusseted carrier under tension. Dimensions in metres."""
def load_market():
    import numpy as np
    from mathutils.bvhtree import BVHTree
    rng=random.Random(34939)
    un=rng.uniform
    slot=group('菜袋',st,(-.076,0,0))
    for i in range(6):
        m=surface('鲜蔬'+str(i),'orchard%d'%i,normal=[.46,.37,.39,.74,.55,.74][i])
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Specular IOR Level'].default_value=.29 if i<3 else .21
        p.inputs['Subsurface Weight'].default_value=.076 if i<3 else .032
        p.inputs['Subsurface Scale'].default_value=.0019
    mat('干根','9d8156',.88);mat('蒜根','b49866',.83)
    mat('残蒂','776426',.75);mat('椒蒂断口','c0ad76',.84)
    mat('蒜膜','e7dbbf',.68,alpha=.84)
    mat('浮土','654329',.86)
    def form(g,name,idx,controls,func,N=88):
        rows=looppts([(w,h,0) for w,h in controls],4)
        vs=[func(a*tau/N,w,h,j/(len(rows)-1)) for j,(w,h,k) in enumerate(rows) for a in range(N)]
        ob=mesh(name,g,vs,grid(N,len(rows),True)+[tuple(range(N-1,-1,-1)),tuple(range(len(vs)-N,len(vs)))],'鲜蔬'+str(idx),sm=True)
        cylinderUV(ob,N,[(0,i) for i in range(len(rows))])
        return ob
    def pepper(g,name,idx,r0,h0,k):
        # Deformed shoulders, lobed tips, corking and a sunken calyx
        phase=un(0,6);bias=un(-.14,.14);slit=un(-.15,.19)
        lf=[.054,.095,.125][idx]
        def surf(a,w,h,f):
            th=a+.16*sin(2*a+phase)+.043*sin(3*a-.6*h)-(.31 if idx==0 else .16)*h+.056*sin(5*h+phase)
            u=cos(k*th+phase)
            l=.53+.47*h*h
            q=w*(1+l*(lf*u-.041*(u*u-.5))+.057*cos(2*a-phase)+.018*cos(6*a+h*5)+.013*sin(11*th+3*h)+.032*cos(a+phase+2*h))
            q+=w*.007*cos(18*a+19*h)*sin(9*a+12*h)
            bend=.78*(1-f)**2-.15 if idx==0 else .16*h*h+bias*h
            x=q*cos(a)+bend
            y=q*sin(a)*.955+.118*sin(4*f+phase)+slit*h
            z=h+.071*h*l*(u+.38*cos(a+phase))+.034*sin(3*a+1.6*h)*w
            return (r0*x,r0*y,h0*z)
        prof=[(.038,-.776),(.219,-.828),(.46,-.911),(.703,-.886),(.827,-.734),(.892,-.426),(.913,-.15),(.967,.27),(1,.566),(.978,.724),(.85,.886),(.664,.953),(.482,.936),(.337,.84),(.262,.744),(.153,.705),(.045,.689)]
        if idx==0:prof=[(.046,-1.08),(.187,-1.032),(.297,-.9),(.46,-.642),(.663,-.352),(.86,-.126),(.998,.392),(.931,.693),(.791,.819),(.599,.901),(.399,.895),(.278,.867),(.127,.821),(.052,.8)]
        form(g,name,idx,prof,surf)
        pos=V(surf(0,0,prof[-1][1],1))
        if idx!=0:
            end=V(surf(0,0,prof[0][1],0))
            ball(g,'花痕',end,(.00138,.00126,.001),'残蒂',12)
        plate=group('萼片',g,pos)
        ball(plate,'托',O,(.0081,.0077,.004),'梗',20)
        for j in range(6):
            a=tau*j/6+phase
            arm=group('萼齿',plate,O,a)
            vs=[];uv=[]
            tip=un(.0096,.0143)
            for t in range(10):
                f=t/9
                for i in range(7):
                    q=(i-3)/3
                    vs.append((tip*f,.0052*(1-f**1.68*.96)*q+.0008*sin(4*f),.0035-.0024*f+.0029*f**3+.0011*(1-abs(q))-.00168*q*q))
                    uv.append(((q+1)*.5,f))
            mesh('萼',arm,vs,grid(7,10),'鲜蔬5',uv=uv,sm=True,thin=True)
        az=un(-pi,pi);plate.rotation_euler.z=az
        a0=un(.8,1.22)
        def stalk(a,w,h,t):
            q=w*(1+.114*sin(6*a+h*42)+.061*cos(3*a+h*88))
            return (q*cos(a)+h*h*21,q*sin(a)+.15*h,h*a0+q*.17*cos(a))
        form(plate,'折弯椒柄',5,[(.006,-.002),(.0064,.001),(.0058,.003),(.0042,.007),(.0037,.011),(.003,.017),(.0026,.021)],stalk,36)
        ball(plate,'干断口',stalk(0,0,.021,1),(.0026,.00263,.00059),'椒蒂断口',14,(0,.37,.1))
    def tuber(g,r0,h0):
        ph=un(0,tau);eye=[(un(0,tau),un(-.9,.92)) for k in range(8)]
        def surf(a,w,h,f):
            d=sum(exp(-(2-2*cos(a-b)+(h-z)**2)*142) for b,z in eye)
            q=w*(.98+.044*sin(3*a+2*h)+.086*cos(a+h*3+ph)+.026*sin(6*a+3*h+ph)+.022*sin(9*a+7*h)+.028*sin(3*a-5*h)-.086*d)
            return(r0*q*cos(a),r0*q*sin(a)*.91,h0*h+.002*(cos(2*a+ph)*w+.2*sin(4*a+h*12)))
        form(g,'土豆',3,[(.052,-.988),(.38,-.933),(.72,-.778),(.875,-.487),(.975,-.126),(1,.234),(.91,.617),(.634,.863),(.31,.974),(.066,.993)],surf,68)
    def bulb(g):
        def surf(a,w,h,f):
            u=cos(10*a+.97*h+.3*sin(3*a)+.44*sin(a*2-h*.8))
            q=w*(1+.044*u-.033*u*u+.057*sin(3*a)+.14*cos(a)+.04*cos(5*a-h)+.009*sin(46*a+h*7))
            return (.0281*q*cos(a)+.0052*h*h,.0273*q*sin(a)+h*.0024,.023*h+.0013*w*sin(2*a+1.4*h))
        prof=[(.096,-.862),(.342,-.899),(.723,-.83),(.97,-.55),(1,-.154),(.922,.246),(.718,.617),(.446,.82),(.225,1.018),(.189,1.27),(.155,1.43)]
        form(g,'白蒜',4,prof,surf,120)
        ball(g,'根盘',(.003,-.002,-.02),(.009,.009,.0024),'蒜根',24)
        for i in range(48):
            u=un(-pi,pi);x=cos(u);y=sin(u);q=un(.001,.009)
            line(g,'根须',[(.003+x*q,-.002+y*q,-.021),(.003+x*q*1.26,-.002+y*q*1.26,-.023),(.003+x*q*1.62+un(-.002,.002),-.002+y*q*1.58,-un(.022,.027))],[.00031,.00019,.00009],'干根',5)
        for j in range(9):
            a=j*tau/9;size=un(.16,.63);uv=[];vs=[]
            for k in range(17):
                t=k/16
                for i in range(6):
                    b=a+i*size/5+.06*sin(t*7+a)
                    w=1-min(.947,t**1.47)
                    v=V(surf(b,w,t*1.074-.159,t))
                    v+=V((cos(b),sin(b),.35))*(.00034+t**4*un(.0019,.0036))
                    vs.append(v);uv.append((i/5,t))
            mesh('干蒜皮',g,vs,grid(6,17),'蒜膜',sm=True,uv=uv,thin=True)
    # Sweep each piece down onto the other pieces, in bag space
    allpos=[];placed=[];bottom=.106
    def settle(name,x,y,tilt,spin0,twist,maker):
        g=group(name+'梗',slot,(x,y,0),spin0)
        g.rotation_euler.x=tilt;g.rotation_euler.y=twist
        maker(g)
        B.context.view_layer.update()
        inv=slot.matrix_world.inverted()
        vs=[];fs=[]
        for a in g.children_recursive:
            if a.type!='MESH':continue
            matx=inv@a.matrix_world;start=len(vs)
            vs.extend([matx@v.co for v in a.data.vertices])
            fs.extend([tuple(start+i for i in f.vertices) for f in a.data.polygons])
        off=bottom-min(p.z for p in vs)
        bvh=BVHTree.FromPolygons(vs,fs)
        for pts,tree in placed:
            for v in vs:
                pt=tree.ray_cast((v.x,v.y,.5),(0,0,-1))[0]
                if pt:off=max(off,pt.z-v.z)
            for v in pts:
                pt=bvh.ray_cast((v.x,v.y,-.25),(0,0,1))[0]
                if pt:off=max(off,v.z-pt.z)
        off+=.00019
        for v in vs:v.z+=off
        newtree=BVHTree.FromPolygons(vs,fs)
        guard=0
        while any(newtree.overlap(t) for _,t in placed):
            guard+=1
            assert guard<330
            off+=.000115
            for v in vs:v.z+=.000115
            newtree=BVHTree.FromPolygons(vs,fs)
        g.location.z=off
        placed.append((vs,newtree))
        allpos.extend(vs)
        print('MARKET',name,round(off,4),round(max(p.z for p in vs),4),flush=True)
    settle('土豆',-.047,-.226,-1.07,.47,.42,lambda g:tuber(g,.037,.048))
    settle('土豆',.034,-.222,.617,-.266,-.34,lambda g:tuber(g,.038,.043))
    settle('青椒',-.048,-.309,.583,1.08,.14,lambda g:pepper(g,'青椒',2,.036,.055,3))
    settle('甜椒',.041,-.312,.484,-.26,.487,lambda g:pepper(g,'甜椒',1,.0368,.041,4))
    settle('土豆',-.052,-.223,-.92,-.814,.44,lambda g:tuber(g,.033,.041))
    settle('土豆',.046,-.29,.774,.19,-.43,lambda g:tuber(g,.0298,.035))
    settle('白蒜',-.004,-.305,.62,1.58,.43,bulb)
    settle('青椒',.013,-.244,1.404,-.86,-.24,lambda g:pepper(g,'青椒',0,.023,.073,3))
    film_wrap(slot,np.array([tuple(v) for v in allpos]))
def film_wrap(slot,cloud):
    import numpy as np
    rod(slot,(0,-.143,.431),(0,-.211,.431),.0038,'旧铁','凳沿挂钉',20)
    cy(slot,'钉帽',(0,-.211,.431),.008,.004,'锈咬钢',32,(Q,0,0),.001)
    box(slot,'槽',(0,-.2131,.431),(.012,.0003,.00131),'阴影',.0001,(0,.96,0))
    for name,alpha,col in [('半透聚乙烯',.128,'ccc9c2'),('封口边',.3,'dfd8cd'),('内折',.235,'cdc7ba')]:
        m=mat(name,col,.242,alpha=alpha)
        nt=m.node_tree;p=nt.nodes.get('Principled BSDF')
        p.inputs['Coat Weight'].default_value=.56;p.inputs['Coat Roughness'].default_value=.17
        p.inputs['IOR'].default_value=1.485
        m.use_transparency_overlap=True
        # A single specular reflection on the film instead of attenuating every highlight with the diffuse dye
        tr=nt.nodes.new('ShaderNodeBsdfTransparent');tr.location=(-177,399)
        mix=nt.nodes.new('ShaderNodeMixShader');mix.location=(385,130)
        glaze=nt.nodes.new('ShaderNodeBsdfAnisotropic');glaze.location=(-158,-420)
        glaze.inputs['Roughness'].default_value=.207
        glaze.inputs['Color'].default_value=(.055,.054,.052,1)
        add=nt.nodes.new('ShaderNodeAddShader');add.location=(610,75)
        mix.inputs[0].default_value=alpha
        p.inputs['Alpha'].default_value=1
        nt.links.new(tr.outputs[0],mix.inputs[1]);nt.links.new(p.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],add.inputs[0]);nt.links.new(glaze.outputs[0],add.inputs[1])
        outn=nt.nodes.get('Material Output');outn.location=(835,100);nt.links.new(add.outputs[0],outn.inputs['Surface'])
    # Horizontal sections of a tight supporting envelope. Reserve a thin air gap for curled seams.
    n=236;nz=153;dirs=94
    u=np.arange(dirs)*(tau/dirs)
    az=np.arange(n)*(tau/n)
    rays=np.stack([np.cos(az),np.sin(az)],axis=1)
    axes=np.stack([np.cos(u),np.sin(u)],axis=1)
    edgepts=[(.011*cos(i*.4),-.202+.009*sin(i*.4),.362) for i in range(16)]
    cloud=np.vstack([cloud,edgepts,[(.025*cos(i*.49),-.27+.023*sin(i*.49),.10396) for i in range(13)],[(-.044,-.279,.1058),(.048,-.283,.1058),(.002,-.27,.105)]])
    slopes=np.tan(np.linspace(-1.544,1.529,61))
    heights=np.linspace(.104,.362,nz)
    support=np.zeros((dirs,nz))
    xy=cloud[:,:2]@axes.T
    # Bin maxima by height for fast conservative half-space evaluation
    bins=np.floor((cloud[:,2]-.1)*1600).astype(int);zz=(np.arange(450)+.5)/1600+.1
    vals=np.full((450,dirs),-1e5)
    np.maximum.at(vals,bins,xy)
    heights0=slopes[None,:]*zz[:,None]
    planes=np.max(vals[:,:,None]+heights0[:,None,:],axis=0)+.00032*np.abs(slopes)
    support=np.min(planes[:,None,:]-heights[None,:,None]*slopes[None,None,:],axis=-1)
    mrg=(axes@rays.T)
    mrg=np.where(mrg>.001,mrg,np.nan)
    vs=[];uv=[]
    for j,z in enumerate(heights):
        f=j/(nz-1)
        cen=np.array([0,-.27+.068*max(0,(z-.195)/.167)])
        lengths=np.nanmin((support[:,j]-axes@cen)[:,None]/mrg,axis=0)
        assert min(lengths)>0,(j,z,min(lengths))
        for i,a in enumerate(az):
            # Fold main ridges toward the handles and break them into narrow, short creases
            turn=a+.073*cos(a*3+f*2)+.078*sin(5*a-2*f)+.026*sin(19*f+5*a)
            pleat=abs(sin(turn*10+.4*sin(turn*4)+3.2*f))**4
            ridge=abs(sin(turn*16+1.2*cos(3*a)+.46*sin(f*12)+f*9))**8
            micro=abs(cos(38*turn+11*f+.67*sin(32*f-4*a)))**6
            crush=(.0005+.00072*abs(cos(17*a+f*32+2*sin(a*5+47*f)))**7+.00039*sin(33*a-69*f))
            stress=min(1,.58+f*1.03)
            rr=lengths[i]+.00074+.0032*pleat*stress+.0022*ridge+.00086*micro+crush+.00046*cos(12*a+13*f)
            wrinkles=abs(sin(13*a+17*f+1.36*sin(5*a-31*f)+.19*cos(a*32+13*f)))**12
            rr+=.0028*wrinkles*max(0,1-1.83*f)+.00038*sin(a*60-11*f)
            if j==0:
                vs.append((.052*cos(a),-.27+.038*sin(a)+.007*cos(a),z))
            else:
                vs.append((cen[0]+rr*cos(a),cen[1]+rr*sin(a),z))
            uv.append((i/n,f))
    # Fold both faces of the actual bag underneath the load into a pressed seam.
    # Reuse the original boundary vertices. There is no loose skirt, rim or overlapping disk.
    faces=grid(n,nz,True)
    mid=n//2
    columns=20
    patch={}
    for i in range(mid+1):
        a,b=i,(-i)%n
        v,w=V(vs[a]),V(vs[b])
        for j in range(columns+1):
            if a==b or j==0:
                patch[i,j]=a
            elif j==columns:
                patch[i,j]=b
            else:
                u=i/mid;t=j/columns;e=sin(pi*u)
                pos=v.lerp(w,t)
                # The heat seam is a short crease through the middle of the closed base
                pos.z-=e**.8*(.00134*sin(pi*t)+.00175*exp(-((t-.5)/.065)**2)+.00057*sin(33*u+6*t)*sin(pi*t)+.0003*sin(59*u-13*t)*sin(pi*t))
                pos.y+=.00126*e*sin(11*u+1.78)*sin(t*pi)
                patch[i,j]=len(vs);vs.append(tuple(pos));uv.append((.5+.42*(1-2*u),-.086*sin(t*pi)))
    for i in range(mid):
        for j in range(columns):
            face=tuple(dict.fromkeys([patch[i+1,j],patch[i,j],patch[i,j+1],patch[i+1,j+1]]))
            faces.append(face)
    # Neck is crimped inside the knot, with all free edges folded inward.
    tip=len(vs);vs.append((0,-.202,.3652));uv.append((.5,1.014))
    for i in range(n):
        faces.append(((nz-1)*n+i,(nz-1)*n+(i+1)%n,tip))
    film=mesh('袋身',slot,vs,faces,'半透聚乙烯',uv=uv,sm=True)
    import bmesh
    bm=bmesh.new();bm.from_mesh(film.data)
    boundary=sum(e.is_boundary for e in bm.edges)
    bad=sum(not e.is_manifold or not e.is_contiguous for e in bm.edges)
    chi=len(bm.verts)-len(bm.edges)+len(bm.faces)
    print('SEAL CHECK',len(bm.verts),'points',boundary,'boundary edges',bad,'nonmanifold or inconsistent',chi,'Euler',bm.calc_volume(signed=True),'m3',flush=True)
    assert boundary==0 and bad==0 and chi==2 and bm.calc_volume(signed=True)>0
    bm.free()
    # Narrow embossed longitudinal welds stop above the folded base.
    for i in [8,n//2+8]:
        strip=[]
        for j in range(3,nz):
            x,y,z=vs[j*n+i];fade=min(1.,(j-2)*.0625)
            for k in range(4):
                f=k/3*fade
                strip.append((x+cos(az[i])*.0027*f,y+sin(az[i])*.0027*f+.0012*f*sin(18*z),z))
        mesh('封口压线',slot,strip,grid(4,nz-3),'内折',thin=True,sm=True)
    # Flat self-folded straps. The doubled film gathers behind the nail head.
    def strap(cps,w,delta,name,mt):
        path=looppts(cps,9);vs=[];uv=[]
        last=V((.04,-1,.139))
        for j,v in enumerate(path):
            t=j/(len(path)-1)
            travel=(path[min(j+1,len(path)-1)]-path[max(0,j-1)]).normalized()
            last=(last-travel*travel.dot(last)).normalized()
            ortho=travel.cross(last)
            a=delta+.74*sin(7*t+.42)+1.25*t
            axis=last*cos(a)+ortho*sin(a);side=travel.cross(axis)
            for i in range(23):
                u=i/22;q=u*2-1
                vs.append(v+axis*w*q*(.45+.14*sin(11*t+.74)+.09*cos(t*17))+side*(.00186*sin(u*16+.5*sin(t*18))+.0006*sin(u*43+8*t)+.00024*sin(54*t+4*u)))
                uv.append((u,t))
        mesh(name,slot,vs,grid(23,len(path)),mt,uv=uv,sm=True,thin=True)
        for i in (0,22):line(slot,'卷边',vs[i::23],.00042,'封口边',6)
    for k in (-1,1):
        y=-.195+k*.006
        strap([(-.012,-.205,.349),(-.015,-.204,.369),(-.021+.007*k,-.198,.394),(-.009,y,.427),(-.005,y,.435),(0,y,.437),(.005,y,.435),(.009,y,.424),(.017-.004*k,-.199,.388),(.009,-.204,.37),(.004,-.207,.351)],.015*k,.76*k,'麻花提手','内折')
    knot=[(.0145*cos(q),-.201+.015*sin(q),.361+.004*sin(q*1.55)+.00043*q) for q in [i*.52 for i in range(25)]]
    strap(knot,.013,1.49,'团结','内折')
    for k in (-1,1):
        strap([(.003*k,-.206,.364),(.015*k,-.211,.371),(.021*k,-.213,.365),(.029*k,-.215,.352),(.039*k,-.211,.359+.007*k)],.013,k*.5,'折耳','封口边')
    # Narrow, partly crimped film where the handles pull the bag.
    for i in range(5):
        start=(i*45+23)%n
        vs0=[]
        for j in range(93,153):
            t=(j-93)/59
            for q in range(6):
                k=start+q;v=V(vs[j*n+k]);bias=sin(q*.62)*t*t*.005
                vs0.append(v+V((cos(az[k]),sin(az[k]),0))*(.0005+bias))
        mesh('收紧褶',slot,vs0,grid(6,60),'半透聚乙烯',sm=True,thin=True)
load_market()
