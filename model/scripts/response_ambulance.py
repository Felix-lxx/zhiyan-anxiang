"""High-roof rescue van. +Y is forward. Separate hinges and steering/roll pivots."""
from math import atan2, cos, hypot, pi, radians, sin

from response_finish import fleet_finishes, lightbar, flank_details, wheel_details
from response_front import cab
from vehicle_surfaces import badge, path, WIDTH, interpolate
from response_parts import box, cut, cylinder, finish, label, part, pivot, profile, rod


def wheel(side, axis, y, hand, rubber, trim, alloy, bright):
    axle = pivot(f'wheel-{axis}-{hand}', (side*.904,y,.38))
    # Lathe the tyre carcass, sidewall and three rain grooves around its true axle.
    section = [(-.112,.22),(-.123,.253),(-.124,.306),(-.118,.343),(-.102,.366),(-.086,.379)]
    for c in (-.052,0,.052):
        section += [(c-.005,.38),(c-.003,.372),(c+.003,.372),(c+.005,.38)]
    section += [(.086,.379),(.102,.366),(.118,.343),(.124,.306),(.123,.253),(.112,.22)]
    count, size = 48, len(section)
    verts = [(x,r*cos(i*2*pi/count),r*sin(i*2*pi/count)) for i in range(count) for x,r in section]
    faces = [(i*size+j, ((i+1)%count)*size+j, ((i+1)%count)*size+(j+1)%size,
              i*size+(j+1)%size) for i in range(count) for j in range(size)]
    tire = part('子午线轮胎', verts, faces, (0,0,0), rubber, parent=axle)
    for face in tire.data.polygons:
        face.use_smooth = True
    cylinder('轮辋卷边',.231,.228,(0,0,0),alloy,'x',axle,40)
    cylinder('轮毂内缘',.204,.012,(side*.118,0,0),trim,'x',axle,36)
    cylinder('轮辐压盘',.188,.011,(side*.126,0,0),alloy,'x',axle,36)
    cylinder('轮毂防尘盖',.095,.023,(side*.14,0,0),bright,'x',axle)
    cylinder('轮轴盖',.046,.023,(side*.152,0,0),trim,'x',axle)
    wheel_details(axle,side,trim,alloy,rubber,bright)
    for i in range(10):
        a = i*pi/5
        cylinder('轮辐通风孔',.029,.006,(side*.134,.164*cos(a),.164*sin(a)),trim,'x',axle,12,False)
    for i in range(6):
        a = i*pi/3
        cylinder('六角轮毂螺母',.013,.018,(side*.156,.07*cos(a),.07*sin(a)),alloy,'x',axle,6)


def medical_mark(position, size, side, blue, white, *, rear=False, parent=None):
    """Six-armed EMS marker with a separate white staff and stylised wrapping line."""
    x, y, z = position
    def place(u, v, depth):
        return (x+u*size,y-depth,z+v*size) if rear else (x+side*depth,y+u*size,z+v*size)
    for i in range(3):
        dims = (.227*size,.004,size) if rear else (.004,.227*size,size)
        arm = box('急救蓝星',dims,place(0,0,.002+i*.001),blue,.001,parent)
        if rear:
            arm.rotation_euler.y = i*pi/3
        else:
            arm.rotation_euler.x = i*pi/3
    rod('生命之杖',place(0,-.33,.008),place(0,.345,.008),size*.022,white,parent,8)
    pts = [place(.071*sin(i*pi/3),.238-i*.043,.012) for i in range(12)]
    for a,b in zip(pts,pts[1:]):
        rod('蛇杖纹',a,b,size*.016,white,parent,6)


def arch(panel, y):
    tool = cylinder('轮拱冲压模',.446,2.7,(0,y,.38),None,'x',sides=48,bevel=False)
    cut(panel,tool,'轮拱开孔')


