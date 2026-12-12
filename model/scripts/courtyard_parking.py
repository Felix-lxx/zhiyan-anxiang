"""Small-scale details for the parked civilian cars and the waste station."""
import math
from courtyard_mesh import Batch
from mathutils import Vector

def rounded(w,d,r,n=5):
    ring=[]
    for x,y,base in [(w/2-r,d/2-r,0),(-w/2+r,d/2-r,90),(-w/2+r,-d/2+r,180),(w/2-r,-d/2+r,270)]:
        for j in range(n+1):
            a=math.radians(base+j*90/n)
            ring.append((x+r*math.cos(a),y+r*math.sin(a)))
    return ring

def bridge(b,rings,mat):
    for a,c in zip(rings,rings[1:]):
        for j in range(len(a)):
            k=(j+1)%len(a)
            b.face([a[j],a[k],c[k],c[j]],mat,smooth=True)

def molded(b,sections,m):
    rings=[[(x,y,z) for x,y in rounded(w,d,r)] for z,w,d,r in sections]
    bridge(b,rings,m)
    b.face(rings[0][::-1],m);b.face(rings[-1],m)

def label(b,c,w,h,material):
    x,y,z=c
    b.face([(x-w/2,y,z-h/2),(x+w/2,y,z-h/2),(x+w/2,y,z+h/2),(x-w/2,y,z+h/2)],material,[(0,0),(1,0),(1,1),(0,1)])

def wheel_bin(color,sticker):
    b=Batch()
    molded(b,[(.085,.50,.54,.054),(.14,.54,.56,.053),(.88,.67,.63,.066),(.96,.69,.65,.062)],color)
    molded(b,[(.934,.70,.65,.055),(.944,.75,.697,.059),(.982,.756,.699,.059)],color)
    molded(b,[(.980,.758,.704,.058),(.998,.763,.704,.057),(1.024,.736,.682,.072),(1.058,.664,.597,.083)],color)
    for x in (-.205,0,.205):
        b.box((x,0,1.057),(.035,.44,.018),color)
    # Recessed lifting grip at the front lips and two hinge knuckles behind the lid.
    b.box((0,-.347,.995),(.226,.016,.026),'底盘黑')
    b.tube([(-.145,-.353,1.008),(.145,-.353,1.008)],.016,color,10)
    for x in (-.242,.242):
        b.tube([(x-.049,.339,.985),(x+.049,.339,.985)],.043,'底盘黑',12)
        for y in (-.155,.148):
            b.beam((math.copysign(.263,x),y,.16),(math.copysign(.339,x),y,.881),.021,.022,color)
    b.tube([(-.295,.362,.968),(.295,.362,.968)],.02,'轮毂银',12)
    for s in (-1,1):
        def at(x):return (x*s,.222,.114)
        b.tube([at(.222),at(.238),at(.283),at(.291)],[.090,.109,.109,.093],'橡胶',24)
        b.tube([at(.291),at(.294)],.049,'底盘黑',18)
        b.tube([at(.294),at(.297)],.018,'轮毂银',10)
    for x in (-.22,.22):
        b.beam((x,-.283,.18),(x*1.16,-.322,.91),.030,.021,color)
    label(b,(0,-.323,.742),.203,.226,sticker)
    return b

def open_basket():
    b=Batch()
    molded(b,[(.025,.62,.56,.025),(.10,.66,.61,.026)],'底盘黑')
    R=rounded(.66,.59,.028)
    inner=rounded(.577,.514,.022)
    bridge(b,[[(x,y,.093) for x,y in R],[(x,y,.895) for x,y in R]],'氧化钢板')
    bridge(b,[[(x,y,.899) for x,y in inner],[(x,y,.262) for x,y in inner]],'底盘黑')
    b.face([(x,y,.26) for x,y in inner],'底盘黑')
    for j in range(len(R)):
        k=(j+1)%len(R)
        b.face([(*R[j],.898),(*R[k],.898),(*inner[k],.898),(*inner[j],.898)],'磨旧木条')
    for j in range(7):
        for sy in (-1,1):
            b.box((-.279+j*.093,sy*.304,.483),(.081,.023,.766),'磨旧木条' if j%3 else '木条')
    for j in range(6):
        for sx in (-1,1):b.box((sx*.34,-.233+j*.091,.481),(.022,.079,.77),'木条')
    for j in range(3):b.ell((.09*math.cos(j*2),.11*math.sin(j*2),.33),(.14,.11,.07),'布 · 米白' if j==2 else '底盘黑',7,4)
    return b

