"""Wrapped, multi-piece front clipping, reflector optics and high-roof forming."""
from math import atan2, cos, pi, radians, sin, sqrt

from response_parts import box, cylinder, finish, label, pivot, rod, profile
from vehicle_surfaces import (WIDTH, NOSE, badge, corner_path, front, interpolate, loft, path,
                              smooth, wind, wrap_letters)


def stampings(paint, trim, rubber, arch):
    fractions = [0.,.18,.35,.51,.62,.67,.708,.75,.79,.836,.878,.917,.946,.97,.987,.997,1.]
    full = [-f for f in fractions[:0:-1]]+fractions
    def section(z,back):
        w=interpolate(z,WIDTH)
        return [(w,back,z)] + [front(i*w,z) for i in full[::-1]] + [(-w,back,z)]
    panel = loft('冲压前翼子板与发动机舱',[section(z,-.111) for z,_ in NOSE if z>=.757],paint)
    # The side valance meets the wheel arch exactly at the lower bumper seam.
    arch(panel,1.47)
    smooth(panel,.51)
    for z1,z2,name,mat in ((.33,.476,'下唇导流板',trim),(.476,.757,'包角前保险杠',paint)):
        band = loft(name,[section(z,-.111) for z,_ in NOSE if z1<=z<=z2],mat)
        arch(band,1.47)
        smooth(band,.71)
    w=interpolate(.757,WIDTH)
    path('防擦杠拼缝',[(-w,1.715,.757)]+[front(i*w,.757,.004) for i in full]+[(w,1.715,.757)],.0042,trim)
    path('前围下压线',[front(i*.907,.476,.006) for i in full],.008,rubber)
    # Hood panel overlaps the fender flange, with subtle raised power creases.
    def hood(u,v,d=0):
        z = 1.135 + v*.312 + .026*u*u
        x = u*(.551+.224*v)
        delta = .017*(1-u*u) + .014*max(0.,1.-abs(abs(u)-.81)/.154)*min(v*5.,1.)
        return (x,front(x,z)[1]+.002,z + delta + d)
    xs = [-1,-.975,-.913,-.855,-.812,-.78,-.717,-.585,-.44,-.24,0,.24,.44,.585,.717,.78,.812,.855,.913,.975,1]
    rings = []
    for v in (0,.022,.087,.154,.276,.49,.68,.81,.93,.99,1):
        rings.append([hood(u,v,.009) for u in xs]+[hood(u,v,-.015) for u in reversed(xs)])
    loft('发动机盖冲压折面',rings,paint,angle=.51)
    for side in (-1,1):
        path('翼子板机盖分缝',[hood(side,v/18,.008) for v in range(19)],.0041,trim)
    path('机盖前沿密封',[hood(u,0,.005) for u in xs],.004,rubber)
    return hood, panel


