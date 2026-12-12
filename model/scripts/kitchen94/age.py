# Physical trim on chairs and dining hutch
layer('07b · 漆面磨损 | Patina')
for i in range(5):mat('划痕'+str(i),tex='chips'+str(i)+'.png',cut=True)
random.seed(322)
for a in list(D.objects):
    if a.type!='MESH' or a.active_material!=mats['红木'] or len(a.data.vertices)!=8:continue
    # each edge mask uses an individual orientation on its own part
    for f in a.data.polygons:
        vs=[a.data.vertices[i].co+f.normal*.00023 for i in f.vertices]
        w,h=(vs[0]-vs[1]).length,(vs[0]-vs[-1]).length
        if max(w,h)<.119:continue
        if h>w:w,h=h,w;vs=vs[1:]+vs[:1]
        kind=min(range(5),key=lambda k:abs(h/w-[.098,.15,.25,.45,.68][k]))
        if random.random()<.5:vs=vs[2:]+vs[:2]
        b=quad(a,'露木',vs,'划痕'+str(kind))
        b.visible_shadow=False
# Rough, faded finish on the wall toward the dining table
mat('灰泥残迹','bcb29e',.91,0,'db19.jpg',rect=(787,140,1150,371))
card(left,'水迹',(-2.251,-.0025,1.28),2.02,2.39,'stain')
card(back,'门顶积灰',(-1.023,-.003,2.688),.83,.182,'dirt')
card(back,'门套',(-.668,-.003,1.264),.084,2.44,'leak')
# subtle dark stroke on trim corners
for g in [a for a in D.objects if a.name.startswith('餐椅') and a.type=='EMPTY']:
    for s in [-1,1]:

        for z in [.252,.39]:
            cy(g,'铆钉',(.163*s,.19,z),.004,.01,'古铜',14,(Q,0,0))
# slight variation and extra chipped cups on shelves
jar(hutch,(-.047,-.227,1.771),.124,.057,'黄铜','古铜','茶',True)
jar(hutch,(-.416,-.393,.926),.132,.041,'酱','黄铜','老酒',True)
jar(table,(-.154,.291,.757),.112,.041,'茶绿','红','',True)
cy(table,'钢杯',(-.15,-.345,.802),.04,.091,'钢',34,b=.004)
ring(table,(-.15,-.345,.847),.041,.002,'钢')
# cast shadows where the cabinet touches the wall
box(left,'深色挂板',(-3.363,-.04,1.011),(.932,.022,.89),'褐')
box(left,'电灯开关',(-.468,-.021,1.364),(.069,.038,.079),'漆1')
box(left,'电键',(-.468,-.043,1.364),(.021,.011,.034),'褐')
line(left,'线', [(-.47,-.015,1.398),(-.47,-.015,2.68),(-.45,-.015,2.736),(-.001,-.016,2.736)],.004,'电线')
for z in [1.49,1.78,2.24,2.63]:box(left,'卡',(-.47,-.018,z),(.02,.023,.012),'锌')


# Sewn cushions and two cloth ties, threaded around the back posts
layer('07c · 椅垫与绑结 | Upholstery')
mat('绢带','b98d74',.83)
mat('褪色织边','c99f84',.81)
mat('旧线','907257',.79)
mat('木塞','673d29',.48)
mat('坐垫印花','b99172',.8,0,'b8763.png',rect=(416,263,783,341))
def lace(p,n,ctrl,w,m):
    ctrl=list(map(V,ctrl))
    pts=[]
    for i in range(len(ctrl)-1):
        a,b,c,d=ctrl[max(0,i-1)],ctrl[i],ctrl[i+1],ctrl[min(i+2,len(ctrl)-1)]
        for j in range(5):
            u=j*.2;pts.append(.5*(2*b+u*(-a+c)+u*u*(2*a-5*b+4*c-d)+u**3*(-a+3*b-3*c+d)))
    pts.append(ctrl[-1]);ringCount=len(pts)
    vs=[]
    for i,v in enumerate(pts):
        tangent=(pts[min(i+1,ringCount-1)]-pts[max(i-1,0)]).normalized()
        t=i/(ringCount-1)
        if i==0:ax=V((0,0,1))
        ax=(ax-ax.dot(tangent)*tangent).normalized()
        by=tangent.cross(ax)
        twist=.41*sin(t*pi*2) if len(ctrl)>10 else 1.24*t+.68*sin(t*pi*2)
        for j in range(10):
            a=tau*j/10
            vs.append(v+(ax*cos(twist)+by*sin(twist))*cos(a)*w/2+(by*cos(twist)-ax*sin(twist))*sin(a)*.00117)
    fs=grid(10,ringCount,True)+[tuple(range(9,-1,-1)),tuple(range(len(vs)-10,len(vs)))]
    return mesh(n,p,vs,fs,m,sm=True)
