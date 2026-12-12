# 主承载梁、舱体截面与外缘轮拱
AX=[-1.155,.475,1.305]
TRACK=.822
R=.392
sides=[(-1,'左'),(1,'右')]
stations=[
(-1.735,.665,1.045,.953,.795,.602),
(-1.627,.681,1.089,.997,.833,.641),
(-1.533,.821,1.128,1.034,.833,.647),
(-1.448,.887,1.164,1.075,.833,.650),
(-.895,.887,1.354,1.194,.833,.664),
(-.806,.848,1.383,1.215,.833,.666),
(-.631,.551,1.444,1.247,.833,.670),
(-.598,.444,1.455,1.251,.833,.670),
(-.457,.423,1.47,1.263,.833,.670),
(.002,.423,1.47,1.263,.833,.670),
(.056,.645,1.47,1.263,.833,.670),
(.201,.855,1.47,1.263,.833,.670),
(.267,.889,1.47,1.263,.833,.670),
(.986,.889,1.47,1.263,.833,.670),
(1.007,.889,1.467,1.263,.833,.670),
(1.445,.889,1.457,1.263,.833,.665),
(1.560,.889,1.375,1.258,.833,.665),
(1.682,.797,1.285,1.235,.826,.656)]
def station_ring(t):
    x,lo,hi,sh,w,tw=t
    return [(x,-w,lo),(x,w,lo),(x,w,sh),(x,tw,hi),(x,-tw,hi),(x,-w,sh)]
for i,(a,b) in enumerate(zip(stations,stations[1:])):
    # The centre hood, red flanks and rear module are distinct stampings.
    m=red if b[0]<=-.806 or a[0]>=1.007 else graph
    roof=deck if a[0]<.986 else (seal if a[0]<1.007 else red)
    if a[0]==.986:m=seal
    g=Mesh();g.loft([station_ring(a),station_ring(b)],m,[dark,m,m,roof,m,m])
    # Weld the consecutive cross sections of each colour zone into one editable shell below.
    if i==0:sections=[]
    sections.append((m,roof,a,b))
# Build continuous shell with shared vertices. Interior transitions do not create duplicate end caps.
g=Mesh();rr=[g.verts(station_ring(t)) for t in stations]
g.face(rr[0][::-1],graph);g.face(rr[-1],red)
for i,(m,roof,a,b) in enumerate(sections):
    for j,mj in enumerate([dark,m,m,roof,m,m]):
        k=(j+1)%6;g.face([rr[i][j],rr[i][k],rr[i+1][k],rr[i+1][j]],mj)
g.finish('折面车壳 ｜ 红色翼板与石墨主舱',hull,bev=.005)
def roof_z(x):
    for a,b in zip(stations,stations[1:]):
        if a[0]-.00001<=x<=b[0]+.00001:return a[2]+(b[2]-a[2])*(x-a[0])/(b[0]-a[0])
    return 1.285
# The inner belly remains narrow around the tyres and carries the side access footwell.
block('防护底壳 ｜ 中央电池包',(-.10,0,.571),(2.92,.91,.30),dark,chassis,bev=.044)
g=Mesh()
for s,sd in sides:
    g.box((-.04,s*.357,.403),(3.20,.098,.145),dark)
for x in [-1.38,-.72,.00,.78,1.52]:g.box((x,0,.427),(.081,.86,.102),iron)
g.finish('梯形车架 ｜ 双纵梁与五根横梁',chassis,bev=.009)
# Axles, joints, differentials and coilovers.
g=Mesh()
for k,x in enumerate(AX):
    g.spin((x,0,R),(0,1,0),[(-.18,.071),(-.12,.106),(-.055,.122),(.065,.12),(.13,.085),(.19,.067)],iron,32)
    g.rod((x,-.72,R),(x,.72,R),.044,dark,22)
    for s,sd in sides:
        g.spin((x,s*.565,R),(0,s,0),[(0,.055),(.026,.066),(.052,.047),(.077,.058),(.097,.044)],seal,20)
        for off in [-.105,.105]:
            g.rod((x+off,s*.38,.396),(x,s*.71,R-.014),.030,iron)
        a=V((x+.088,s*.601,.399));b=V((x-.034,s*.638,.832));kvec=(b-a).normalized()
        u,v,_=axes(kvec)
        g.rod(a,b,.023,steel)
        g.rod(a,a+(b-a)*.49,.039,dark)
        for t in (.09,.88):g.spin(a+(b-a)*t,kvec,[(0,.062),(.015,.064)],iron,24)
        spring=[]
        for j in range(129):
            t=j/128;theta=t*tau*7
            spring.append(a+(b-a)*(.139+.724*t)+.047*(cos(theta)*u+sin(theta)*v))
        g.tube(spring,.009,yellow,8)
