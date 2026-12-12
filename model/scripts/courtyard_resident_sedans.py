"""Two four-door resident sedans built in metres with separate sheet metal, optical surfaces and running gear."""
import math
import bpy
from mathutils import Vector
from courtyard_mesh import Batch,M,mat

def curve(x,keys):
    if x<=keys[0][0]:return keys[0][1]
    for i,((a,p),(b,q)) in enumerate(zip(keys,keys[1:])):
        if x<=b:
            f=(x-a)/(b-a)
            before=keys[max(0,i-1)]
            after=keys[min(len(keys)-1,i+2)]
            m=(q-before[1])/(b-before[0])*(b-a)
            n=(after[1]-p)/(after[0]-a)*(b-a)
            return (2*f**3-3*f*f+1)*p+(f**3-2*f*f+f)*m+(-2*f**3+3*f*f)*q+(f**3-f*f)*n
    return keys[-1][1]

def vehicle(angular,paint):
    b=Batch();dark='汽车 · 黑橡胶';trim='汽车 · 哑光装饰条';rim='汽车 · 车削铝';glass='汽车 · 隔热玻璃'
    bright='汽车 · 镀亮饰边';cloth='汽车 · 灰褐织物';lens='汽车 · 透明灯罩';tail='汽车 · 红色灯罩'
    ochre='汽车 · 琥珀反光片'
    half=2.265 if angular else 2.19
    axle=(-1.32,1.325) if angular else (-1.30,1.245)
    def width(y):
        return curve(y,[(-half,.701),(-half+.13,.794),(-1.79,.849),(-1.23,.852),(-.45,.839),(.52,.844),(1.28,.853),(1.82,.845),(half-.10,.787),(half,.720)])
    def level(y):
        return curve(y,[(-half,.803 if angular else .715),(-1.88,.850 if angular else .764),(-.94,.894 if angular else .862),(-.55,.91),(.64,.922),(1.45,.945),(half-.20,.911 if angular else .89),(half,.867 if angular else .853)])
    def side_x(y,f):
        bulge=curve(f,[(0,-.086),(.08,-.061),(.18,-.037),(.40,-.017),(.62,.001),(.79,.009),(.90,.002),(1,-.026)])
        return width(y)+bulge
    def yp(y,x):
        return y-math.copysign(.096*(abs(x)/.855)**3*max(0,(abs(y)-1.82)/(half-1.82))**2,y)
    def near_arch(y):
        return min(abs(y-k) for k in axle)
    def sill(y):
        dist=near_arch(y);r=.332 if angular else .341
        if dist<r:return .306+math.sqrt(max(0,r*r-dist*dist))
        if dist<r+.050:return .215+.091*(1-(dist-r)/.050)**2
        return .215
    def side(y,z,s,offset=0):
        x=side_x(y,max(0,min(1,(z-.215)/(level(y)-.215))))+offset
        return (s*x,yp(y,s*x),z)
    def top(y,ax):
        x=ax*(width(y)-.026)
        return (x,yp(y,x),level(y)+.040*(1-abs(ax)**2.7))
    def strip(rows,m,smooth=True):
        for a,c in zip(rows,rows[1:]):
            for j in range(len(a)-1):b.face([a[j],a[j+1],c[j+1],c[j]],m,smooth=smooth)
    ys=sorted({-half+2*half*j/110 for j in range(111)}|{v for cen in axle for v in (cen-.39,cen-.34,cen-.33,cen+.33,cen+.34,cen+.39)})
    for s in (-1,1):
        rows=[]
        for y in ys:
            low=sill(y);high=level(y)
            rows.append([side(y,low+(high-low)*f,s) for f in (0,.07,.19,.40,.64,.78,.9,.972,1)])
        strip(rows[::-1] if s>0 else rows,paint)
        for y0 in axle:
            p=[side(y,sill(y)+.005,s,.003) for y in ys if abs(y-y0)<.382]
            b.tube(p,.009,paint,7)
            inner=[(x-s*.100,y,z-.008) for x,y,z in p]
            strip([p,inner],dark)
        # Raised mouldings follow the convex door skin and stop short of the wheel openings.
        for a,c in [(-half+.08,axle[0]-.32),(axle[0]+.36,axle[1]-.36),(axle[1]+.36,half-.06)]:
            row=[]
            for j in range(26):
                y=a+(c-a)*j/25;z=.549+.014*(y/half)
                row.append([side(y,z+v,s,.008+.008*(k==1)) for k,v in enumerate((-.016,0,.019))])
            strip(row,trim if angular else paint)
        for y0,y1,lean in [(-.78,-.76,.055),(.19,.23,.015),(1.215,1.09,-.045)]:
            path=[]
            for j in range(24):
                t=j/23;y=y0*(1-t)+y1*t+lean*math.sin(t*math.pi)
                z=.254+(level(y)-.254)*t
                if z<sill(y)+.014:continue
                path.append(side(y,z,s,.003))
            b.tube(path,.0045,trim,5)
        for a,c in [(-.70,.11),(.29,.915)]:
            b.tube([side(a+(c-a)*j/16,.253,s,.003) for j in range(17)],.004,trim,5)
        for yy in (.085,.972):
            z=.815 if angular else .821
            xx=side(yy,z,s,.009)[0]
            b.ell((xx,yy,z),(.012,.092,.026),trim,16,7)
            b.ell((xx+s*.014,yy-.001,z+.006),(.014,.078,.0125),trim if angular else paint,16,7)
    fore=-.90 if angular else -.944; aft=1.49 if angular else 1.48
    for a,c in zip(sorted(set(ys+[fore,aft])),sorted(set(ys+[fore,aft]))[1:]):
        portions=[(-1,1)] if c<=fore or a>=aft else [(-1,-.935),(.935,1)]
        for lo,hi in portions:
            strip([[top(y,lo+(hi-lo)*j/16) for j in range(17)] for y in (a,c)],paint)
    for s in (-1,1):
        for a,c in [(-half+.045,-.900),(1.44,half-.062)]:
            seam=[]
            for j in range(25):
                t=j/24;y=a+(c-a)*t
                x,y2,z=top(y,s*(.742 if angular else .69+.045*math.sin(t*2)))
                seam.append((x,y2,z+.003))
            b.tube(seam,.0042,trim,5)
    # Front and rear fascias wrap at the corners, with lenses fitted into the painted body.
    def end(u,z,sg,delta=0):
        y=sg*half
        return (u,yp(y,u)+sg*(delta-.057*((z-.62)/.52)**2),z)
    for sg in (-1,1):
        y=sg*half;xs=[(width(y)-.026)*j/18 for j in range(-18,19)]
        strip([[end(x,z,sg) for x in xs] for z in (.235,.27,.32,.395,.452,.56,.65,.715,level(y))],paint)
        bumper=[]
        for j in range(45):
            x=.747*(2*j/44-1)
            bumper.append([end(x,z,sg,d) for z,d in ((.305,.0),(.327,.035),(.391,.055),(.458,.046),(.481,.019))])
        strip(bumper,paint)
        b.tube([end(x,.452,sg,.043) for x in xs],.0095,trim,7)
        def panel(x0,x1,z0,z1,material,depth=.016):
            rows=[]
            for j in range(15):
                x=x0+(x1-x0)*j/14
                rows.append([end(x,z0+.009*(abs(x)/.75),sg,depth),end(x,(z0+z1)/2,sg,depth+.005),end(x,z1-.012*(abs(x)/.75),sg,depth)])
            strip(rows,material)
        plate_z=.568 if sg<0 else .59
        panel(-.209,.209,plate_z-.059,plate_z+.059,trim,.022)
        panel(-.199,.199,plate_z-.052,plate_z+.052,'汽车 · 蓝灰车牌',.026)
        for u in (-.171,-.122,-.067,-.015,.04,.095,.150):
            b.tube([end(u,plate_z+.022,sg,.031),end(u+.014,plate_z+.019,sg,.031),end(u+.013,plate_z-.014,sg,.031),end(u-.001,plate_z-.017,sg,.031)],.0026,'汽车 · 牌照印字',4)
        for s in (-1,1):
            xa,xb=sorted((s*.397,s*.717))
            za=(.614 if angular else .578) if sg<0 else .662
            zb=za+(.128 if angular else .112)
            panel(xa,xb,za-.009,zb+.009,trim,.015)
            panel(xa+.009,xb-.009,za,zb,tail if sg>0 else lens,.020)
            for k in range(1,15):
                u=xa+(xb-xa)*k/15
                b.tube([end(u,za+.017,sg,.025),end(u,zb-.016,sg,.025)],.0021,tail if sg>0 else bright,4)
            for offset in (0,1):
                a0=s*(.628+offset*.049);a1=a0+s*.036
                panel(*sorted((a0,a1)),za+.015,za+.042,ochre if sg<0 or offset else lens,.027)
        if sg<0:
            panel(-.374,.374,.62,.724,trim,.020)
            for k in range(4):
                z=.629+.026*k
                b.tube([end(x,z,sg,.030) for x in (-.356,-.18,0,.18,.356)],.0055,bright if angular else trim,6)
    # The cabin is hollow. Its roofline and glass rake differ between the two bodies.
    roofstart=-.324 if angular else -.252;roofend=1.013 if angular else .921
    rz=1.405 if angular else 1.424; wb=.785;wr=.630 if angular else .613
    def canopy(u,t,face):
        if face=='roof':
            yy=roofstart+(roofend-roofstart)*t
            yy+=(1-2*t)*(.078 if angular else .129)*abs(u)**4
            return (u*wr,yy,rz+.048*(1-u*u)+.022*math.sin(t*math.pi)-.035*abs(u)**5)
        if face in ('front','back'):
            ya,yr=(fore,roofstart) if face=='front' else (aft,roofend)
            wid=wb+(wr-wb)*t
            yy=ya+(yr-ya)*t
            yy+=(-1 if face=='front' else 1)*.045*(1-u*u)*math.sin(math.pi*t)
            yy+=(1 if face=='front' else -1)*(.078 if angular else .129)*abs(u)**4*t
            z=.942 if face=='front' else .970
            return (wid*u,yy,(1-t)*z+t*rz+.048*(1-u*u)*t-.035*abs(u)**5*t)
        s=int(face)
        base_y=fore+(aft-fore)*u
        upper=roofstart+(roofend-roofstart)*u
        upper+=(1-2*u)*(.078 if angular else .129)
        return (s*(wb*(1-t)+wr*t+.021*math.sin(t*math.pi)),base_y*(1-t)+upper*t,(.942+.028*u)*(1-t)+(rz-.035+.022*math.sin(math.pi*u))*t)
    def patch(face,us,ts,material):
        if face=='back' or face==-1:ts=list(reversed(ts))
        strip([[canopy(u,t,face) for u in us] for t in ts],material)
    def seq(a,b,n):return [a+(b-a)*j/n for j in range(n+1)]
    patch('roof',seq(-1,1,22),seq(0,1,22),paint)
    for s in (-1,1):
        line=[canopy(t,0,s) for t in seq(0,1,44)]
        rail=[top(pt[1],s) for pt in line]
        strip([line,rail],paint)
        liner=[(s*.701,p[1],.692) for p in line]
        strip([line,liner],trim)
    for face,yy in [('front',fore),('back',aft)]:
        strip([[canopy(u,0,face) for u in seq(-1,1,24)],
               [top(yy,u*.951) for u in seq(-1,1,24)]],paint)
    for face in ('front','back'):
        patch(face,seq(-.953,.953,20),seq(.045,.970,10),glass)
        for lo,hi in [(-1,-.953),(.953,1)]:patch(face,seq(lo,hi,3),seq(0,1,12),paint)
        for a,c in [(0,.045),(.970,1)]:patch(face,seq(-.953,.953,20),seq(a,c,2),trim)
        for u in (-.957,.957):b.tube([canopy(u,t,face) for t in seq(0,1,15)],.009,trim,7)
        for t in (.044,.968):b.tube([canopy(u,t,face) for u in seq(-.96,.96,23)],.009,trim,7)
    for s in (-1,1):
        for a,c,m in [(0,.064,paint),(.064,.478,glass),(.478,.528,trim),(.528,.857,glass),(.857,1,paint)]:
            patch(s,seq(a,c,12),seq(.056,.944,9),m)
        for t0,t1,m in [(0,.056,trim),(.944,1,paint)]:
            patch(s,seq(0,1,30),seq(t0,t1,2),m)
        for t,r,m in [(.044,.008,bright),(.94,.0065,trim)]:
            b.tube([canopy(u,t,s) for u in seq(0,1,32)],r,m,7)
        # Exterior mirrors have a black mounting triangle and a separate grey rear glass.
        pt=canopy(.135,.10,s)
        b.tube([pt,(s*.827,-.555,.981),(s*.893,-.572,1.001)],[.030,.022,.025],trim,10)
        b.ell((s*.890,-.595,1.018),(.097,.090,.054),paint,22,11)
        b.ell((s*.899,-.527,1.021),(.074,.016,.040),'汽车 · 镜面',17,8)
    for x0 in (-.43,.08):
        path=[]
        for j in range(10):
            f=j/9;x,y,z=canopy(x0+f*.62,.078+f*.054,'front');path.append((x,y-.005,z+.007))
        b.tube(path,.008,trim,6)
    # Recessed, curved seats, parcel shelf and dashboard through optically separate panes.
    b.box((0,.27,.705),(1.38,1.94,.055),trim)
    for row in (-.04,.83):
        for xx in (-.36,.36):
            b.ell((xx,row,.726),(.252,.233,.087),cloth,22,10)
            b.ell((xx,row+.129,.913),(.222,.099,.237),cloth,22,11)
            b.ell((xx,row+.154,1.158),(.124,.063,.077),cloth,17,9)
    b.ell((0,-.650,.934),(.695,.178,.083),trim,24,12)
    b.box((0,1.23,.948),(1.30,.32,.046),cloth)
    wheel=[(-.343+.150*math.cos(k*math.tau/32),-.435-.055*math.sin(k*math.tau/32),.996+.103*math.sin(k*math.tau/32)) for k in range(33)]
    b.tube(wheel,.014,trim,8)
    for k in (0,11,20):b.tube([(-.343,-.435,.996),wheel[k]],.010,trim,6)
    # A closed underside, open wheel wells, independent tyre beads and rims with open spokes.
    b.box((0,0,.262),(1.27,3.58,.107),dark)
    for yy in axle:
        for s in (-1,1):
            wx=.736;zc=.304
            def wheelpoint(rad,t,depth):
                return (s*(wx+depth),yy+rad*math.cos(t),zc+rad*math.sin(t))
            def revolved(profile,m):
                rows=[[wheelpoint(r,k*math.tau/64,d) for r,d in profile] for k in range(65)]
                strip(rows,m)
            revolved([(.189,-.082),(.244,-.093),(.285,-.084),(.302,-.065),(.304,-.035),(.304,.034),(.302,.063),(.290,.081),(.269,.091),(.233,.093),(.194,.084),(.189,.072)],dark)
            for depth in (-.043,0,.043):
                revolved([(.304,depth-.003),(.301,depth),(.304,depth+.003)],trim)
            revolved([(.190,.055),(.195,.070),(.196,.087),(.187,.094),(.178,.087),(.173,.045)],rim)
            revolved([(.015,.033),(.153,.033),(.154,.037),(.025,.037)],'汽车 · 刹车盘')
            revolved([(.002,.068),(.056,.068),(.061,.086),(.046,.097),(.002,.097)],rim)
            spokes=12 if angular else 7
            for j in range(spokes):
                a=j*math.tau/spokes
                profile=[(.045,a-.165,.087),(.101,a-.12,.069),(.181,a-.102,.082),(.181,a+.022,.082),(.113,a+.043,.074),(.054,a+.16,.091)]
                pts=[wheelpoint(r,alpha,d) for r,alpha,d in profile]
                b.face(pts,rim,smooth=False)
                for k in range(len(pts)):
                    p,q=pts[k],pts[(k+1)%len(pts)]
                    b.face([p,q,(q[0]-s*.014,q[1],q[2]),(p[0]-s*.014,p[1],p[2])],rim)
            for j in range(5):
                a=j*math.tau/5
                b.tube([wheelpoint(.036,a,.094),wheelpoint(.036,a,.101)],.0075,trim,6)
            # The inside of the wheel well catches the shadow above each tyre.
            strip([[wheelpoint(.343,t,d) for d in (-.123,.066)] for t in seq(0,math.pi,30)],dark)
    return b