def fascia(trim, rubber, alloy, bright, white, navy):
    grille = [(-.427,.574),(.427,.574),(.568,.998),(.535,1.084),(-.535,1.084),(-.568,.998)]
    def scaled(poly,k):
        return [(x*k,.833+(z-.833)*k) for x,z in poly]
    badge('进气格栅外框',grille,front,trim,start=-.009,depth=.036,radius=.089,bevel=.052)
    badge('格栅镀铬包边',scaled(grille,.943),front,bright,start=.025,depth=.015,radius=.075,bevel=.036)
    badge('格栅导风筒',scaled(grille,.895),front,rubber,start=.034,depth=.011,radius=.066)
    for i in range(-11,12):
        x=i*.039
        low=.631+max(0.,abs(x)-.352)*2.79
        path('格栅内侧纵肋',[front(x,low,.049),front(x,.84,.049),front(x,1.032,.049)],.005,trim,sides=5)
    for i in range(6):
        z=.654+i*.0679
        w=.36+i*.0265
        pts = [(-w,z-.011),(w,z-.011),(w+.008,z+.012),(-w-.008,z+.012)]
        badge('格栅横叶',pts,front,trim,start=.043,depth=.019,radius=.006,bevel=.046,samples=2)
        if i in (3,5):
            path('格栅横叶亮边',[front(w*n/10,z+.009,.064) for n in range(-10,11)],.0045,alloy,sides=6)
    for side in (-1,1):
        outline=[(.557,.482),(.888,.486),(.921,.664),(.883,.703),(.625,.631)]
        def face(x,z,d):
            return front(side*x,z,d)
        badge('雾灯舱边框',outline,face,trim,start=-.009,depth=.023,radius=.041,bevel=.068)
        badge('雾灯舱内衬',[(.607,.505),(.86,.518),(.889,.663),(.631,.607)],
              face,rubber,start=.012,depth=.015,radius=.041)
        fog=pivot('雾灯总成',face(.776,.576,.025))
        fog.rotation_euler.z = -side*.307
        for r,y,depth,mat in ((.067,0,.041,alloy),(.058,.019,.024,rubber),(.045,.033,.018,white)):
            cylinder('雾灯灯环',r,depth,(0,y,0),mat,'y',fog,sides=24)
        path('前围亮饰条',[face(x,z,.044) for x,z in ((.591,.51),(.744,.51),(.853,.517),(.872,.543),(.897,.652))],
             .0066,bright)
    box('号牌衬板',(.506,.054,.169),(0,2.588,.645),trim,.019)
    box('前号牌边框',(.467,.012,.147),(0,2.62,.645),white,.005)
    box('前牌照蓝膜',(.457,.006,.136),(0,2.628,.645),navy,.002)
    label('前车牌文字','急救·120',(0,2.633,.609),.102,white,turn=pi)
    for x in (-.192,.192):
        cylinder('牌照螺钉',.008,.009,(x,2.636,.697),alloy,'y',sides=10,bevel=False)
    mark=pivot('急救徽章',front(0,.917,.056))
    mark.rotation_euler.x=radians(16)
    cylinder('前格栅圆标外圈',.082,.036,(0,0,0),bright,'y',mark,sides=36)
    cylinder('前格栅圆标蓝底',.071,.014,(0,.019,0),navy,'y',mark,sides=36)
    for i in range(3):
        arm=box('急救徽章白星',(.024,.006,.107),(0,.029,0),white,.002,mark)
        arm.rotation_euler.y=i*pi/3


def lamps(side, trim, rubber, alloy, bright, white, amber, optics, panel):
    # The outer corner wraps towards the side. Each reflector sits behind its common cover.
    clear, iris, dark, pearl = optics
    shape=[(.546,.968),(.634,.837),(.899,.86),(.991,1.015),(.986,1.192),(.898,1.166),(.582,1.082)]
    def face(x,z,d):
        return front(x*side,z,d-.055)
    from response_parts import cut
    cutter=badge('前灯模具',shape,face,None,start=-.032,depth=.214,radius=.033)
    cut(panel,cutter,'嵌装前照灯')
    smooth(panel,.55)
    def scale(k):
        return [(.789+(x-.789)*k,1.013+(z-1.013)*k) for x,z in shape]
    badge('组合前灯密封槽',shape,face,rubber,start=-.036,depth=.056,radius=.035)
    path('前灯外胶条',[face(x,z,.059) for x,z in corner_path(shape,.035)],.009,rubber,closed=True)
    path('灯组亮边',[face(x,z,.064) for x,z in corner_path(scale(.937),.035)],.007,bright,closed=True)
    badge('前灯电镀反光框',scale(.956),face,alloy,start=.018,depth=.014,radius=.033)
    badge('前灯熏黑内胆',scale(.879),face,dark,start=.031,depth=.009,radius=.029)
    for n,(x,z,r,a) in enumerate(((.704,.981,.082,.151),(.864,1.015,.071,.213))):
        cup = pivot('近光灯碗' if n==0 else '远光灯碗',face(x,z,.046))
        cup.scale.y=.55
        cup.rotation_euler.z=-side*a
        cup.rotation_euler.x=.296
        cylinder('灯组切面碗',r,.029,(0,0,0),bright,'y',cup,32)
        cylinder('投影灯遮光圈',r*.83,.026,(0,.011,0),trim,'y',cup,32)
        cylinder('反光银圈',r*.71,.018,(0,.021,0),pearl,'y',cup,28)
        cylinder('投影灯内环',r*.616,.019,(0,.025,0),dark,'y',cup,28)
        rings=[]
        for radius,depth in ((.55,.034),(.54,.039),(.423,.047),(.23,.052),(.096,.053)):
            rings.append([(r*radius*cos(j*pi/12),depth,r*radius*sin(j*pi/12)) for j in range(24)])
        loft('凸面投影玻璃',rings,iris,parent=cup)
    for i in range(5):
        x = .902+.0134*i
        pts=[(x,1.097+i*.003),(x+.009,1.099+i*.003),(x+.009,1.132+i*.005),(x,1.131+i*.005)]
        badge('琥珀导光棱镜',pts,face,amber,start=.043,depth=.018,radius=.002,samples=2)
    lower=[(.602,.951),(.648,.877),(.719,.879),(.797,.886),(.869,.899),(.91,.948)]
    path('日行光导银边',[face(x,z,.058) for x,z in lower],.0133,bright)
    path('日行光导条',[face(x,z,.064) for x,z in lower],.0098,white)
    path('前灯眉骨',[face(x,z,.049) for x,z in ((.599,1.066),(.734,1.097),(.863,1.133),(.951,1.159))],.008,bright)
    badge('弧面透明大灯罩',scale(.923),face,clear,start=.078,depth=.003,radius=.037)