def tire(b,x,side,style):
    r=.304 if style!=2 else .314
    def P(y):return (x,side*y,r+.014)
    ys=[.705,.722,.76,.811,.846,.864,.874]
    b.tube([P(y) for y in ys],[r*.86,r*.95,r,r,r*.98,r*.93,r*.86],'轮胎侧壁',40)
    b.tube([P(.870),P(.876)],r*.75,'轮毂银',36)
    b.tube([P(.876),P(.879)],r*.65,'底盘黑',36)
    b.tube([P(.879),P(.880)],r*.53,'刹车盘',32)
    spoke=5+style%3
    for j in range(spoke):
        a=j*math.tau/spoke
        for split in (-.11,.11):
            pts=[]
            for rr,ang in [(.061,a-.20),(.182,a+split-.056),(.212,a+split+.017),(.196,a+split+.096),(.076,a+.12)]:
                pts.append((x+rr*math.cos(ang),side*.888,r+.014+rr*math.sin(ang)))
            b.face(pts,'轮毂银')
    b.tube([P(.886),P(.897)],.071,'轮毂银',20)
    for j in range(5):
        a=j*math.tau/5;cx=x+.050*math.cos(a);z=r+.014+.050*math.sin(a)
        b.tube([(cx,side*.895,z),(cx,side*.902,z)],.011,'底盘黑',6)
    for rr in (r*.77,r*.835):
        pts=[(x+rr*math.cos(j*math.tau/40),side*.874,r+.014+rr*math.sin(j*math.tau/40)) for j in range(41)]
        b.tube(pts,.0035,'轮胎侧壁',5)

def lerp(table,x):
    if x<=table[0][0]:return table[0][1:]
    for a,b in zip(table,table[1:]):
        if x<=b[0]:
            t=(x-a[0])/(b[0]-a[0])
            return tuple(v+(q-v)*t for v,q in zip(a[1:],b[1:]))
    return table[-1][1:]

