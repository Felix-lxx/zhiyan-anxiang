def film_wrap(slot,cloud):
    import numpy as np
    rod(slot,(0,-.143,.431),(0,-.211,.431),.0038,'旧铁','凳沿挂钉',20)
    cy(slot,'钉帽',(0,-.211,.431),.008,.004,'锈咬钢',32,(Q,0,0),.001)
    box(slot,'槽',(0,-.2131,.431),(.012,.0003,.00131),'阴影',.0001,(0,.96,0))
    for name,alpha,col in [('半透聚乙烯',.091,'cccad0'),('封口边',.3,'dfd8cd'),('内折',.235,'cdc7ba')]:
        m=mat(name,col,.242,alpha=alpha)
        nt=m.node_tree;p=nt.nodes.get('Principled BSDF')
        p.inputs['Coat Weight'].default_value=.56;p.inputs['Coat Roughness'].default_value=.17
        p.inputs['IOR'].default_value=1.485
        m.use_transparency_overlap=True
        # A single specular reflection on the film instead of attenuating every highlight with the diffuse dye
        tr=nt.nodes.new('ShaderNodeBsdfTransparent');tr.location=(-177,399)
        mix=nt.nodes.new('ShaderNodeMixShader');mix.location=(385,130)
        glaze=nt.nodes.new('ShaderNodeBsdfAnisotropic');glaze.location=(-158,-420)
        glaze.inputs['Roughness'].default_value=.196
        glaze.inputs['Color'].default_value=(.068,.066,.064,1)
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
    cloud=np.vstack([cloud,edgepts,[(-.081,-.325,.105),(.062,-.214,.105),(.002,-.27,.105)]])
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
            vs.append((cen[0]+rr*cos(a),cen[1]+rr*sin(a),z))
            uv.append((i/n,f))
    film=mesh('袋身',slot,vs,grid(n,nz,True)+[tuple(range(n-1,-1,-1))],'半透聚乙烯',uv=uv,sm=True,thin=True)
    for i in [16,n//2+16]:
        strip=[]
        for j,pt in enumerate(vs[i::n]):
            x,y,z=pt
            for k in range(4):
                f=k/3
                strip.append((x+cos(az[i])*.0047*f,y+sin(az[i])*.0047*f+.0026*f*sin(18*z),z))
        mesh('封口压线',slot,strip,grid(4,nz),'封口边',thin=True,sm=True)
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