def glazing(paint, trim, rubber, glass, alloy):
    # A compound curved windshield, continuous ceramic mask and recessed, linked wiper blades.
    def screen(name, lo, hi, mat, margin, depth):
        rings=[]
        xs = [(i/12)*(1-margin) for i in range(-12,13)]
        for v in (lo,lo+.014,lo+.049,.32,.68,hi-.039,hi-.011,hi):
            rings.append([wind(x,v,depth) for x in xs] +
                         [wind(x,v,depth-.022) for x in reversed(xs)])
        loft(name,rings,mat)
    screen('弧面夹层风挡',0,1,glass,0,0)
    for v,height in ((.033,.061),(.975,.043)):
        rings = [[wind(x/13,y,d) for y,d in ((v-height/2,-.012),(v+height/2,-.012),
                 (v+height/2,.003),(v-height/2,.003))] for x in range(-13,14)]
        loft('风挡陶瓷遮蔽带',rings,rubber)
    for side in (-1,1):
        pillar = []
        for i in range(9):
            v=i/8
            x,y,z=wind(1,v)
            pillar.append([(side*(x+dx),y+dy,z+dz) for dx,dy,dz in (
                (-.008,.011,.002),(.018,-.009,.003),(.042,-.058,0),(.047,-.144,-.009),
                (.024,-.163,-.01),(-.052,-.117,-.019),(-.051,-.06,-.019))])
        loft('一体冲压A柱',pillar,paint,angle=1.215)
        path('风挡侧密封条',[wind(side*.992,v/12,.004) for v in range(13)],.019,rubber)
    path('风挡上封边',[wind(i/14,.997,.004) for i in range(-14,15)],.018,rubber)
    path('雨刮器导水槽',[wind(i/14,.051,.022) for i in range(-14,15)],.038,trim)
    for u in (-.445,.452):
        base=wind(u+.224,.076,.049)
        joint=wind(u-.039,.139,.042)
        cylinder('雨刮转轴',.023,.061,base,trim,sides=16)
        rod('雨刮摇臂',base,joint,.012,trim)
        rod('雨刮弹簧',base,wind(u+.139,.099,.052),.0095,alloy)
        path('弓形刮片',[wind(u+.043*i,.135-.003*i,.026-.00023*i*i) for i in range(-8,9)],.011,rubber)
        rod('雨刷压臂',joint,wind(u+.16,.123,.021),.009,trim)
        rod('雨刷压臂',joint,wind(u-.167,.147,.02),.009,trim)
    box('内后视镜',(.267,.066,.081),(0,.837,2.187),trim,.029)
    rod('内镜底座',(0,.799,2.175),(0,.851,2.293),.018,rubber)


