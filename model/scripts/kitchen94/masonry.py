# Recessed mortar and individually rounded, glazed faces on the wet wall
def rebuild_tiles():
    rng=random.Random(2914);noise=rng.uniform
    layer('04b · 分块釉面与灰缝 | Tiles')
    surface('黄釉旧砖','glaze',normal=.73)
    mat('填缝灰','a3998b',.842,tex='grout.jpg',nrm='grout')
    tile=D.objects['灶墙瓷砖'];tile.name='灶墙底灰'
    tile.data.materials[0]=mats['填缝灰']
    tile.scale.y=.0254/.028;tile.location.y=-.0127
    g=group('手贴釉砖',right)
    def build_tile(i,j):
        x0=.15*i+.00155+noise(-.00041,.00041);x1=min(3.39,(i+1)*.15)-.00155+noise(-.00037,.00037)
        z0=j*.15+.00158+noise(-.00036,.00036);z1=z0+.14684+noise(-.00048,.00048)
        if i==0:x0=.0242
        w=(x1-x0)*.5;h=(z1-z0)*.5;xc=x0+w;zc=z0+h
        phi=noise(-.0029,.0029);tilt=noise(-.000271,.000271);tiltz=noise(-.000189,.000189)
        face=-.02809+noise(-.00019,.00019)
        if i in (13,14,17,18) and j>=9:face=-.02812
        vs=[];uv=[];fs=[]
        # Clockwise in x,z as each perimeter ring advances from back to front
        for pad,d in [(0,-.02542),(0,face+.0012),(.000315,face+.0005),(.0011,face+.0001),(.00228,face),(.0067,face-.00008),(.0137,face-.0001)]:
            for k,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                bend=min(w*.106,.00131+.10*pad)
                for l in range(4):
                    angle=(k+l/3)*Q
                    dx=(w-pad-bend)*a+bend*cos(angle)
                    dz=(h-pad-bend)*b+bend*sin(angle)
                    y=d if d==-.02542 else d+tilt*dx/w+tiltz*dz/h
                    vs.append((dx-phi*dz,y,dz+phi*dx))
                    uv.append(((xc+dx)/3.39,(zc+dz)/1.65))
        fs=grid(16,7,True)+[tuple(range(15,-1,-1)),tuple(range(96,112))]
        obj0=mesh('墙面砖 %02d-%02d'%(i+1,j+1),g,vs,fs,'黄釉旧砖',(xc,0,zc),sm=True,uv=uv)
        obj0.data.polygons[-2].use_smooth=False
    for j in range(11):
        for i in range(23):build_tile(i,j)
rebuild_tiles()
