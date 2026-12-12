"""A painted-steel residential security door with wire gauze, unequal leaves and a real hinge pivot."""
import math
from courtyard_mesh import mat,M
from courtyard_fixture_repair import maps
def install_materials(cache):
    maps(cache,'green-main','老单元门 · 宽扇绿漆','546956',.20)
    maps(cache,'green-side','老单元门 · 子扇绿漆','556957',.20)
    maps(cache,'entry-jamb','老单元门 · 搭口框','485347',.35)
    mat('老单元门 · 黑铁丝网','42443c',.73,.5)
    mat('老单元门 · 磨亮的旧拉手','776f5f',.4,.68)
    mat('老单元门 · 镇流器灰塑壳','77756a',.62,.03)
    mat('老单元门 · 按键面板','51524a',.49,.35)
    maps(cache,'entry-reveal','老单元门 · 粗砂灰泥门套','939080',0)
    mat('老单元门 · 风化黑铁','393933',.67,.40)
    mat('老单元门 · 搪瓷键面','9d998b',.57,.25)
    display=mat('门禁机 · 老式蓝色液晶','6997a6',.43,.12)
    lcd=display.node_tree.nodes.get('Principled BSDF')
    lcd.inputs['Emission Color'].default_value=(.14,.28,.34,1);lcd.inputs['Emission Strength'].default_value=.42
    glass=mat('老单元门 · 积灰背窗','788077',.34,.02)
    bs=glass.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Transmission Weight'].default_value=.84;bs.inputs['IOR'].default_value=1.50
    mat('老单元门 · 旧黄铜锁芯','93856d',.42,.65)
