# Wheels are assembled at the front axle first. Linked mesh copies on the rear axles retain editable materials.
steering=[];rollers=[]
for s,sd in sides:
    wheel_parts=[]
    x,y,z=AX[0],s*TRACK,R
    king=empty(sd+'前轮 ｜ 主销转向',wheels,(x,s*(TRACK-.079),z),root)
    steering.append((s,king))
    hub=empty(sd+'前轮 ｜ 轮轴滚动',wheels,(x,y,z),king)
    rollers.append((0,s,hub))
    def part(g,name,bev=0):
        obj=g.finish(sd+'前轮 ｜ '+name,wheels,hub,bev,origin=(x,y,z));wheel_parts.append(obj)
    def wheelpoint(a,h,r):
        return (x+r*cos(a),y+s*h,z+r*sin(a))
    g=Mesh();tire_side=[(-.125,.189),(-.147,.200),(-.152,.222),(-.158,.255),(-.158,.295),(-.148,.325),(-.129,.350),(-.110,.360),(-.075,.365),(0,.366),(.075,.365),(.110,.360),(.129,.350),(.148,.325),(.158,.295),(.158,.255),(.152,.222),(.147,.200),(.125,.189)]
    g.spin((x,y,z),(0,s,0),tire_side,rubber,96,True,True)
    part(g,'充气胎体与圆弧胎肩')
    g=Mesh();count=40
    # 错列的厚肩块与反向中心爪。每块留真实排泥沟、折角割纹和拔模倒角。
    for j in range(count):
        for side in [-1,1]:
            for row in range(2):
                parity=(j+(side>0))%2
                if row:
                    pattern=[(-.393,.105),(-.204,.018),(.287,.014),(.360,.118),(.373,.356),(.226,.432),(.229,.523),(.374,.554),(.376,.833),(.250,.983),(-.122,1.031),(-.294,.911),(-.321,.659),(-.195,.580),(-.179,.469),(-.363,.439)]
                else:
                    pattern=[(-.35,.077),(-.23,-.009),(.181,.029),(.386,.263),(.336,.497),(.226,.546),(.18,.60),(.363,.682),(.288,.861),(.147,.958),(-.233,.992),(-.376,.761),(-.295,.588),(-.349,.436),(-.459,.395)]
                def lugpoint(u,v,layer):
                    if row:
                        h=.080+v*(.073 if parity else .067)
                        ang=j+.46*(side>0)+.28+(.51*v+.084*parity+.94*u)*side
                    else:
                        h=.003+v*.072
                        ang=j+.46*(side>0)+(-.53*v+.049*parity+.95*u)*side
                    base=.3655-max(0,h-.085)*.25-max(0,h-.122)*.66
                    top=R-max(0,h-.073)*.105-max(0,h-.118)*.86
                    return wheelpoint(ang*tau/count,h*side,base-.006 if not layer else top+layer-.004)
                rings=[]
                for fac,lift in [(1.04,0),(.979,.00085),(.894,.004)]:
                    rings.append([lugpoint(u*fac,.5+(v-.5)*fac,lift) for u,v in pattern])
                g.loft(rings,blockrub)
                line=[(-.229,.270),(-.114,.328),(-.015,.309),(.079,.355),(.258,.304)] if row else [(-.268,.694),(-.118,.675),(.02,.748),(.137,.696),(.215,.732)]
                cuts=[]
                for u,v in line:
                    cuts.append([lugpoint(u,v+dy,h) for dy,h in [(-.019,.00315),(.019,.00315),(.014,.00423),(-.014,.00423)]])
                g.loft(cuts,void)
    part(g,'四列交错人字越野胎块')
    g=Mesh();axis=(0,s,0)
    for h,r in [(.155,.226),(.159,.249),(.159,.302),(.148,.323)]:
        g.spin((x,y,z),axis,[(h-.0015,r-.0014),(h+.001,r-.0014),(h+.0014,r+.0013),(h-.0015,r+.0014)],rubber,80,True,True)
    part(g,'硫化细筋与防擦环')
    g=Mesh()
    g.spin((x,y,z),axis,[(-.128,.172),(-.131,.195),(-.124,.202),(-.097,.195),(.114,.192),(.140,.202),(.150,.199),(.150,.183),(.137,.176),(.113,.174)],wheelmetal,72,True,True)
    g.spin((x,y,z),axis,[(.128,.180),(.145,.185),(.148,.193),(.142,.195),(.136,.193)],steel,72,True,True)
    g.spin((x,y,z),axis,[(.068,.083),(.107,.091),(.111,.110),(.091,.123),(.072,.118)],wheelmetal,72,True,True)
    # A pressed steel dish with nine recessed round-ended ventilation holes.
    shared={}
    def index(pt):
        key=tuple(round(v,7) for v in pt)
        if key not in shared:shared[key]=g.verts([pt])[0]
        return shared[key]
    for j in range(9):
        sector=j*tau/9; ang_half=pi/9; rad_mid=.1415; rad_half=.0415
        rimloops=[[] for _ in range(5)]
        for q in range(16):
            u=cos(q*tau/16);v=sin(q*tau/16);t=max(abs(u),abs(v))
            edges=(sector+ang_half*u/t,rad_mid+rad_half*v/t)
            hole=(sector+.143*u,rad_mid+.025*v)
            lip=(sector+.161*u,rad_mid+.0275*v)
            for loop,(a,r),h in zip(rimloops,[edges,lip,hole,hole,edges],[.0,-.0007,-.0032,-.014,-.014]):
                ax=.102+14.2*(r-.143)**2+h
                loop.append(index(wheelpoint(a,ax,r)))
        a,b,c,d,e=rimloops
        for n in range(16):
            h=(n+1)%16
            for one,two in [(a,b),(b,c),(c,d),(d,e)]:g.face((one[n],one[h],two[h],two[n]),wheelmetal,True)
            # Join the inner and outer concentric lips, while neighbouring sectors share the lateral edges.
            v1=sin(n*tau/16);u1=cos(n*tau/16);v2=sin(h*tau/16);u2=cos(h*tau/16)
            if abs(v1)>=abs(u1)-1e-8 and abs(v2)>=abs(u2)-1e-8 and v1*v2>0:
                g.face((e[n],e[h],a[h],a[n]),wheelmetal,True)


    g.spin((x,y,z),axis,[(.06,.077),(.109,.095),(.126,.089),(.127,.072),(.146,.068),(.157,.056)],iron,48)
    part(g,'九孔冲压轮盘与卷边轮辋',.0017)
    g=Mesh()
    for j in range(8):
        a=tau*j/8
        g.bolt(wheelpoint(a,.129,.082),axis,.012,bright)
    for j in range(18):
        g.bolt(wheelpoint(tau*j/18,.146,.190),axis,.0048,iron)
    p=V(wheelpoint(.63,.132,.169));g.rod(p,p+V((0,s*.024,.006)),.005,seal,12)
    part(g,'轮毂螺母、气嘴与压圈螺钉')
    wid=.343
    label=side_print(sd+'前轮 ｜ 硫化胎字',s,x-wid,x+wid,z-wid,z+wid,TRACK+.160,'轮胎硫化侧壁字',hub);wheel_parts.append(label)
    for k in [1,2]:
        dx=AX[k]-x;axle='中轮' if k==1 else '后轮'
        h=empty(sd+axle+' ｜ 轮轴滚动',wheels,(AX[k],y,z),root);rollers.append((k,s,h))
        for old in wheel_parts:
            o=old.copy();o.data=old.data;o.name=old.name.replace('前轮',axle)
            register(o,graphics if old==label else wheels,origins[old]+V((dx,0,0)),h)
