# Roof-mounted fire inspection camera, dual public-address horns and searchlight.
px=-.182
g=Mesh()
g.spin((px,0,1.466),(0,0,1),[(0,.206),(.013,.211),(.020,.197),(.042,.191),(.074,.162),(.085,.160)],rail,64)
for j in range(10):
    a=j*tau/10;g.bolt((px+.186*cos(a),.186*sin(a),1.492),(0,0,1),.012)
g.finish('云台 ｜ 固定法兰与安装螺栓',equip)
pan=empty('巡检云台 ｜ 方位轴',equip,(px,0,1.547),root)
g=Mesh();g.spin((px,0,1.547),(0,0,1),[(0,.152),(.012,.157),(.027,.157),(.029,.143),(.051,.143),(.056,.151),(.074,.148),(.109,.124)],iron,64)
g.box((px,0,1.672),(.198,.394,.066),rail)
for s,sd in sides:
    yz=cham_rect(px-.115,1.67,px+.119,2.014,.034)
    g.prism(flat_side(yz,s,.146),(0,s*.040,0),graph)
    yz=cham_rect(px-.083,1.736,px+.088,1.985,.029)
    g.prism(flat_side(yz,s,.185),(0,s*.008,0),deck)
    g.spin((px,s*.191,1.96),(0,s,0),[(0,.073),(.012,.076),(.019,.062),(.023,.046)],iron,36)
    for x in (px-.068,px+.067):
        for z in (1.718,1.981):g.bolt((x,s*.192,z),(0,s,0),.008,steel)
g.finish('云台 ｜ 旋转座与叉形支架',equip,pan,.004)
tilt=empty('巡检云台 ｜ 光学头俯仰轴',equip,(px,0,1.960),pan)
def sensor_shell(name,xc,yc,zc,w,h,length,bodymat,parent):
    face=cham_rect(yc-w/2,zc-h/2,yc+w/2,zc+h/2,min(w,h)*.15)
    g=Mesh()
    rings=[]
    for xx,f in [(xc-length/2,.89),(xc-length/2+.022,1),(xc+length/2-.025,1),(xc+length/2,.94)]:
        rings.append([(xx,yc+(y-yc)*f,zc+(z-zc)*f) for y,z in face])
    g.loft(rings,bodymat);g.finish(name+' ｜ 密封机壳',equip,parent,.004)
    x=xc-length/2
    end_plate(name+' ｜ 光学窗压板',shrink(face,.86),x,-.006,void,equip,parent,.002)
    g=Mesh()
    for dy in [-1,1]:
        for dz in [-1,1]:g.bolt((x-.0065,yc+dy*w*.315,zc+dz*h*.343),(-1,0,0),.0058,steel)
    g.finish(name+' ｜ 压板螺钉',equip,parent)
    return x-.008
def optical_port(g,x,y,z,r,tint):
    axis=(-1,0,0)
    g.spin((x,y,z),axis,[(-.003,r*.94),(.001,r),(.006,r*.97),(.011,r*.88),(.011,r*.78),(.002,r*.74)],iron,48,True,True)
    g.spin((x,y,z),axis,[(0,r*.80),(.004,r*.76),(.008,r*.64),(.010,r*.46)],tint,48)
    g.spin((x-.009,y,z),axis,[(0,r*.40),(.001,r*.35)],lenscore,32)
    g.spin((x-.011,y-r*.22,z+r*.24),axis,[(0,r*.12),(.001,r*.08)],tint,16)
x=sensor_shell('中央双目热成像头',px-.018,0,2.006,.264,.333,.292,graph,tilt)
g=Mesh();optical_port(g,x,0,2.076,.059,violet);optical_port(g,x,0,1.940,.049,optic)
g.box((px-.122,0,2.180),(.142,.215,.015),rail)
g.finish('主摄双物镜与遮阳眉',equip,tilt,.002)
for s,sd in sides:
    yc=s*.265
    g=Mesh();g.rod((px,s*.164,1.958),(px,s*.244,1.958),.045,iron)
    g.finish(sd+'副摄横轴',equip,tilt)
    x=sensor_shell(sd+'广角副摄',px+.015,yc,1.991,.142,.183,.245,deck,tilt)
    g=Mesh();optical_port(g,x,yc,2.016,.043,optic if s<0 else violet);optical_port(g,x,yc,1.939,.019,optic)
    g.finish(sd+'副摄镜片与状态窗',equip,tilt)
    g=Mesh()
    for j in range(5):g.box((px+.002+j*.021,yc+s*.071,1.985),(.005,.006,.086),rail)
    g.finish(sd+'副摄散热筋',equip,tilt,.001)