for idx,ch in enumerate([o for o in D.objects if o.type=='EMPTY' and o.name.startswith('餐椅 ')]):
    seat=group('绗缝坐垫',ch,(0,-.018,.435))
    def seatpt(a,f,z):
        cs,sn=cos(a),sin(a)
        x=copysign(abs(cs)**.255,cs)*.182*f
        y=copysign(abs(sn)**.255,sn)*.164*f
        bump=.00108*sin(26*a+idx)*f**4+.0015*sin(7*a-idx)*f**3
        indentation=sum(.005*exp(-((x-i*.087)**2+(y-j*.081)**2)/.00036) for i in [-1,1] for j in [-1,1])
        return (x,y,z+(bump-indentation if z>.012 else 0))
    pts=[];uv=[]
    profile=[(.84,0),(.962,.002),(.992,.007),(1,.014),(.991,.02),(.971,.025)]
    for j in range(24):
        f=.936-j*.04
        profile.append((f,.028+.01*(1-f**4)-.004*exp(-8*f*f)))
    for f,z in profile:
        for i in range(96):
            v=seatpt(i*pi/48,f,z);pts.append(v);uv.append((.5+v[0]/.372,.5+v[1]/.338))
    fs=grid(96,len(profile),True)+[tuple(range(95,-1,-1)),tuple(range(len(pts)-96,len(pts)))]
    mesh('碎花棉垫',seat,pts,fs,'坐垫印花',sm=True,uv=uv)
    line(seat,'压边绳',[seatpt(i*pi/48,1,.014) for i in range(96)],.00196,'绢带',7,True)
    line(seat,'棉线',[seatpt(i*pi/48,.956,.02758) for i in range(96)],.00122,'褪色织边',7,True)
    for s in [-1,1]:
        for k in [-1,1]:ball(seat,'绗缝扣',(s*.087,k*.081,.032),(.005,.005,.0015),'绢带',12)
        # Actual post extents at tie height |x|=.147…179, y=.154…190
        tie=group('后柱布结 '+('左' if s<0 else '右'),ch)
        def cord(n,path,width=.0075,m='绢带'):
            return lace(tie,n,[(s*x,y,z) for x,y,z in path],width,m)
        cord('里带穿出',[(.121,.136,.448),(.137,.148,.449),(.144,.156,.449),(.144,.182,.449),(.145,.191,.449),(.153,.193,.45),(.179,.193,.451),(.184,.19,.452),(.188,.184,.453)],.009)
        cord('外带绕后',[(.131,.131,.447),(.147,.148,.449),(.172,.149,.453),(.181,.153,.452),(.182,.166,.453),(.183,.178,.453),(.188,.184,.452)],.009,'褪色织边')
        ball(tie,'布结',(s*.189,.184,.453),(.008,.008,.0062),'绢带',14)
        cord('扣结',[(.185,.177,.454),(.193,.178,.458),(.197,.184,.454),(.194,.189,.449),(.186,.188,.447)],.006,'褪色织边')
        cord('返折左襻',[(.189,.181,.455),(.203,.169,.465),(.217,.157,.461),(.215,.154,.452),(.202,.165,.448),(.189,.184,.451)],.006)
        cord('返折右襻',[(.19,.185,.454),(.202,.203,.463),(.207,.218,.458),(.201,.223,.449),(.195,.211,.448),(.189,.186,.451)],.006,'褪色织边')
        z=.32+r(-.028,.038)
        cord('窄带尾',[(.19,.184,.451),(.2,.182,.438),(.202,.175,.414),(.199,.166,.389),(.201,.169,z+.022),(.197,.164,z)],.008)
        cord('短带尾',[(.191,.187,.451),(.197,.197,.439),(.197,.205,.418),(.192,.212,.39),(.189,.21,.374+r(-.014,.012))],.007,'褪色织边')
        for hh in [.80,.855]:
            yy=.202+(hh-.65)*.149
            cy(ch,'榫钉',(s*.1795,yy,hh),.005,.0014,'木塞',16,(0,Q,0))
            cy(ch,'栓',(s*.163,yy+.0176,hh),.0038,.0012,'古铜',16,(Q,0,0))
        for y in [-.166,.167]:
            box(ch,'腿脚磨痕',(s*.163,y,.007),(.035,.039,.013),'木塞',.003)