for a,b in zip(AX,AX[1:]):
    g.rod((a,0,.397),(b,0,.397),.027,iron,16)
    for x in (a+.17,b-.17):g.spin((x,0,.397),(1,0,0),[(-.023,.046),(.023,.046)],steel,12)
g.finish('传动与悬挂 ｜ 三桥、半轴与六组黄色螺旋弹簧',chassis)
def arch_strip(path,s,name):
    # lower lip runs along the profile, with a taper and a broad bevel across its outside edge.
    g=Mesh();rings=[]
    for x,z in path:
        rings.append([(x,s*.819,z+.012),(x,s*.819,z+.074),(x,s*.917,z+.080),
            (x,s*.969,z+.041),(x,s*.974,z+.013),(x,s*.953,z-.008),(x,s*.865,z-.008)])
    g.loft(rings,fend);g.finish(name,hull,bev=.005)
frontarch=[(-1.604,.779),(-1.485,.796),(-1.395,.873),(-1.353,.890),(-.887,.890),(-.802,.870),(-.635,.584),(-.608,.441)]
reararch=[(.003,.451),(.052,.635),(.188,.855),(.264,.909),(1.539,.909),(1.608,.880),(1.670,.801)]
rng=random.Random(601)
for s,sd in sides:
    arch_strip(frontarch,s,sd+'前轮眉 ｜ 折线护翼')
    arch_strip(reararch,s,sd+'后双轮眉 ｜ 一体护翼')
    fast=Mesh();chip=Mesh()
    for path in [frontarch,reararch]:
        for (x,z),(xx,zz) in zip(path,path[1:]):
            length=math.hypot(xx-x,zz-z);num=max(1,round(length/.217))
            for j in range(num):
                t=(j+.48)/num
                fast.bolt((x+(xx-x)*t,s*.972,z+(zz-z)*t+.025),(0,s,0),.010,steel)
            for j in range(int(length*30)):
                t=rng.random();cx=x+(xx-x)*t;cz=z+(zz-z)*t+.044+rng.uniform(-.005,.002)
                w=rng.uniform(.001,.006);chip.prism([(cx,s*.966,cz),(cx+w,s*.966,cz+.0006),(cx+w*.64,s*.966,cz+.0018)],(0,s*.00045,0),dust)
    fast.finish(sd+'轮眉螺钉',hull)
    chip.finish(sd+'轮眉外缘 ｜ 局部砂石擦痕',hull)
    # Front access panel and centre footwell hatch; each opens about its hinge pin.
    p1=cham_rect(-.692,.853,-.454,1.225,.016)
    side_plate(sd+'控制舱门框',p1,s,.833,.004,seal)
    door=empty(sd+'控制舱门铰轴',hull,(-.68,s*.842,1.037),root)
    side_plate(sd+'控制舱门板',cham_rect(-.686,.860,-.460,1.218,.013),s,.837,.007,graph,parent=door)
    pa=cham_rect(-.574,.457,-.005,.684,.024)
    side_plate(sd+'电池检修门密封圈',pa,s,.834,.006,seal)
    battery=empty(sd+'电池检修门下铰轴',hull,(-.29,s*.85,.466),root)
    side_plate(sd+'电池检修盖',cham_rect(-.565,.466,-.014,.676,.019),s,.841,.010,iron,parent=battery)
    g=Mesh()
    for x in (-.51,-.074):
        g.box((x,s*.855,.569),(.042,.011,.094),void)
        g.box((x,s*.865,.570),(.014,.016,.062),steel)
    for x in (-.536,-.041):
        for z in (.486,.652):g.bolt((x,s*.854,z),(0,s,0),.0085)
    g.finish(sd+'检修盖 ｜ 锁扣与压紧件',hull,battery,.002)
    tri=[(-.255,.524),(-.194,.524),(-.2245,.589)]
    side_plate(sd+'电气警告标志',tri,s,.852,.001,warn,graphics,battery,.0005)
    side_plate(sd+'高压闪电符号',[(-.224,.576),(-.238,.548),(-.226,.548),(-.231,.531),(-.209,.559),(-.221,.558)],s,.854,.0006,void,graphics,battery,.0002)
    side_print(sd+'设备序列铭牌',s,-.659,-.54,1.016,1.067,.846,'电气检修铭牌',door)
    g=Mesh();g.box((-.486,s*.848,1.034),(.028,.018,.085),void);g.box((-.487,s*.862,1.035),(.012,.019,.060),steel)
    for z in (.911,1.162):g.rod((-.679,s*.852,z-.025),(-.679,s*.852,z+.026),.009,iron,12)
    g.finish(sd+'小舱门 ｜ 把手及合页',hull,door,.002)
    # Side print sits under the upper crease on both flanks.
    side_print(sd+'侧面巡检车标',s,-.397,.958,1.037,1.209,.8345,'车侧中英文字标')
    side_print(sd+'车组车号',s,1.17,1.589,.974,1.077,.8346,'车组编号')
    for i in range(3):
        x=1.11+i*.154
        side_plate(sd+'尾舱斜杠 '+str(i+1),[(x,1.118),(x+.068,1.118),(x+.144,1.224),(x+.075,1.224)],s,.8341,.0007,warn,graphics,bev=0)
    # Reflective tape follows the footwell outline, breaking at the access seam.
    side_plate(sd+'腰线反光黄带',[(-.606,.788),(.094,.788),(.129,.843),(-.642,.843)],s,.834,.001,warn,graphics,bev=0)
    for i in range(5):
        a=-.594+i*.135;b=a+.131
        side_plate(sd+'红白反光节 '+str(i+1),[(a,.734),(b,.734),(b+.006,.780),(a-.006,.780)],s,.834,.001,red if i%2==0 else reflect,graphics,bev=0)
    g=Mesh()
    g.sweep([(-.556,s*.794,.421),(-.556,s*.940,.385),(-.507,s*.969,.377),(-.082,s*.969,.377),(-.032,s*.941,.385),(-.032,s*.798,.42)],.022,steel)
    g.box((-.291,s*.898,.391),(.449,.124,.022),dark)
    for j in range(15):
        x=-.496+j*.029
        g.rod((x,s*.855,.404),(x+.022,s*.935,.404),.0053,steel,8)
    g.finish(sd+'防滑登车踏板',hull,bev=.002)