def high_roof(paint, rubber, alloy):
    # Lower roof front lap above the A pillars, formed shoulders behind the cab.
    sections=[(-2.515,.956,2.506,2.689),(-2.496,.998,2.526,2.72),(-2.437,1.022,2.514,2.742),
              (-2.34,1.026,2.512,2.75),(-1.97,1.026,2.512,2.75),(-1.363,1.026,2.512,2.75),
              (-.507,1.024,2.512,2.75),(-.25,1.02,2.512,2.75),(-.137,1.006,2.49,2.75),
              (-.114,.986,2.328,2.75),(-.054,.966,2.308,2.75),(.063,.942,2.292,2.75),
              (.273,.921,2.29,2.75),(.35,.917,2.296,2.745),(.489,.91,2.302,2.715),
              (.63,.905,2.302,2.647),(.727,.897,2.307,2.559),(.809,.882,2.32,2.437),
              (.846,.86,2.326,2.372)]
    rings=[]
    for y,width,bottom,top in sections:
        r = min(.192,(top-bottom)*.93)
        shift = max(0.,(y-.283)/.563)**2
        def pt(x,z):
            return (x,y-.117*(x/width)**2*shift,z)
        ring=[pt(-width+.017,bottom),pt(width-.017,bottom)]
        for side in (1,-1):
            shoulder=[pt(side*width,bottom+.009)]
            for i in range(9):
                t=i*pi/16
                shoulder.append(pt(side*(width-.172+.172*cos(t)),top-r+r*sin(t)))
            ring.extend(shoulder if side==1 else reversed(shoulder))
        rings.append(ring)
    loft('高顶围板',rings,paint,angle=1.18)
    for side in (-1,1):
        path('驾驶舱顶导水槽',[(side*w,y,z-.002) for y,w,z,_ in sections[9:16]],.012,rubber)
        path('车顶排水槽亮边',[(side*1.022,y,2.533) for y in (-2.39,-1.22,-.315,-.159)],.012,alloy)


def cab_details(side, paint, trim, rubber, glass, alloy, bright, amber):
    def flank(y,z,d):
        return (side*(.991-.106*(z-1.424)+d),y,z)
    outline = [(-.084,1.432),(1.447,1.432),(1.392,1.557),(.611,2.335),(-.063,2.335)]
    glass_edge = [(.021,1.482),(1.338,1.482),(1.297,1.539),(.593,2.256),(.021,2.256)]
    # Four matched perimeter loops avoid collinear slivers from a diagonal boolean.
    frame=[]
    for outer, inner in zip(corner_path(outline,.101),corner_path(glass_edge,.074)):
        frame.append([flank(*outer,-.063),flank(*outer,.001),flank(*inner,.001),flank(*inner,-.063)])
    loft('驾驶门上框',frame,paint,loop=True)
    badge('驾驶舱侧窗',glass_edge,flank,glass,start=-.034,depth=.016,radius=.078)
    path('车门玻璃压条',[flank(y,z,-.008) for y,z in corner_path(glass_edge,.073)],.019,rubber,closed=True)
    path('后视镜三角窗接缝',[flank(1.046,z,-.004) for z in (1.49,1.673,1.804)],.023,trim)
    badge('后视镜三角底板',[(1.087,1.461),(1.43,1.461),(1.11,1.746)],flank,trim,start=-.044,depth=.085,radius=.035)
    box('B柱内封板',(.107,.09,.99),(side*.937,-.066,1.926),trim,.018).rotation_euler.y=side*-.102
    # Two supports, wraparound housing, split convex blind spot mirror and turn repeater.
    rod('后视镜上摆臂',(side*1.002,1.198,1.594),(side*1.128,1.041,1.652),.035,trim)
    rod('后视镜下摆臂',(side*1.003,1.233,1.491),(side*1.106,1.041,1.543),.032,trim)
    mirror=pivot('后视镜总成',(side*1.132,1.018,1.672))
    mirror.rotation_euler.z=side*-.249
    box('后视镜壳',(.166,.153,.326),(0,0,0),trim,.063,mirror,segments=5)
    box('后视镜烤漆背盖',(.159,.134,.217),(0,.02,.046),paint,.055,mirror,segments=5)
    for z,h in ((.043,.175),(-.088,.067)):
        box('后视镜反射面',(.137,.011,h),(0,-.079,z),bright,.005,mirror)
    box('后视镜转向带',(.121,.021,.028),(0,.082,-.05),amber,.009,mirror)
    box('前座椅身',(.485,.181,.622),(side*.48,.209,1.585),trim,.071).rotation_euler.x=.162
    box('前座头枕',(.289,.183,.225),(side*.48,.162,1.998),rubber,.068)
    for x in (-.086,.086):
        cylinder('头枕支柱',.01,.132,(side*.48+x,.187,1.908),alloy,sides=10)
    box('驾驶室遮阳板',(.622,.069,.137),(side*.431,.655,2.246),trim,.023).rotation_euler.x=.43
    box('门锁凹槽',(.042,.263,.093),(side*1.009,.147,1.287),rubber,.019)
    box('驾驶室门把手',(.053,.206,.041),(side*1.04,.148,1.299),trim,.018)
    cylinder('驾驶门锁芯',.015,.011,(side*1.052,.037,1.288),alloy,'x',sides=16)
    tx=lambda z:interpolate(z,WIDTH)
    outline = [(-.056,1.43),(-.056,.548),(-.011,.5),(.854,.5),(.914,.584),(.992,.758),
               (1.098,.933),(1.238,1.117),(1.4,1.393),(1.413,1.439)]
    path('车门压合接缝',[(side*(tx(z)+.001),y,z) for y,z in outline],.005,rubber)
    box('登车踏板',(.169,.877,.067),(side*.958,.478,.372),trim,.021)
    box('门槛拉丝面',(.073,.82,.019),(side*1.023,.478,.386),alloy,.008)
    box('前侧面示廓灯',(.024,.13,.049),(side*1.014,2.039,.887),amber,.01)
    # Edge beads follow both arch stampings. A dark liner lies behind each rotating tyre.
    for center in (1.47,-1.58):
        curve=[]
        for i in range(41):
            a=.036+i*(pi-.072)/40
            y,z=center+.447*cos(a),.38+.447*sin(a)
            curve.append((side*(1.017 if center<0 else tx(z)),y,z))
        if center<0:
            curve=curve[4:-4]
        cylinder('轮罩内挡板',.413,.042,(side*.735,center,.443),rubber,'x',sides=40)
        path('轮拱折边',curve,.018,trim)
        skirt=[(x-side*.027,y,z) for x,y,z in curve]
        path('轮拱内衬',skirt,.031,rubber)
        box('挡泥皮',(.212,.041,.26),(side*.888,center-.458,.292),rubber,.011)
    for y,len_y in ((.415,.922),(-.624,.971),(-2.266,.423)):
        box('车身防擦条',(.036,len_y,.126),(side*1.01,y,.578),trim,.016)
        box('防擦条压线',(.026,len_y-.033,.014),(side*1.021,y,.633),alloy,.006)