def front(b,lo,hi,y,h,wide):
    ma='老单元门 · '+('宽扇绿漆' if wide else '子扇绿漆')
    steel='老单元门 · 搭口框';wire='老单元门 · 黑铁丝网';handle='老单元门 · 磨亮的旧拉手';key='老单元门 · 旧黄铜锁芯'
    xc=(lo+hi)/2;w=hi-lo;l=lo+(.089 if wide else .057);r=hi-(.112 if wide else .057)
    zbot=h*.534;ztop=h-.147;bottom=.028
    def sheet_y(xx,zz):
        u=(xx-lo)/w;t=(zz-bottom)/(h-bottom)
        envelope=math.sin(math.pi*max(0,min(1,u)))**2*math.sin(math.pi*max(0,min(1,t)))**2
        bow=(.0018*math.sin(2.1*math.pi*u+.7)*math.cos(3.3*t)+.0014*math.sin(10*t-.8*u))
        dent=.0048*math.exp(-((u-.74)/.19)**2-((t-.115)/.082)**2)
        return y-.023+(bow+dent)*envelope
    def facing(xa,xb,za,zb,Y):
        nx=max(2,math.ceil((xb-xa)/.045));nz=max(2,math.ceil((zb-za)/.049))
        for j in range(nz):
            z0=za+(zb-za)*j/nz;z1=za+(zb-za)*(j+1)/nz
            for k in range(nx):
                x0=xa+(xb-xa)*k/nx;x1=xa+(xb-xa)*(k+1)/nx
                pts=[(x0,z0),(x1,z0),(x1,z1),(x0,z1)]
                b.face([(xx,sheet_y(xx,zz),zz) for xx,zz in pts],ma,[((xx-lo)/w,(zz-bottom)/(h-bottom)) for xx,zz in pts],smooth=True)
    # Make a continuous steel skin with a cutout; no fictitious joints across the lower panel.
    for a,c,zz,tt in [(lo,hi,bottom,zbot),(lo,hi,ztop,h),(lo,l,zbot,ztop),(r,hi,zbot,ztop)]:
        facing(a,c,zz,tt,y-.023)
        b.face([(a,y+.022,zz),(a,y+.022,tt),(c,y+.022,tt),(c,y+.022,zz)],ma)
    # The exposed folded edges and the reveal of the actual opening.
    for a,c in [(lo,hi),(l,r)]:
        z1,z2=(bottom,h) if a==lo else (zbot,ztop)
        for xx in (a,c):b.face([(xx,y-.023,z1),(xx,y+.022,z1),(xx,y+.022,z2),(xx,y-.023,z2)],steel)
        for z in (z1,z2):b.face([(a,y-.023,z),(c,y-.023,z),(c,y+.022,z),(a,y+.022,z)],steel)
    for xx in (l+.005,r-.005):
        b.box((xx,y-.013,(ztop+zbot)/2),(.010,.026,ztop-zbot),steel)
    for zz in (zbot+.007,ztop-.007):b.box((xc+(l+r-2*xc)/2,y-.015,zz),(r-l,.023,.013),steel)
    for k in range(1,6 if wide else 4):
        xx=l+(r-l)*k/(6 if wide else 4)
        b.tube([(xx,y-.006,zbot+.007),(xx,y-.006,ztop-.007)],.0092,steel,10)
    b.box(((l+r)/2,y-.010,zbot+(ztop-zbot)*.506),(r-l,.022,.016),steel)
    # Woven screen is physically perforated from both sides; the back of the stair hall remains visible.
    nx=round((r-l)/.011);nz=round((ztop-zbot)/.011)
    for k in range(nx+1):
        xx=l+(r-l)*k/nx;b.box((xx,y+.013,(ztop+zbot)/2),(.00265,.0018,ztop-zbot),wire)
    for k in range(nz+1):
        zz=zbot+(ztop-zbot)*k/nz;b.box(((l+r)/2,y+.015,zz),(r-l,.0018,.00245),wire)
    # The insect screen sits on its own removable rebate behind the security bars.
    # It is open geometry, also from the hall side. The two meshes break up the daylight through the bay.
    ix=max(2,round((r-l)/.007));iz=max(2,round((ztop-zbot)/.007))
    for j in range(ix):
        x=l+(j+.43)*(r-l)/ix;b.box((x,y+.038,(ztop+zbot)/2),(.00165,.0013,ztop-zbot),'老单元门 · 风化黑铁')
    for j in range(iz):
        zz=zbot+(j+.47)*(ztop-zbot)/iz;b.box(((l+r)/2,y+.039,zz),(r-l,.0013,.00165),'老单元门 · 风化黑铁')
    if wide:
        xx=hi-.063;zc=zbot-.142
        for side in (-1,1):
            y0=y+side*.024
            # Blackened D pull with bright wear only on the part gripped by a hand.
            for zz in (zc-.086,zc+.146):
                b.ell((xx,y0,zz),(.024,.007,.033),handle,12,8)
            b.tube([(xx,y0,zc-.086),(xx-.011,y0+side*.026,zc-.102),(xx-.035,y0+side*.063,zc-.099),(xx-.049,y0+side*.080,zc-.078),(xx-.050,y0+side*.082,zc+.085),(xx-.044,y0+side*.079,zc+.107),(xx-.030,y0+side*.066,zc+.127),(xx-.010,y0+side*.034,zc+.156),(xx,y0,zc+.146)],[.013,.014,.016,.015,.014,.014,.014,.015,.014],'老单元门 · 风化黑铁',16)
            b.tube([(xx-.050,y0+side*.082,zc-.058),(xx-.050,y0+side*.082,zc+.071)],.0144,handle,16)
            for zz in (zc-.104,zc+.167):b.ell((xx,y0+side*.008,zz),(.0041,.002,.0041),key,8,5)
        b.tube([(xx,y-.023,zc+.213),(xx,y-.039,zc+.213)],.025,key,20)
        b.box((xx,y-.040,zc+.212),(.004,.003,.017),wire)
    else:
        xx=lo+w*.30;zc=zbot-.133
        b.box((xx,y-.046,zc),(.085,.044,.197),'老单元门 · 镇流器灰塑壳')
        b.box((xx,y-.069,zc+.003),(.065,.004,.163),'老单元门 · 按键面板')
        b.box((xx,y-.074,zc+.060),(.039,.006,.014),wire)
        for row in range(4):
            for k in range(3):b.box((xx+(k-1)*.014,y-.075,zc+.023-.017*row),(.009,.005,.009),key)
