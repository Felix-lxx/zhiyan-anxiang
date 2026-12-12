"""仿参考图的消防喷雾头、机盖适配台及明装线管。"""
def corrugated(g,control,r,mat,sections=56):
    a,b,c,d=map(V,control)
    prev=None
    side=V((0,1,0))
    for i in range(sections*4+1):
        t=i/(sections*4)
        u=1-t
        point=a*u**3+3*b*t*u*u+3*c*t*t*u+d*t**3
        axis=((b-a)*u*u+2*(c-b)*t*u+(d-c)*t*t).normalized()
        side=(side-axis*axis.dot(side)).normalized()
        up=axis.cross(side)
        rad=r*[.89,.995,1,.89][i%4]
        ring=g.verts([point+rad*(side*cos(tau*k/12)+up*sin(tau*k/12)) for k in range(12)])
        if prev is None:g.face(ring[::-1],mat)
        else:g.bridge(prev,ring,mat,True)
        prev=ring
    g.face(prev,mat)

def build_mist_head():
    for obj in list(equip.objects):
        if obj.name.startswith(('车首巡检照明','巡检探照灯','巡检灯电源','照明器 ｜')):
            origins.pop(obj,None)
            bpy.data.objects.remove(obj,do_unlink=True)
    x=-1.113
    z0=roof_z(x)+.021
    z=z0+.205
    up=V((0,0,1))
    base=V((x,0,z0))
    g=Mesh()
    top=[];bottom=[]
    for j in range(56):
        xx=x+cos(tau*j/56)*.123
        yy=sin(tau*j/56)*.123
        bottom.append((xx,yy,roof_z(xx)+.016))
        top.append((x+.107*cos(tau*j/56),.107*sin(tau*j/56),z0+.050))
    g.loft([bottom,top],deck)
    g.spin(base,up,[(.048,.126),(.052,.129),(.059,.128),(.063,.107),(.067,.107),(.068,.086),(.086,.075),(.091,.074)],iron,64)
    for i in range(8):
        a=(i+.5)*tau/8
        g.bolt(base+V((.112*cos(a),.112*sin(a),.063)),up,.008,rail)
    g.finish('喷雾器 ｜ 楔形铸台与法兰',equip,bev=.00135)
    turn=empty('消防喷雾器 ｜ 水平方位轴',equip,base+up*.089,root)
    hinge=empty('消防喷枪 ｜ 俯仰耳轴',equip,(x,0,z),turn)
    g=Mesh()
    g.spin(base,up,[(.090,.071),(.095,.076),(.103,.076),(.104,.070),(.113,.070),(.114,.083),(.135,.083),(.138,.073)],rail,60)
    g.spin(base,up,[(.102,.073),(.105,.074),(.108,.073)],steel,56)
    g.box((x-.008,0,z-.062),(.154,.184,.015),rail)
    for s,sd in sides:
        yz=[(x-.088,z-.061),(x+.070,z-.061),(x+.070,z-.017),(x+.038,z+.031),
            (x+.025,z+.039),(x-.024,z+.039),(x-.066,z+.018),(x-.088,z+.009)]
        g.prism(flat_side(yz,s,.076),(0,s*.014,0),iron)
        g.spin((x,s*.056,z),(0,s,0),[(0,.042),(.018,.048),(.028,.048),(.034,.051),(.045,.051),(.049,.048),(.050,.040)],rail,48)
        g.spin((x,s*.106,z),(0,s,0),[(0,.038),(.004,.038),(.006,.035)],iron,40)
        g.spin((x,s*.112,z),(0,s,0),[(0,.018),(.003,.017)],yellow,6,False)
        g.spin((x,s*.115,z),(0,s,0),[(0,.008),(.002,.008)],steel,6,False)
        for j in range(5):
            a=tau*j/5
            g.bolt((x+.030*cos(a),s*.112,z+.030*sin(a)),(0,s,0),.0032,rail)
        for xx in [x-.066,x+.052]:
            g.bolt((xx,s*.090,z-.043),(0,s,0),.0065)
    g.finish('喷枪 ｜ 电动回转座及双侧压盖',equip,turn,.001)
    origin=V((x,0,z))
    d=V((-1,0,.206)).normalized()
    v=V((0,-1,0))
    w=d.cross(v)
    def local(h,a=0,b=0):
        return origin+h*d+a*v+b*w
    def profile(name,mat,rings,closed=False,n=56):
        g=Mesh();g.spin(origin,d,rings,mat,n,True,closed)
        return g.finish('喷枪 ｜ '+name,equip,hinge)
    profile('铸造弯座',graph,[(-.084,.034),(-.075,.047),(-.065,.051),(.054,.051),(.063,.050),(.073,.048)])
    profile('下段管节',rail,[(.065,.047),(.076,.053),(.084,.054),(.088,.049),(.167,.049),(.171,.056),(.184,.056)])
    profile('中段锁紧套',iron,[(.179,.053),(.188,.058),(.242,.058),(.244,.055),(.249,.055),(.252,.060),(.269,.061)])
    profile('黑色密封胶圈',seal,[(.264,.059),(.269,.063),(.277,.063),(.281,.060)])
    profile('防滑调节圈',rail,[(.278,.058),(.284,.068),(.291,.070),(.330,.070),(.335,.067),(.342,.066)])
    profile('旋压喷头外套',iron,[(.335,.066),(.345,.073),(.354,.077),(.433,.0785),(.442,.0775),(.446,.074),(.446,.070),(.438,.068),(.350,.062)],True,80)
    profile('收口防撞包边',rail,[(.429,.0785),(.431,.080),(.443,.080),(.450,.076),(.452,.070),(.449,.068),(.438,.068)],True,72)
    profile('内凹分流盘',void,[(.331,.063),(.419,.070),(.436,.068),(.438,.064)])
    profile('中心喷口压套',steel,[(.437,.030),(.439,.033),(.444,.033),(.446,.031),(.446,.024),(.439,.024)],True)
    profile('中心开孔衬套',rail,[(.438,.023),(.447,.023),(.449,.020),(.449,.014),(.438,.014)],True)
    profile('中心凹口',void,[(.438,.013),(.440,.013)])
    g=Mesh()
    for j in range(18):
        a=j*tau/18
        p=local(.437,.052*cos(a),.052*sin(a))
        g.spin(p,d,[(0,.0061),(.003,.0068),(.005,.0057),(.005,.0035),(.0005,.0031)],steel,12,True,True)
        g.spin(p,d,[(0,.003),(.001,.003)],void,12)
    for j in range(12):
        a=j*tau/12
        radial=cos(a)*v+sin(a)*w
        tan=-sin(a)*v+cos(a)*w
        loop=[local(h)+radial*.068+tan*t for h,t in cham_rect(.292,-.008,.326,.008,.003)]
        g.prism(loop,radial*.0055,iron)
    for j in range(6):
        a=j*tau/6
        radial=cos(a)*v+sin(a)*w
        tan=-sin(a)*v+cos(a)*w
        loop=[local(h)+radial*.078+tan*t for h,t in cham_rect(.349,-.005,.391,.005,.0038)]
        g.prism(loop,radial*.0014,dark)
        g.bolt(local(.360)+radial*.0785,radial,.0034,rail)
    for h,r in [(.063,.053),(.095,.050),(.174,.056),(.256,.061),(.338,.071),(.413,.0783)]:
        g.spin(origin,d,[(h-.001,r),(h,r+.001),(h+.002,r+.001),(h+.003,r-.001)],rail,56)
    g.finish('喷枪 ｜ 分布式雾化孔与止滑筋',equip,hinge,.0007)
    g=Mesh()
    g.box(local(.145,0,.062),(.067,.068,.032),iron)
    g.box(local(.144,0,.078),(.055,.060,.006),rail)
    g.box(local(.145,.034,.063),(.047,.003,.021),yellow)
    for j in range(4):
        p=local(.136+j*.005,.036,.063)
        g.rod(p-.005*w,p+.005*w,.0007,dark,6)
    for a in [-.023,.023]:
        g.bolt(local(.147,a,.082),up,.004,steel)
    g.spin(local(.112,0,.064),-d,[(0,.016),(.012,.016)],rail,6,False)
    g.spin(local(.102,0,.064),-d,[(0,.012),(.007,.012),(.012,.010)],steel,16)
    g.spin(local(.172,0,-.042),-w,[(0,.011),(.021,.012),(.023,.016),(.030,.016)],rail,12)
    g.prism([local(h,.058,b) for h,b in [(.193,-.013),(.231,-.013),(.212,.017)]],v*.0009,yellow)
    g.rod(local(.212,.059,-.005),local(.212,.059,.009),.0018,dark,8)
    g.finish('喷枪 ｜ 顶部接口与警示牌',equip,hinge,.0007)
    g=Mesh()
    p=V((x+.052,-.059,z-.083))
    g.spin(p,(1,0,0),[(0,.016),(.016,.016),(.024,.012)],steel,12)
    g.spin((x+.054,-.052,z),(1,0,0),[(0,.018),(.035,.017),(.043,.011)],iron,12)
    corrugated(g,[local(.092,0,.064),V((x+.120,-.003,z+.103)),V((x+.163,-.010,z+.012)),V((x+.085,-.017,z+.009))],.010,seal,49)
    corrugated(g,[(x+.095,-.052,z),(x+.204,-.056,z+.002),(x+.196,-.058,z-.087),p+V((.021,0,0))],.012,seal,44)
    g.finish('喷枪 ｜ 双路波纹软管及压接头',equip,turn)
build_mist_head()