# Grille, LED eyes and the winch are separate from the monocoque.
def end_plate(name,yz,x,dx,m,c,parent=None,bev=.003):
    return shape(name,[(x,y,z) for y,z in yz],(dx,0,0),m,c,parent,bev)
def end_ring(g,yz,inner,x,dx,m):
    a=g.verts([(x,y,z) for y,z in yz]);b=g.verts([(x,y,z) for y,z in inner])
    c=g.verts([(x+dx,y,z) for y,z in yz]);d=g.verts([(x+dx,y,z) for y,z in inner])
    for i in range(len(a)):
        j=(i+1)%len(a)
        for face in [(a[i],a[j],b[j],b[i]),(c[i],d[i],d[j],c[j]),(a[i],c[i],c[j],a[j]),(b[i],b[j],d[j],d[i])]:g.face(face,m)
def shrink(poly,scale):
    center=sum((V(p) for p in poly),V((0,0)))/len(poly)
    return [tuple(center+(V(p)-center)*scale) for p in poly]
grille=[(-.445,.970),(-.386,1.016),(.386,1.016),(.445,.970),(.392,.756),(.336,.716),(-.336,.716),(-.392,.756)]
end_plate('前脸 ｜ 深凹冷却风道',grille,-1.736,-.013,void,front,bev=.009)
g=Mesh();end_ring(g,grille,shrink(grille,.91),-1.747,-.030,iron);g.finish('中网 ｜ 八角压铸护圈',front,bev=.0035)
g=Mesh();r=.026
for j in range(-3,4):
    zz=.867+j*r*1.5
    for i in range(-10,11):
        yy=(i+(j%2)*.5)*math.sqrt(3)*r
        if abs(yy)>.365 or zz<.762 or zz>.981 or (abs(yy)>.333 and zz<.798):continue
        ext=[(yy+r*cos(pi/6+k*tau/6),zz+r*sin(pi/6+k*tau/6)) for k in range(6)]
        end_ring(g,ext,shrink(ext,.876),-1.750,-.013,rail)