def replace_cars(root):
    for name,color,r,metal in [('黑橡胶','292b2b',.79,0),('哑光装饰条','373b3a',.54,.04),('车削铝','aaa9a1',.30,.78),('镀亮饰边','a9aaa4',.21,.86),('灰褐织物','626059',.91,0),('透明灯罩','bbc4bc',.20,.30),('红色灯罩','972d29',.23,.18),('琥珀反光片','b68039',.32,.16),('蓝灰车牌','3c5670',.56,.12),('牌照印字','c7ccbd',.64,.12),('镜面','889c9e',.12,.88),('刹车盘','686a65',.51,.63)]:
        mat('汽车 · '+name,color,r,metal)
    glass=mat('汽车 · 隔热玻璃','97a9a1',.11,.10)
    bs=glass.node_tree.nodes.get('Principled BSDF');bs.inputs['Alpha'].default_value=.37;bs.inputs['Transmission Weight'].default_value=.72;bs.inputs['IOR'].default_value=1.47
    scene=bpy.context.scene
    for i,color in enumerate(('536e7b','b0a38b','87483e','9da3a3')):
        name=f'居民轿车 {i+1:02d}';original=scene.objects[name]
        pos=original.location.copy()
        for child in list(original.children):bpy.data.objects.remove(child,do_unlink=True)
        bpy.data.objects.remove(original,do_unlink=True)
        paint='汽车 · 居民面漆 '+str(i+1);m=mat(paint,color,.34+i%2*.026,.55)
        bs=m.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Coat Weight'].default_value=.53;bs.inputs['Coat Roughness'].default_value=.22
        shape=vehicle(i%2==1,paint)
        ob=shape.build(name,bpy.data.collections['08 居民汽车'])
        ob.parent=root;ob.location=pos;ob.location.z=.004
        if i<2:ob.location.x=-41.85
        ob.rotation_euler.z=math.radians((90.42,89.36,.35,-.46)[i])
        ob['建模']='现场重建 · 独立轮胎、轮毂、四门车身、窗框及座舱'