def cab(paint, trim, rubber, glass, surface, alloy, bright, red, white, amber, navy, arch):
    hood, panel=stampings(paint,trim,rubber,arch)
    high_roof(paint,rubber,alloy)
    fascia(trim,rubber,alloy,bright,white,navy)
    clear=finish('前灯聚碳酸酯灯罩',(.445,.644,.733),.21,.081,alpha=.128,coat=.65)
    iris=finish('双焦点镀膜投影玻璃',(.039,.094,.144),.59,.082,coat=.59)
    dark=finish('高光石墨内胆',(.027,.039,.049),.68,.278)
    pearl=finish('前灯真空蒸镀反光杯',(.9,.903,.92),.72,.137,light=.043)
    for side in (-1,1):
        lamps(side,trim,rubber,alloy,bright,white,amber,(clear,iris,dark,pearl),panel)
        cab_details(side,paint,trim,rubber,glass,alloy,bright,amber)
    # Resolve the concave lamp recess before the glTF tessellator sees the panel.
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(panel.data)
    bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY',ngon_method='BEAUTY')
    bmesh.ops.dissolve_degenerate(bm,dist=.000004,edges=list(bm.edges))
    bm.to_mesh(panel.data)
    bm.free()
    smooth(panel,.55)
    glazing(paint,trim,rubber,glass,alloy)
    box('仪表板上沿',(1.745,.461,.181),(0,1.284,1.427),trim,.066)
    box('中控娱乐屏',(.413,.076,.192),(0,1.27,1.568),rubber,.029).rotation_euler.x=.157
    center = (-.50,1.091,1.589)
    pts = [(center[0]+.181*cos(i*pi/14),center[1]+.089*sin(i*pi/14),
            center[2]+.159*sin(i*pi/14)) for i in range(28)]
    path('方向盘握环',pts,.017,trim,closed=True,sides=10)
    rod('转向柱',(-.5,1.277,1.431),center,.045,rubber)
    rod('方向盘辐条',pts[0],pts[14],.017,trim)
    wrap_letters('车头急救标识','120 急救',(0,0,0),.227,red,
                 lambda x,v:hood(-x/.695,.213+v*1.83,.0124))