g.finish('中网 ｜ 立体蜂窝金属格',front)
g=Mesh();g.spin((-1.77,0,.875),(-1,0,0),[(0,.046),(.007,.049),(.011,.043)],steel,6,False)
g.spin((-1.78,0,.875),(-1,0,0),[(0,.035),(.004,.035)],graph,6,False)
g.finish('车鼻六角徽章',front,bev=.001)
for s,sd in sides:
    bezel=[(s*y,z) for y,z in [(.445,.968),(.722,1.005),(.771,.980),(.758,.863),(.500,.835),(.459,.872)]]
    end_plate(sd+'前灯 ｜ 斜切翼形灯框',bezel,-1.734,-.025,red,front,bev=.012)
    small=shrink(bezel,.88)
    end_plate(sd+'前灯 ｜ 黑色光室',small,-1.756,-.017,lenscore,front,bev=.005)
    g=Mesh()
    for y0,z0 in [(.542,.903),(.674,.928)]:
        g.spin((-1.771,s*y0,z0),(-1,0,0),[(0,.053),(.007,.054),(.014,.048)],iron,24)
        g.spin((-1.784,s*y0,z0),(-1,0,0),[(0,.041),(.006,.037),(.009,.028)],reflect,24)
        g.spin((-1.792,s*y0,z0),(-1,0,0),[(0,.025),(.004,.022)],white,20)
    g.sweep([(-1.779,s*.496,.941),(-1.779,s*.713,.970),(-1.779,s*.735,.955),(-1.779,s*.731,.935)],.0065,white,.012)
    g.finish(sd+'双投射灯与日行灯导光条',front)
    g=Mesh()
    g.box((-1.333,s*.844,1.036),(.114,.022,.044),seal)
    g.box((-1.333,s*.858,1.037),(.087,.009,.028),amber)
    g.finish(sd+'翼板琥珀侧标灯',front,bev=.004)
# Rounded bumper frame with end returns and chassis hangers.
g=Mesh()
for z in (.418,.709):
    g.rod((-1.891,-.397,z),(-1.891,.397,z),.030,rail,20)
for s,sd in sides:
    g.sweep([(-1.891,s*.361,.709),(-1.887,s*.473,.709),(-1.832,s*.749,.742),
             (-1.793,s*.854,.731),(-1.784,s*.884,.681),(-1.784,s*.886,.523),
             (-1.801,s*.866,.476),(-1.844,s*.745,.450),(-1.887,s*.461,.420),(-1.892,s*.357,.418)],.032,rail,.069,20)
    for z in (.436,.687):
        g.sweep([(-1.824,s*.803,z),(-1.71,s*.822,z),(-1.608,s*.755,z-.014)],.022,dark,.034,12)
    g.box((-1.863,s*.382,.564),(.086,.077,.360),iron)
    for z in (.441,.682):g.bolt((-1.908,s*.382,z),(-1,0,0),.014,steel)
    g.box((-1.689,s*.346,.464),(.305,.074,.084),dark)
    g.box((-1.757,s*.654,.568),(.134,.166,.134),void)
    for j in [-1,1]:
        for k in [-1,1]:
            p=(-1.827,s*.654+j*.033,.568+k*.028)
            g.spin(p,(-1,0,0),[(0,.027),(.004,.027),(.008,.023)],steel,20)
            g.spin((p[0]-.007,p[1],p[2]),(-1,0,0),[(0,.022),(.005,.019),(.007,.014)],white,20)
g.finish('前防撞杠 ｜ 环抱钢管与四眼辅助灯',front,bev=.003)


g=Mesh()
g.spin((-1.771,0,.509),(0,1,0),[(-.275,.061),(-.232,.063),(-.226,.076),(-.177,.076),(-.173,.052),(.168,.052),(.170,.083),(.222,.083),(.226,.061),(.274,.060)],dark,36)
for i in range(29):
    y=-.160+i*.0113
    g.spin((-1.775,y,.512),(0,1,0),[(-.005,.052),(-.003,.058),(.003,.058),(.005,.052)],steel,28)