g=Mesh()
g.sweep([(px+.146,.053,2.018),(px+.207,.055,2.011),(px+.226,.070,1.922),(px+.194,.093,1.812),(px+.158,.097,1.747),(px+.125,.086,1.62)],.0105,seal,.052,12)
g.finish('云台 ｜ 后置线束护套',equip,pan)
# Exponential horns consist of a return lip, thick shell, dark horn interior and central phase plug.
for s,sd in sides:
    x0=-.507;yc=s*.456;zc=1.625
    g=Mesh()
    g.box((x0+.092,yc,1.475),(.202,.139,.021),rail)
    for u in [-1,1]:
        g.box((x0+.102,yc+u*.075,1.540),(.052,.014,.123),iron)
        g.bolt((x0+.103,yc+u*.086,1.58),(0,u,0),.016)
    g.finish(sd+'广播扬声器 ｜ U 型座',equip,bev=.004)
    horn=empty(sd+'扩音器 ｜ 调仰转轴',equip,(x0+.103,yc,1.588),root)
    g=Mesh();rings=[]
    for dx,w,h,cz in [( .222,.086,.088,-.014),(.121,.103,.098,-.008),(.034,.192,.151,-.004),(-.069,.268,.193,.005),(-.076,.272,.197,.005),(-.076,.247,.172,.005),(-.064,.245,.170,.005),(.028,.164,.114,-.004),(.106,.061,.051,-.008)]:
        yz=cham_rect(yc-w/2,zc+cz-h/2,yc+w/2,zc+cz+h/2,min(.022,w*.15))
        rings.append(g.verts([(x0+dx,y,z) for y,z in yz]))
    g.face(rings[0],graph);g.face(rings[-1],void)
    for j,(a,b) in enumerate(zip(rings,rings[1:])):g.bridge(a,b,graph if j<4 else (iron if j==4 else void))
    g.spin((x0+.110,yc,zc-.010),(-1,0,.04),[(0,.024),(.068,.023),(.088,.031),(.094,.025),(.100,.012)],steel,32)
    g.finish(sd+'扩音器 ｜ 折角号筒与中心声锥',equip,horn,.0014)
# Searchlight: broad front optic, peripheral LED modules, side fins and a rear power lead.
sx=-1.158;sz=roof_z(sx)
g=Mesh()
g.spin((sx,0,sz+.010),(0,0,1),[(0,.118),(.018,.123),(.037,.106),(.060,.083)],rail,48)
g.spin((sx,0,sz+.067),(0,0,1),[(0,.076),(.016,.083),(.028,.074),(.045,.072)],iron,48)
for s,sd in sides:
    g.box((sx,s*.074,sz+.142),(.109,.018,.121),graph)
    g.spin((sx,s*.081,sz+.178),(0,s,0),[(0,.035),(.013,.034),(.016,.023)],steel,24)
g.finish('车首巡检照明 ｜ 底座与俯仰叉架',equip,bev=.003)
center=V((sx,0,sz+.186));spot=empty('巡检探照灯 ｜ 俯仰轴',equip,center,root)
axis=V((-1,0,.15)).normalized()
g=Mesh()
g.spin(center,axis,[(-.119,.045),(-.112,.057),(-.054,.061),(-.039,.065),(.030,.065),(.043,.062),(.114,.078),(.139,.084),(.180,.084),(.188,.080),(.190,.069),(.178,.062)],rail,56)
for h,r in [(-.072,.063),(-.028,.069),(.031,.068),(.075,.075),(.109,.079),(.151,.086),(.170,.086)]:
    g.spin(center,axis,[(h-.002,r-.004),(h,r),(h+.003,r),(h+.005,r-.003)],iron,48)
u,v,ax=axes(axis);face=center+ax*.190
g.spin(face,axis,[(0,.066),(.002,.066)],lenscore,48)
g.spin(face,axis,[(.002,.038),(.004,.041),(.008,.036)],bright,40)
g.spin(face,axis,[(.008,.032),(.011,.028),(.013,.019)],optic,40)
for j in range(12):
    a=j*tau/12;at=face+.053*(cos(a)*u+sin(a)*v)
    g.spin(at,axis,[(.002,.0072),(.005,.006)],reflect,12)
g.finish('巡检探照灯 ｜ 同轴镜组与环形补光灯',equip,spot)
g=Mesh();g.sweep([center-axis*.116,center+V((.147,0,-.006)),center+V((.17,.022,-.055)),center+V((.152,.045,-.098)),center+V((.098,.060,-.105))],.008,seal,.026)
g.finish('巡检灯电源护套',equip)
# Rear warning light mounted on bridge feet. Alternating red / clear fluted optical segments.
bx=1.198; basez=roof_z(bx)
g=Mesh()
for s,sd in sides:
    y=s*.455
    g.sweep([(bx-.105,y,basez),(bx-.073,y,1.537),(bx+.073,y,1.537),(bx+.103,y,basez)],.015,rail,.028)
    for x in (bx-.101,bx+.101):g.box((x,y,basez+.006),(.071,.092,.014),dark)
g.box((bx,0,1.549),(.169,1.194,.030),rail)
g.finish('长排警灯 ｜ 跨接支架及底框',equip,bev=.011)
g=Mesh()
for j in range(12):
    y=-.544+j*.099
    m=signal if j in (0,1,2,9,10,11) else steel
    g.box((bx,y,1.588),(.150,.095,.059),m)
    for k in range(4):
        yy=y+(k-1.5)*.019
        for f in [-1,1]:
            g.box((bx+f*.0765,yy,1.584),(.004,.008,.028),lightred if m==signal else reflect)
    g.box((bx,y,1.619),(.123,.093,.005),m)
g.finish('警示灯 ｜ 红白分仓棱镜与 LED 阵列',equip,bev=.004)
g=Mesh();x=1.495;y=-.544;z=roof_z(x)
g.spin((x,y,z),(0,0,1),[(-.012,.042),(.013,.041),(.021,.029),(.053,.021),(.075,.017),(.094,.012),(.280,.005),(.457,.0037)],rail,24)
for j in range(9):g.spin((x,y,z+.029+j*.005),(0,0,1),[(0,.020-j*.0005),(.002,.0205-j*.0005)],seal,16)
g.finish('后置通信鞭状天线',equip)