def assemble(jamb,leaf,inside,cache,W,H,count):
    from courtyard_entry_joinery import hall
    hall(inside,W,H)
    frame='老单元门 · 搭口框';stone='老单元门 · 粗砂灰泥门套'
    steel='老单元门 · 磨亮的旧拉手';Y=.145
    outer=min(W-.11,1.275);h=min(2.305,H-.14);hinge=-outer*.5+.043
    right=outer*.5-.040;clear=right-hinge;w=clear*.683;lat=hinge+w
    for sign in (-1,1):
        edge=(W-outer)/2
        jamb.box((sign*(W/2-edge/2),.109,H/2),(edge,.219,H),stone)
        jamb.box((sign*(outer*.5-.018),Y,h/2),(.039,.091,h),frame)
    jamb.box((0,.108,(h+H)/2),(outer,.22,H-h),stone)
    jamb.box((0,Y,h+.004),(outer,.091,.044),frame)
    jamb.box((0,Y,.014),(outer,.094,.028),'门厅 · 磨石踏步')
    jamb.box((lat+.012,Y+.026,h*.50),(.029,.050,h-.028),frame)
    front(jamb,lat+.010,right,Y,h-.029,False);front(leaf,0,w-.004,0,h-.029,True)
    for zz in (.243,1.10,1.948):
        leaf.tube([(0,-.029,zz-.044),(0,-.029,zz+.044)],.013,steel,12)
    zp=min(H-.084,h+.142);xp=outer*.32;plate='单元搪瓷牌 '+str(count)
    jamb.box((xp,-.006,zp),(.220,.015,.075),frame)
    jamb.face([(xp-.108,-.015,zp-.036),(xp+.108,-.015,zp-.036),(xp+.108,-.015,zp+.036),(xp-.108,-.015,zp+.036)],plate,[(0,0),(1,0),(1,1),(0,1)])
    # Folded outer channel, steel stop and fasteners. The door sits in the plaster reveal.
    for sg in (-1,1):
        at=sg*(outer*.5+.004)
        jamb.box((at,Y-.049,h/2),(.038,.018,h+.026),frame)
        jamb.box((at+sg*.017,Y-.014,h/2),(.009,.074,h+.026),frame)
        for zz in (.21,1.09,2.04):
            jamb.ell((at,Y-.061,zz),(.006,.0022,.006),'老单元门 · 风化黑铁',10,6)
    jamb.box((0,Y-.050,h+.018),(outer+.047,.021,.035),frame)
    # Narrow wall-mounted intercom from the reference. The buttons and screen are recessed in a cast surround.
    reader_x=outer*.5+.145;reader_z=1.32
    jamb.box((reader_x,-.023,reader_z),(.154,.048,.317),'老单元门 · 风化黑铁')
    jamb.box((reader_x,-.050,reader_z),(.135,.012,.298),'老单元门 · 搪瓷键面')
    jamb.box((reader_x,-.059,reader_z+.085),(.101,.010,.071),'老单元门 · 按键面板')
    jamb.box((reader_x,-.065,reader_z+.085),(.079,.003,.047),'门禁机 · 老式蓝色液晶')
    for row in range(4):
        for col in (-1,0,1):jamb.box((reader_x+col*.029,-.058,reader_z+.023-row*.022),(.017,.009,.012),'老单元门 · 按键面板')
    for dx in (-.048,.048):
        for dz in (-.136,.136):jamb.ell((reader_x+dx,-.059,reader_z+dz),(.0046,.0013,.0046),steel,8,5)
    return hinge,Y,w