g.rod((-1.848,-.19,.448),(-1.848,.19,.448),.018,bright,20)
for s,sd in sides:
    g.box((-1.765,s*.23,.433),(.14,.048,.075),iron)
    g.spin((-1.872,s*.478,.335),(0,s,0),[(-.015,.023),(.016,.023)],bright,16)
    pts=[(-1.88,s*.478+y,.298+.043*cos(t)) for t,y in [(j*tau/32,.032*sin(j*tau/32)) for j in range(33)]]
    g.tube(pts,.0095,red,10)
    g.box((-1.861,s*.478,.350),(.056,.029,.058),iron)
g.box((-1.848,.052,.426),(.017,.030,.139),red);g.finish('牵引绞盘 ｜ 卷筒、导绳器与红色拖带',front,bev=.0018).location.z+=.052
g=Mesh()
g.loft([[(-1.799,-.35,.350),(-1.799,.35,.350),(-1.783,.35,.364),(-1.783,-.35,.364)],
        [(-1.569,-.29,.222),(-1.569,.29,.222),(-1.554,.29,.241),(-1.554,-.29,.241)]],iron)
for y in (-.249,-.124,0,.124,.249):
    g.rod((-1.763,y,.326),(-1.599,y,.237),.0095,steel,10)
g.finish('前桥斜置防护滑板',front,bev=.003).location.x-=.081
# Rear hatch has real hinges; a recessed service connection panel sits behind it.
p=cham_rect(-.575,.800,.575,1.260,.032)
end_plate('尾门 ｜ 外缘密封座',p,1.682,.008,seal,rear,bev=.006)
g=Mesh();g.box((1.693,0,1.022),(.009,.93,.322),dark)
for y in [-.34,-.22,-.10]:
    g.spin((1.700,y,1.045),(1,0,0),[(0,.038),(.020,.037),(.022,.029)],iron,16)
    g.spin((1.718,y,1.045),(1,0,0),[(0,.023),(.007,.022)],seal,12)
g.finish('尾部检修界面 ｜ 防尘接头',rear,bev=.002)
hatch=empty('后检修门 ｜ 顶边合页轴',rear,(1.738,0,1.254),root)
end_plate('后检修门 ｜ 折边红色盖板',cham_rect(-.565,.81,.565,1.251,.025),1.726,.016,red,rear,hatch,.006)
g=Mesh()
for s,sd in sides:
    g.box((1.744,s*.394,1.225),(.018,.066,.060),iron)
    g.rod((1.741,s*.394-.047,1.255),(1.741,s*.394+.047,1.255),.013,steel,16)
    g.box((1.745,s*.375,.842),(.014,.068,.029),dark)
g.box((1.747,0,.871),(.016,.124,.044),void);g.box((1.759,0,.876),(.010,.093,.013),rail)
g.finish('尾门搭扣与铰链',rear,hatch,.0035)
end_plate('车尾警示底带',cham_rect(-.533,1.042,.533,1.172,.006),1.742,.0012,void,rear,hatch,.0005)
for s,sd in sides:
    for j in range(4):
        a=.005+j*.123
        p=[(s*a,1.048),(s*(a+.059),1.048),(s*(a+.168),1.165),(s*(a+.107),1.165)]
        p=[(max(-.527,min(.527,y)),z) for y,z in p]
        end_plate(sd+'后门人字警示纹 '+str(j+1),p,1.7433,.0008,warn,rear,hatch,0)
    g=Mesh();y=s*.695
    g.box((1.693,y,1.041),(.035,.119,.263),seal)
    for z,m in [(.955,reflect),(1.026,signal),(1.103,amber)]:
        g.box((1.719,y,z),(.019,.085,.060),m)
        for j in range(5):g.box((1.730,y-.033+j*.016,z),(.004,.004,.050),m)
    g.finish(sd+'后组合尾灯 ｜ 分色棱镜',rear,bev=.005)
g=Mesh()
for z in (.427,.668):
    g.sweep([(1.542,-.828,z),(1.753,-.851,z),(1.813,-.791,z),(1.833,-.59,z),(1.833,.59,z),(1.813,.791,z),(1.753,.851,z),(1.542,.828,z)],.029,rail,.062,16)
for s,sd in sides:
    g.sweep([(1.758,s*.842,.427),(1.785,s*.844,.452),(1.785,s*.844,.64),(1.751,s*.842,.668)],.026,rail)
    g.box((1.721,s*.40,.532),(.197,.063,.19),iron)
    g.sweep([(1.820,s*.428,.511),(1.854,s*.428,.469),(1.854,s*.389,.452),(1.846,s*.368,.465),(1.822,s*.367,.510)],.010,red,.020)
g.box((1.8,0,.452),(.164,.103,.090),dark);g.box((1.886,0,.452),(.008,.065,.055),void)
g.finish('后保险杠 ｜ 拖耳与拖车座',rear,bev=.004)