def rear_leaf(side, hand, paint, trim, rubber, glass, surface, alloy, red, white, navy, amber):
    hinge = pivot('door-'+hand, (side*.91,-2.486,.651))
    x = -side*.454
    leaf = box('后门叶外板',(.895,.092,1.90),(x,0,.953),paint,.033,hinge)
    liner = box('后门内衬',(.837,.029,1.812),(x,.052,.947),surface,.013,hinge)
    frame = box('后门玻璃密封条',(.696,.123,.531),(x,0,1.382),rubber,.038,hinge)
    for panel in (leaf,liner,frame):
        cut(panel,box('后窗冲压模',(.626,.51,.461),(x,0,1.382),None,.037,hinge),'尾窗开孔')
    box('后门观察窗',(.626,.028,.461),(x,0,1.382),glass,.013,hinge)
    for offset in (-.299,.299):
        box('内门拉手底脚',(.06,.028,.052),(x+offset,.077,.968),alloy,.009,hinge)
    rod('舱内拉杆',(x-.3,.108,.971),(x+.3,.108,.971),.017,alloy,hinge)
    box('后围急救腰线',(.884,.008,.151),(x,-.047,.486),red,.003,hinge)
    box('后围反光细线',(.884,.008,.03),(x,-.047,.352),red,.003,hinge)
    for i in range(4):
        strip = box('红黄斜反光条',(.111,.012,.145),(x-.314+i*.207,-.047,.174),amber,.002,hinge)
        strip.rotation_euler.y = -side*.45
    for z in (.296,1.637):
        box('铰链钢背板',(.14,.024,.091),(-side*.07,-.049,z),alloy,.006,hinge)
        cylinder('门轴衬套',.031,.144,(0,-.016,z),trim,parent=hinge,sides=16)
        cylinder('不锈钢铰销',.018,.175,(0,-.016,z),alloy,parent=hinge,sides=14)
    if side == -1:
        medical_mark((x,-.047,.846),.437,side,navy,white,rear=True,parent=hinge)
    else:
        label('后门急救标识','120',(x,-.053,.752),.297,red,parent=hinge)
        box('后门把手槽',(.106,.023,.233),(-.754,-.052,.841),trim,.011,hinge)
        box('后门拉手',(.043,.064,.191),(-.754,-.081,.841),alloy,.013,hinge)
    box('门锁扣',(.028,.047,.09),(-side*.859,.085,.823),alloy,.006,hinge)


def treatment_bay(paint, surface, trim, rubber, alloy, white, navy, amber):
    box('救护舱前隔板',(1.893,.087,1.986),(0,-.156,1.613),surface,.027)
    box('救护舱耐磨地板',(1.86,2.26,.087),(0,-1.305,.61),surface,.019)
    box('顶棚灯槽',(1.645,1.944,.06),(0,-1.314,2.55),surface,.019)
    for side in (-1,1):
        box('嵌入式冷光灯',(.116,1.575,.034),(side*.534,-1.314,2.507),white,.011)
        box('担架导向铝轨',(.042,2.064,.037),(side*.262,-1.396,.671),alloy,.006)
        box('轨道限位件',(.073,.16,.044),(side*.262,-2.296,.677),trim,.008)
        box('救护舱内轮罩',(.278,.956,.311),(side*.803,-1.58,.775),surface,.05)

    # Passenger bench on the right, storage / oxygen fittings on the left.
    box('随车医护长椅底座',(.344,1.562,.382),(.726,-1.26,.851),surface,.031)
    box('医护椅防水软垫',(.391,1.632,.127),(.714,-1.26,1.063),navy,.048)
    box('随车医护椅背',(.119,1.562,.54),(.85,-1.26,1.401),navy,.046)
    box('医用器械柜体',(.398,1.535,.511),(-.72,-1.326,1.121),surface,.018)
    for i in range(3):
        box('器械柜滑轨面板',(.026,1.035,.127),(-.515,-1.326,1.119+i*.162-.162),paint,.012)
        box('抽屉按压锁',(.035,.145,.044),(-.492,-1.326,1.119+i*.162-.162),alloy,.01)
    box('器械柜不锈钢台面',(.411,1.579,.053),(-.717,-1.326,1.399),alloy,.013)
    for x in (-.568,-.283):
        cylinder('氧气瓶瓶身',.107,.759,(x,-.345,1.179),white)
        cylinder('氧气瓶颈',.043,.145,(x,-.345,1.593),alloy,sides=16)
        cylinder('减压开关',.047,.035,(x,-.345,1.681),amber,sides=16)
        for z in (1.003,1.391):
            cylinder('固定束带',.11,.039,(x,-.345,z),rubber,sides=16)
    box('监护仪外壳',(.483,.136,.352),(.274,-.26,1.769),paint,.021)
    box('监护仪待机屏',(.411,.015,.243),(.274,-.331,1.778),trim,.007)
    box('尾门门槛',(1.859,.13,.093),(0,-2.44,.6),alloy,.008)