# Bonnet fittings are seated on the sloping deck.
def roof_poly(xy,dh=.0):
    return [(x,y,roof_z(x)+dh) for x,y in xy]
def roof_plate(name,xy,t,m,dh=.001,c=hull):
    return shape(name,roof_poly(xy,dh),(0,0,t),m,c,bev=.003)
def top_rect(x1,y1,x2,y2,r=.025):return cham_rect(x1,y1,x2,y2,r)
roof_plate('前机盖 ｜ 周向密封条',top_rect(-1.65,-.399,-.687,.399),.009,seal)
roof_plate('前机盖 ｜ 中央可拆板',top_rect(-1.642,-.39,-.697,.390),.012,deck,.009)
for s,sd in sides:
    xy=[(-1.535,s*.436),(-.747,s*.426),(-.685,s*.62),(-1.477,s*.609)]
    roof_plate(sd+'引擎盖导风格栅',xy,.009,void,.009)
    g=Mesh()
    for j in range(13):
        x=-1.466+j*.054
        g.prism(roof_poly([(x,s*.446),(x+.013,s*.446),(x+.038,s*.596),(x+.026,s*.596)],.017),(0,0,.012),iron)
    for x in (-1.48,-.746):
        for y in (.43,.61):g.bolt((x,s*y,roof_z(x)+.021),(0,0,1),.010)
    g.finish(sd+'百叶窗 ｜ 十三片斜叶',hull,bev=.0017)
    for x in (-1.50,-.836):
        g=Mesh();z=roof_z(x)+.037
        g.box((x,s*.356,z),(.072,.032,.016),rail)
        g.sweep([(x-.020,s*.356,z+.003),(x-.020,s*.356,z+.026),(x+.024,s*.356,z+.038),(x+.024,s*.356,z+.013)],.0055,steel,.011,10)
        g.finish(sd+'机盖快拆扣 '+str(x),hull,bev=.0015)
    g=Mesh()
    for x in (-.43,-.05,.41,.935,1.038,1.423,1.57):
        for z in (1.244,.972):
            g.bolt((x,s*.835,z),(0,s,0),.009,iron)
    g.finish(sd+'侧围可见紧固件',hull)
# Flush service lids, luggage bridge and rear panel hardware
for s,sd in sides:
    roof_plate(sd+'尾舱顶盖密封',top_rect(.388,s*.40,.953,s*.601) if s>0 else top_rect(.388,-.601,.953,-.4),.007,seal)
    roof_plate(sd+'尾舱顶盖',top_rect(.394,min(s*.407,s*.594),.947,max(s*.407,s*.594)),.008,deck,.007)
    g=Mesh()
    g.sweep([(.17,s*.455,1.468),(.198,s*.455,1.526),(.265,s*.455,1.537),(.813,s*.455,1.537),(.849,s*.455,1.521),(.896,s*.455,1.466)],.016,rail,.035)
    for x in (.18,.889):g.box((x,s*.455,1.483),(.085,.068,.020),dark)
    g.finish(sd+'车顶设备护轨',hull,bev=.003)