def automobile(body,index):
    b=Batch();wheelbase=1.31
    sections=[(-2.23,.67,.71),(-2.19,.755,.766),(-2.07,.827,.832),(-1.76,.865,.871),(-1.36,.883,.908),
              (-.82,.887,.918),(.21,.893,.920),(.89,.884,.935),(1.28,.873,.889),(1.72,.849,.834),(2.01,.796,.779),(2.19,.714,.723),(2.215,.65,.683)]
    stations=set(x for x,*_ in sections)
    for axle in (-wheelbase,wheelbase):
        stations.update(axle+.364*math.cos(j*math.pi/22) for j in range(23))
    def skin(x):
        w,h=lerp(sections,x)
        edge=.224+.027*(abs(x)/2.2)
        for axle in (-wheelbase,wheelbase):
            d=abs(x-axle)
            if d<=.365:edge=max(edge,.311+math.sqrt(max(0,.365**2-d*d)))
        return w,h,edge
    def profile(x):
        w,h,z=skin(x)
        upper=[(-w*.987,z),(-w,(z+h-.045)*.5),(-w*.996,h-.102),(-w*.977,h-.040),(-w*.906,h-.005),(-w*.69,h+.018),
               (0,h+.041),(w*.69,h+.018),(w*.906,h-.005),(w*.977,h-.040),(w*.996,h-.102),(w,(z+h-.045)*.5),(w*.987,z)]
        return [(x,y,v) for y,v in upper]
    rings=[profile(x) for x in sorted(stations)]
    for L,R in zip(rings,rings[1:]):
        for j in range(len(L)-1):
            b.face([L[j],R[j],R[j+1],L[j+1]],body,smooth=True)
    b.face(rings[0][::-1],body);b.face(rings[-1],body);b.box((0,0,.254),(3.82,1.38,.11),'底盘黑')
    for side in (-1,1):
        for axle in (-wheelbase,wheelbase):
            tire(b,axle,side,index)
            pts=[]
            for j in range(25):
                a=j*math.pi/24;x=axle+.36*math.cos(a);w,h,z=skin(x)
                pts.append((x,side*w*.989,.314+.36*math.sin(a)))
            b.tube(pts,.017,body,7)
        b.beam((-.933,side*.876,.240),(.926,side*.876,.242),.044,.058,body)
    # A pitched glasshouse with an inset rubber gasket, curved pillars and separate wraparound glass.
    roofs=[(-1.50,.733,.925),(-1.34,.717,1.01),(-.913,.668,1.37),(-.747,.648,1.429),(-.46,.638,1.462),
           (.22,.637,1.456),(.395,.659,1.412),(.944,.741,.964),(.975,.75,.925)]
    if index==1:roofs=[(x-.06*(1-x/1.5),w,z+.055) for x,w,z in roofs]
    if index==2:roofs=[(x*.965,w,z-.027) for x,w,z in roofs]
    def cross(x,u):
        w,z=lerp(roofs,x)
        return (x,w*u,z+.045*(1-u*u))
    long=sorted(set([x for x,w,h in roofs]+[roofs[0][0]+.056,roofs[0][0]+.086,-.83,-.785,.316,.37,roofs[-1][0]-.061]))
    rails=[-1,-.984,-.959,-.75,-.44,0,.44,.75,.959,.984,1]
    for a,c in zip(long,long[1:]):
        mid=(a+c)/2
        for u,v in zip(rails,rails[1:]):
            shade=body
            if roofs[0][0]+.087<mid<-.826 or .37<mid<roofs[-1][0]-.06:
                if abs((u+v)/2)<.962:shade='汽车玻璃'
                elif abs((u+v)/2)<.984:shade='底盘黑'
            b.face([cross(a,u),cross(c,u),cross(c,v),cross(a,v)],shade,smooth=True)
    for side in (-1,1):
        def lower(x):
            w,h,e=skin(x)
            return Vector((x,side*w*.969,h-.008))
        def glazing(x,t):
            a=lower(x);c=Vector(cross(x,side*1.0))
            return tuple(a.lerp(c,t)+Vector((0,side*.005,0)))
        for a,c in zip(long,long[1:]):
            b.face([glazing(a,0),glazing(c,0),cross(c,side),cross(a,side)],body)
        for i,(a,c) in enumerate([(roofs[0][0]+.16,-.32),(-.265,roofs[-1][0]-.135)]):
            xs=[a]+[x for x in long if a<x<c]+[c]
            for l,r in zip(xs,xs[1:]):
                b.face([glazing(l,.075),glazing(r,.075),glazing(r,.914),glazing(l,.914)],'汽车玻璃',smooth=True)
            b.tube([glazing(x,.928) for x in xs],.013,'底盘黑',7)
        b.tube([glazing(x,.055) for x in long],.012,'亮窗边',8)
        for xx in (-.32,.742,-1.07):
            w,h,e=skin(xx)
            b.tube([(xx,side*(w*.979+.009),h-.025),(xx+.009,side*(w+.006),h-.13),(xx-.027,side*(w+.006),.60),(xx-.067,side*(w*.998+.005),.39)],.005,'钣金接缝',5)
        for xx in (-.96,-.14):
            w,h,e=skin(xx);b.ell((xx,side*(w+.008),h-.152),(.079,.017,.022),'亮窗边',14,5)
        b.tube([(.58,side*.79,1.001),(.545,side*.891,1.035)],.026,'底盘黑',9)
        b.ell((.54,side*.945,1.057),(.107,.087,.053),body,16,7)
        b.ell((.482,side*.954,1.058),(.041,.069,.034),'镜片',14,6)
    # Headlamp lenses follow the hood edge. Reflectors, turn signals, tail lamps and plate plinths sit proud of the bumpers.
    for sign in (-1,1):
        for j in range(6):
            t=j/6;v=(j+1)/6
            def head(f,z):
                return (2.214-.155*f*f,sign*(.337+f*.448),.607+.051*f+z)
            b.face([head(t,0),head(v,0),head(v,.094),head(t,.094)],'琥珀转向灯' if j==5 else '灯组玻璃')
            def tail(f,z):
                return (-2.224+.106*f*f,sign*(.381+.401*f),.572+z+.025*f)
            b.face([tail(t,0),tail(v,0),tail(v,.118),tail(t,.118)],'尾灯罩' if j!=4 else '琥珀转向灯')
        b.box((2.214,sign*.559,.40),(.019,.19,.067),'灯组玻璃')
    for direction in (-1,1):
        x=2.219*direction
        b.box((x,0,.439),(.028,.97,.065),'底盘黑')
        b.box((x*1.002,0,.558),(.038,.448,.145),'底盘黑')
        z=.557;w=.395;h=.118;x*=1.013
        b.face([(x,-direction*w/2,z-h/2),(x,direction*w/2,z-h/2),(x,direction*w/2,z+h/2),(x,-direction*w/2,z+h/2)],'车牌'+str(index),[(0,0),(1,0),(1,1),(0,1)])
    for z in (.652,.675,.698):b.box((2.219,0,z),(.014,.590,.014),'亮窗边')
    # Lamp clusters project beyond the stamped end panels. Both lenses turn onto the quarter panel.
    for front in (-1,1):
        ref=2.237 if front<0 else 2.227
        def outer_x(y):
            width=abs(y)
            return front*(ref-max(0,width-.63)*.38-max(0,width-.72)*2.1)
        def skin_point(y,z,offset=0):
            return (outer_x(y)+front*offset,y,z)
        for side in (-1,1):
            yvals=[side*(.36+i*.468/12) for i in range(13)]
            for i,(a,c) in enumerate(zip(yvals,yvals[1:])):
                low=.555 if front<0 else .549
                high=.727 if front<0 else .70
                def point(y,z,depth):
                    return skin_point(y,z+(abs(y)-.36)*.08,depth)
                for z0,z1,layer in [(low-.010,low+.016,'底盘黑'),(low+.016,low+.068,'尾灯罩' if front<0 else '灯组玻璃'),
                                      (low+.068,low+.083,'灯组玻璃'),(low+.083,high,'尾灯罩' if front<0 else '灯组玻璃'),
                                      (high,high+.009,'亮窗边')]:
                    material='琥珀转向灯' if i>=10 and low+.016<=z0<high else layer
                    b.face([point(a,z0,.014),point(c,z0,.014),point(c,z1,.014),point(a,z1,.014)],material)
                for z in (low+.038,low+.105):
                    b.beam(point(a,z,.018),point(c,z,.018),.005,.004,'旧球网' if front<0 else '轮毂银')
            if front>0:
                for yf in (.48,.621):
                    b.ell((outer_x(yf)+.019,side*yf,.628),(.014,.047,.039),'灯组玻璃',12,5)
        # A separate impact strip and the narrow shut-line keep the trunk and painted bumper distinct.
        for z,thick,material in [(.475,.036,'底盘黑'),(.508,.012,'亮窗边'),(.733,.007,'钣金接缝')]:
            ys=[-.804,-.74,-.63,-.4,0,.4,.63,.74,.804]
            for a,c in zip(ys,ys[1:]):
                b.beam(skin_point(a,z,.012),skin_point(c,z,.012),.015,thick,material)
        for side in (-1,1):
            b.beam((front*2.08,side*.798,.485),(front*1.81,side*.861,.482),.024,.038,'底盘黑')
    for side in (-1,1):
        b.tube([(-1.07,side*.876,.559),(-.25,side*.904,.552),(.49,side*.899,.557),(1.00,side*.882,.568)],.011,'车身护条',7)
        for xx in (-1.36,1.45):
            b.tube([(xx,side*.62,skin(xx)[1]+.028),(xx+(.38 if xx>0 else -.48),side*.63,skin(xx+(.38 if xx>0 else -.48))[1]+.031)],.0055,'钣金接缝',5)
    b.tube([(-2.14,-.53,.246),(-2.268,-.53,.24)],.037,'刹车盘',12)
    b.tube([(-2.268,-.53,.24),(-2.271,-.53,.24)],.027,'底盘黑',12)
    for x in (-.42,.33):b.tube([(.82,x,1.075),(.66,x+.29,1.198)],.009,'底盘黑',6)
    return b