def ambulance():
    paint,tyre,trim,hub,lenses=fleet_finishes()
    rubber = finish('轮胎与橡胶密封件', (.007,.009,.01), 0,.717)
    alloy = finish('机加工铝合金', (.488,.539,.573), .72,.306)
    bright = finish('电镀铬', (.818,.862,.863), .91,.144)
    glass = finish('烟灰夹层安全玻璃', (.037,.085,.111), .206,.118,alpha=.427,coat=.537)
    surface = finish('救护舱抗菌内衬', (.62,.712,.729), .034,.53)
    red = finish('红色反光漆', (.728,.021,.019), .119,.316,coat=.25)
    amber = finish('琥珀信号灯', (.98,.395,.037), .064,.27, light=.25)
    navy = finish('急救蓝反光漆', (.012,.113,.397), .14,.33)
    white = finish('LED 乳白透罩', (.919,.953,.992), .04,.207, light=.31)
    tail = finish('红色尾灯透罩', (.677,.016,.013), .18,.21,light=.19,coat=.48)
    box('底盘纵梁',(1.45,4.621,.191),(0,0,.412),trim,.049)
    for y in (1.47,-1.58):
        cylinder('承载车轴',.091,1.855,(0,y,.38),trim,'x')
    cab(paint,trim,rubber,glass,surface,alloy,bright,red,white,amber,navy,arch)
    treatment_bay(paint,surface,trim,rubber,alloy,white,navy,amber)
    box('后保险杠及踏板',(2.02,.281,.132),(0,-2.459,.497),trim,.036)
    box('后踏板防滑面',(1.545,.146,.019),(0,-2.523,.568),alloy,.005)
    box('后牌照',( .499,.027,.132),(0,-2.601,.494),navy,.011)
    label('后牌照文字','急救 120',(0,-2.617,.454),.108,white)
    box('高位制动灯',(.546,.045,.058),(0,-2.514,2.64),tail,.014)
    lightbar(trim,rubber,alloy,paint,bright,lenses)
    privacy = finish('救援隔热玻璃',(.014,.048,.066),.216,.153,alpha=.644,coat=.517)
    film = finish('磨砂隐私膜',(.266,.357,.375),.075,.546,alpha=.92)
    for side,hand,prefix in ((-1,'left','左'),(1,'right','右')):
        blue=lenses[side]
        panel = box('救护舱侧围',(.116,2.384,2.123),(side*.961,-1.305,1.531),paint,.034)
        arch(panel,-1.58)
        cut(panel,box('侧窗冲压模',(.364,1.603,.575),(side*.961,-1.038,2.123),None,.061),'侧窗开孔')
        frame=box('隔热侧窗密封条',(.129,1.613,.585),(side*.961,-1.038,2.123),rubber,.059)
        cut(frame,box('侧窗密封槽',(.412,1.512,.496),(side*.961,-1.038,2.123),None,.034),'密封槽')
        flank_details(side,red,navy,trim,rubber,alloy,white,privacy,film,medical_mark)
        box('舱顶排水压条',(.021,2.324,.042),(side*1.014,-1.306,2.511),alloy,.008)
        box('前后舱拼缝',(.014,.029,1.87),(side*1.008,-.111,1.512),trim,.005)
        def side_mapping(y,z,d):
            return (side*(interpolate(z,WIDTH)+d),y,z)
        badge('前围反光腰线',[(-.109,1.061),(1.491,1.061),(1.72,1.211),(-.109,1.211)],side_mapping,red,start=-.002,depth=.008,radius=.002)
        badge('前围反光细线',[(-.109,.988),(1.383,.988),(1.431,1.018),(-.109,1.018)],side_mapping,red,start=-.002,depth=.008,radius=.002)
        box('后舱反光腰线',(.012,2.358,.151),(side*1.021,-1.309,1.137),red,.005)
        box('后舱反光细线',(.012,2.358,.031),(side*1.021,-1.309,1.003),red,.005)
        for y in (-2.322,-.256) if side>0 else (-.256,):
            box('侧面示廓灯',(.026,.129,.059),(side*1.025,y,.833),amber,.009)
        for y in (-2.215,-.383):
            for k in (-1,0,1):
                box(prefix+'警灯透罩侧向',(.023,.066,.064),(side*1.051,y+.073*k,2.634),blue,.008)
        box('尾灯底板',(.115,.048,.631),(side*.971,-2.487,1.461),rubber,.021)
        for z,h,material in ((1.294,.213,tail),(1.467,.089,white),(1.575,.084,amber),(1.69,.116,tail)):
            box('组合尾灯',(.092,.057,h),(side*.971,-2.513,z),material,.013)
        box(prefix+'警灯透罩后向',(.264,.038,.091),(side*.771,-2.516,2.658),blue,.013)
        rear_leaf(side,hand,paint,trim,rubber,glass,surface,alloy,red,white,navy,amber)
        wheel(side,'front',1.47,hand,tyre,trim,hub,bright)
        wheel(side,'back',-1.58,hand,tyre,trim,hub,bright)
