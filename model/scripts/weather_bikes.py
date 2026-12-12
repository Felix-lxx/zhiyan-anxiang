"""Detailed parked two-wheelers. Local X points forward, wheel contact patch z=0."""
import math
import random
import bpy
from math import cos,sin,pi,tau
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from courtyard_mesh import Batch, mat, M
from courtyard_cycles import tire

AL,ST,WI,SP,RU,SE,ABS=['磨耗 · '+n for n in ('铝合金','氧化钢板','钢丝','辐条','橡胶','鞍座','蓄电盒 · 石墨塑料')]
RED,AMB,GL,LE,PA='尾灯','琥珀转向灯','两轮 · 旧聚碳灯罩','两轮 · 棕革','帆布 · 褪橄榄'
S=(-1,1)

class Ride(Batch):
    def build(self,name,collection):
        # Share the rings of tubes and pressings. Keep sharp end caps and seams split.
        lookup={};verts=[];faces=[]
        for f,m,s in zip(self.f,self.m,self.sm):
            indices=[]
            for j in f:
                key=(m,s,self.v[j])
                ix=lookup.setdefault(key,len(verts))
                if ix==len(verts):verts.append(self.v[j])
                indices.append(ix)
            faces.append(tuple(indices))
        self.v,self.f=verts,faces
        return super().build(name,collection)
    def face(self,p,m,uv=None,smooth=False):
        if uv is None:
            uv=[((x+.42*y)*.71+self.shift,min(.995,max(.006,(z+.15*y)*.82))) for x,y,z in p]
        super().face(p,m,uv,smooth)
    def shell(self,profiles,m,power=.72,n=16):
        def tr(a):return math.copysign(abs(a)**power,a)
        loops=[[(x,wy*tr(cos(j*tau/n)),z+h*tr(sin(j*tau/n))) for j in range(n)] for x,z,wy,h in profiles]
        self.face(loops[0][::-1],m);self.face(loops[-1],m)
        for l,r in zip(loops,loops[1:]):
            for i in range(n):
                j=(i+1)%n
                self.face([l[i],l[j],r[j],r[i]],m,smooth=True)
    def axle(self,x,z,a,c,r,m,n=12):
        self.tube([(x,a,z),(x,c,z)],r,m,n)
    def wire(self,p,q,r,d=.0035,m=RU,n=8):
        a,b,c=map(Vector,(p,q,r))
        self.tube([a*(1-t)**2+b*(2*t*(1-t))+c*t*t for t in (j/n for j in range(n+1))],d,m,5)

def guard(b,x,z,r,half,start,end,paint):
    rings=[]
    for j in range(23):
        a=start+(end-start)*j/22
        ring=[]
        for k,d in [(-1,-.38),(-.91,-.12),(-.64,.05),(0,.12),(.64,.05),(.91,-.12),(1,-.38),(.92,-.39),(.81,-.17),(.60,-.04),(0,.018),(-.60,-.04),(-.81,-.17),(-.92,-.39)]:
            u=r+half*d
            ring.append((x+u*cos(a),half*k,z+u*sin(a)))
        rings.append(ring)
    b.face(rings[0],paint);b.face(rings[-1][::-1],paint)
    for ra,rb in zip(rings,rings[1:]):
        for i in range(14):
            k=(i+1)%14
            b.face([ra[i],ra[k],rb[k],rb[i]],paint if i<6 else ABS,smooth=True)
    for j in (0,6):b.tube([ring[j] for ring in rings],.0026,AL if half<.044 else RU,5)

def wheel(b,x,r,w,paint,kind,idx):
    motor=kind!='pedal' and x<0
    cast=kind=='scooter' or (kind=='compact' and idx%2)
    rim=r-2*w-.009
    hub=.09 if motor else .039 if cast else .021
    tire(b,(x,0,r),r-w,w,RU,40,12)
    tire(b,(x,0,r),rim,.014,AL if not cast or idx%2 else WI,40,7)
    for s in S:
        tire(b,(x,s*w*.962,r),r-w*1.16,.0028,ABS,32,4)
        tire(b,(x,s*w*.705,r),r-1.69*w,.0023,AL if idx in (1,4,11,13,21) else ABS,32,4)
        b.axle(x,r,s*.039,s*.053,hub*.81,WI if motor else AL)
        b.axle(x,r,s*.054,s*.078,.012,AL,6)
        b.axle(x,r,s*.077,s*.081,.007,ST,6)
    b.axle(x,r,-.043,.043,hub,ABS if motor else AL,20)
    if cast:
        count=(5,8,6)[idx%3]
        for i in range(count):
            a=tau*i/count
            for j in ((-.16,.16) if idx%3==0 else (.22,)):
                b.beam((x+.03*cos(a),0,r+.03*sin(a)),(x+rim*cos(a+j),0,r+rim*sin(a+j)),.018,.014 if idx%3==0 else .028,AL if idx%2 else ABS)
        if x>0:
            tire(b,(x,-.035,r),.076,.008,AL,24,6)
            for j in range(6):
                a=tau*j/6
                b.beam((x,-.033,r),(x+.074*cos(a),-.033,r+.074*sin(a)),.005,.014,ST)
            b.box((x-.067,-.048,r+.036),(.035,.035,.045),ABS)
    else:
        for j in range(32):
            a=tau*j/32;t=a+(.69 if j%4<2 else -.69)
            b.tube([(x+hub*.78*cos(t),(-1)**j*.041,r+hub*.78*sin(t)),(x+rim*cos(a),0,r+rim*sin(a))],.00165,SP,4)
        b.tube([(x+rim*.59,0,r-rim*.807),(x+(rim-.037)*.59,0,r-(rim-.037)*.807)],.0038,RU,5)
    for j in range(26 if cast else 0):
        a=(.98+j/26)*pi
        if abs(a-1.5*pi)<.18:continue
        for s in S:
            b.tube([(x+r*cos(a),0,r+r*sin(a)),(x+(r-w*.24)*cos(a+.052),w*.67*s,r+(r-w*.24)*sin(a+.052))],.0024,ABS,4)
    if x>0 or kind!='scooter':
        guard(b,x,r,r+.021,w*1.39,.47 if cast else .14,pi+.28 if x<0 else 2.98,paint if kind!='pedal' or idx%2 else AL)
    if x<0 and not cast:
        for s in S:
            b.tube([(x,.062*s,r),(x-r*.83,.041*s,r+r*.62),(x-r*.88,0,r+r*.61)],.0038,SP,5)

def basket(b,x,z,w=.156):
    def ring(t):
        a=.095+.038*t;h=w*(.74+.26*t);d=.026
        return [(x+i*a-j*i*d,h*k-(1-j)*k*d,z+t*.184) for i,k in ((1,1),(-1,1),(-1,-1),(1,-1)) for j in ((0,1) if i*k==1 else (1,0))]
    for i in range(6):
        p=ring(i/5);b.tube([*p,p[0]],.006 if i==5 else .003,WI,5)
    for s in S:
        for j in range(-4,5):
            f=j/4
            b.tube([(x+.069*f,.74*s*w,z),(x+.107*f,s*w,z+.184)],.0027,WI,4)
            b.tube([(x+s*.095,f*(w*.74-.026),z),(x+s*.133,f*(w-.026),z+.184)],.0027,WI,4)
    b.box((x,0,z),(.17,w*1.42,.006),ABS)
    b.box((x+.124,0,z+.132),(.009,.087,.032),AL)
    b.box((x+.13,0,z+.132),(.004,.081,.026),AMB)

def handle(b,x,z,scoot,i,paint,mirrors):
    # All light lenses reflect daylight only. Parked vehicles have no emission.
    grip=LE if i in (2,8,15,22) else RU
    w=.326 if scoot else .278
    for s in S:
        b.tube([(x,0,z),(x-.018,s*(w-.138),z+.016),(x-.047,s*(w-.094),z+.025),(x-.088,s*w,z+.034)],.012,AL)
        b.tube([(x-.047,s*(w-.094),z+.025),(x-.088,s*w,z+.034)],.018,grip)
        for t in (.01,.074,.098):
            b.tube([(x-.088+.44*t,s*(w-t),z+.034-.09*t),(x-.086+.44*t,s*(w-t-.004),z+.0336-.09*t)],.019,ABS if t<.09 else AL)
        b.tube([(x-.033,s*(w-.127),z+.021),(x-.045,s*(w-.093),z+.025)],.026,ABS)
        b.tube([(x-.035,s*(w-.105),z+.024),(x+.012,s*(w-.116),z+.018),(x+.028,s*(w-.096),z+.01),(x-.010,s*(w-.014),z+.004)],.006,AL,7)
        b.ell((x-.010,s*(w-.014),z+.004),(.009,)*3,AL,6,4)
        b.wire((x-.017,s*(w-.121),z+.018),(x+.055,s*.18,z-.19),
               (x-.012,s*.023,z-.145) if scoot else (x-.046,s*.008,z-.104))
        if mirrors==2 or (mirrors==1 and s==1):
            c=x+.03+.011*sin(i*s);m=s*(w-.043+.017*cos(i))
            b.tube([(x-.026,s*(w-.12),z+.016),(x-.015,s*(w-.125),z+.064),(c,m-s*.047,z+.17),(c,m,z+.184)],.0065,AL,7)
            b.tube([(x-.024,s*(w-.12),z+.01),(x-.011,s*(w-.116),z+.083)],[.014,.009],ABS)
            b.ell((c,m,z+.188),(.024,.062,.039),ABS)
            b.ell((c-.014,m,z+.188),(.013,.054,.032),'镜片')
    if scoot:
        b.shell([(x-.083,z,.072,.035),(x-.041,z,.149,.064),(x+.037,z,.146,.069),(x+.075,z,.081,.05)],paint)
        b.ell((x-.047,0,z+.05),(.061,.095,.026),ABS)
        b.ell((x-.056,0,z+.062),(.049,.079,.017),'镜片')
    else:
        b.ell((x-.018,.126,z+.035),(.028,.028,.019),AL)
        b.tube([(x,0,z),(x+.024,0,z-.013)],.016,WI)
    r=.065 if scoot else .038
    if scoot and i%3==0:
        b.shell([(x+.046,z,.109,.055),(x+.091,z,.102,.056),(x+.102,z,.089,.048)],ABS,.54)
        b.shell([(x+.101,z,.087,.045),(x+.107,z,.081,.041)],AL,.54)
        b.shell([(x+.106,z,.075,.039),(x+.114,z,.071,.034)],GL,.54)
    else:
        q=x+(.098 if scoot else .063);h=z if scoot else z-.008
        for a,c,ra,rb,m in [(-1.18,-.29,.48,1,ABS),(-.29,-.10,1,1.03,AL),(-.10,0,.89,.89,WI),(0,.14,.84,.76,GL)]:
            b.tube([(q+a*r,0,h),(q+c*r,0,h)],[ra*r,rb*r],m,16)
        for j in range(-4,5):
            hh=math.sqrt(.76**2-(j*.15)**2)*r
            b.tube([(q+.135*r,j*.15*r,h-hh),(q+.135*r,j*.15*r,h+hh)],.00094,SP,4)
        b.ell((q+.145*r,0,h),(.003,.204*r,.204*r),AL,10,5)
    if not scoot:
        b.wire((x-.018,.121,z+.018),(x-.018,.173,z-.047),(x-.048,.009,z-.138),.0045)

def spring(b,p,q):
    a,c=map(Vector,(p,q));v=(c-a).normalized();u=v.cross(Vector((0,1,0))).normalized();w=v.cross(u)
    b.tube([a,a.lerp(c,.35),a.lerp(c,.38),a.lerp(c,.89),c],[.022,.022,.013,.013,.021],AL,9)
    b.tube([a.lerp(c,.25+.65*k/49)+.023*(cos(k*.84)*u+sin(k*.84)*w) for k in range(50)],.0058,WI,5)
    for x,y,z in (p,q):b.axle(x,z,y-.026,y+.026,.013,AL,6)

def scooter(b,i,p,style):
    rear=-.565;front=.572;r=.24
    long=style=='双人踏板车';cargo=style=='尾箱踏板车';buy=style=='购物踏板车'
    seat=LE if i in (8,13,15) else SE
    for x in (rear,front):wheel(b,x,r,.044,p,'scooter',i)
    guard(b,rear,r,.267,.063,1.24,3.48,ABS)
    for s in S:
        y=.078*s
        b.tube([(front,y,r),(.512,y,.435),(.368,.046*s,.69)],[.027,.024,.016],AL)
        b.tube([(front,y,r-.015),(.52,y,.412)],[.03,.026],ABS)
        b.wire((front,y,r+.03),(.445,s*.123,.55),(.369,s*.047,.78),.005)
        b.beam((rear,.081*s,.24),(-.175,.091*s,.276),.036,.049,ABS)
        spring(b,(rear,.084*s,r+.005),(-.675,.134*s,.508))
        b.axle(rear,r,s*.078,s*.116,.053,ABS)
        b.axle(rear,r,s*.11,s*.12,.026,AL,8)
        b.beam((-.392,.148*s,.339),(-.30,.212*s,.33),.036,.019,AL)
        b.beam((-.356,.175*s,.345),(-.30,.215*s,.337),.04,.021,RU)
    b.shell([(-.277,.299,.117,.048),(-.164,.266,.178,.053),(.159,.268,.176,.054),(.248,.287,.158,.067),(.309,.348,.127,.041)],p,.53)
    b.box((-.004,0,.32),(.351,.302,.021),RU)
    for j in range(-6,7):b.box((j*.024,0,.332),(.013,.28,.005),ABS)
    for s in S:
        b.tube([(-.18,.154*s,.309),(.21,.15*s,.313),(.26,.134*s,.378)],.009,AL,6)
    # Layered cowl and cover, with a wide lower edge tapering into the steering tube.
    b.shell([(.163,.345,.119,.039),(.225,.445,.169,.154),(.297,.548,.181,.18),(.366,.634,.162,.153),(.436,.662,.121,.121),(.47,.688,.069,.076)],p,.58 if i%2 else .94)
    b.shell([(.179,.416,.122,.056),(.202,.45,.158,.091),(.253,.552,.158,.144),(.324,.643,.146,.119),(.368,.68,.123,.076)],ABS)
    b.shell([(.419,.62,.068,.114),(.451,.644,.074,.102),(.481,.676,.047,.067)],ABS,.67)
    for j in range(3):
        b.box((.478,.0,.648+j*.022),(.012,.083-j*.01,.007),AL if j==0 else WI)
    for s in S:
        b.ell((.421,s*.116,.691),(.022,.028,.043),AL)
        b.ell((.43,s*.122,.693),(.019,.026,.036),AMB)
        b.tube([(.204,s*.149,.35),(.246,s*.168,.503),(.327,s*.166,.659),(.391,s*.14,.695)],.006,ABS)
    b.tube([(.364,0,.695),(.356,0,.865),(.371,0,.967)],[.045,.037,.024],ABS)
    handle(b,.37,.983 if i%2 else .954,True,i,p,1 if i in (5,13,20) else 2)
    if buy:
        basket(b,.626,.621,.164)
        for s in S:
            b.tube([(.414,.09*s,.591),(.613,.09*s,.615),(.64,.09*s,.623)],.009,WI)
            b.tube([(.411,.076*s,.748),(.508,.076*s,.768)],.008,WI)
    # A split battery hull, removable side fascias, pillion rails, piped saddle and rear lights.
    b.shell([(-.817,.559,.065,.045),(-.766,.56,.14,.074),(-.626,.562,.174,.081),(-.454,.532,.189,.106),(-.278,.463,.171,.163),(-.193,.443,.148,.132),(-.136,.388,.106,.061)],ABS,.47)
    b.shell([(-.815,.569,.073,.046),(-.755,.573,.161,.076),(-.596,.581,.187,.091),(-.446,.548,.193,.123),(-.339,.481,.189,.161),(-.236,.481,.172,.156),(-.188,.466,.134,.116)],p,.62)
    for s in S:
        b.tube([(-.787,s*.128,.55),(-.732,s*.162,.542),(-.588,s*.187,.513),(-.432,s*.194,.498),(-.328,s*.184,.461),(-.262,s*.171,.407)],.006,AL if i%2 else ABS,6)
        b.ell((-.477,s*.194,.567),(.067,.004,.014),AL,10,5)
        b.tube([(-.503,s*.193,.565),(-.438,s*.193,.565)],.006,ABS,5)
        b.tube([(-.503,s*.173,.594),(-.594,s*.186,.678),(-.741,s*.179,.668),(-.818,s*.118,.645),(-.809,s*.095,.596)],.013,AL)
        b.ell((-.789,s*.108,.553),(.032,.038,.026),AMB)
    x=-.805 if long else -.70
    b.shell([(x,.687,.091,.031),(x+.044,.697,.143,.044),(-.54,.701,.165,.047),(-.47,.684,.172,.046),(-.348,.668,.169,.053),(-.236,.663,.139,.043),(-.184,.64,.091,.028),(-.166,.626,.042,.021)],seat,.55)
    for s in S:
        b.tube([(x,s*.09,.693),(x+.044,s*.144,.713),(-.54,s*.163,.718),(-.47,s*.172,.7),(-.348,s*.168,.686),(-.236,s*.137,.68),(-.184,s*.09,.649)],.0028,ST if seat==LE else ABS,5)
    b.ell((-.816,0,.566),(.038,.101,.05),ABS)
    b.ell((-.827,0,.566),(.032,.093,.041),RED)
    b.box((-.855,0,.418),(.016,.155,.086),ABS)
    b.box((-.865,0,.418),(.006,.147,.078),'牌照')
    u=(i-1)%4;v=(i-1)//4
    uv=[((u+a)/4,1-(v+1-c)/6) for a,c in ((.01,.01),(.99,.01),(.99,.99),(.01,.99))]
    b.face([(-.8682,y,z) for y,z in ((.073,.379),(-.073,.379),(-.073,.457),(.073,.457))],'棚车 · 褪色号牌',uv)
    b.tube([(-.792,0,.515),(-.849,0,.452),(-.851,0,.408)],.015,WI)
    for s in S:b.ell((-.869,s*.053,.447),(.003,.006,.006),ST,7,4)
    if cargo:
        for s in S:
            b.tube([(-.65,s*.15,.589),(-.784,.148*s,.749),(-.935,.115*s,.754)],.013,AL)
        b.box((-.823,0,.763),(.265,.295,.028),ABS)
        b.shell([(-.993,.864,.118,.068),(-.951,.87,.18,.105),(-.758,.876,.187,.114),(-.679,.883,.149,.103),(-.668,.892,.11,.077)],p if i%2 else ABS,.49)
        b.shell([(-.997,.89,.124,.014),(-.95,.896,.183,.014),(-.755,.905,.19,.014),(-.67,.915,.142,.014)],RU,.53)
        b.ell((-.99,0,.911),(.016,.123,.023),RED)
        b.box((-.998,0,.856),(.019,.046,.038),AL)
    elif long and i!=8:
        for s in S:b.tube([(-.733,s*.164,.647),(-.826,s*.115,.71),(-.83,s*.105,.818)],.012,AL)
        b.ell((-.821,0,.822),(.044,.151,.085),seat)
    return (-.22,.09,.27)

def cycle(b,i,p,style):
    compact='小轮' in style;elec=compact or '电池' in style
    step='低跨' in style or elec
    travel='旅行' in style
    x=.496 if compact else .556
    r=.257 if compact else .308 if elec else .345
    kind='compact' if compact else 'assist' if elec else 'pedal'
    seat=(-.224,0,.715 if elec else .763); crank=(-.084,0,.308)
    head=(.343,0,.783) if elec else (.399,0,.822)
    c=.394 if elec else .458;h=.98+.025*sin(i)
    for a in (x,-x):wheel(b,a,r,.034 if elec else .022,p,kind,i)
    b.tube([crank,seat],.023 if elec else .017,p,10)
    b.tube([crank,(.066,0,.291),(.295,0,.622),head] if elec else [crank,(.349,0,.661),head],.032 if elec else .019,p,12)
    if not elec:
        b.tube([seat,(-.101,0,.475),(.047,0,.456),(.349,0,.67)] if step else [seat,head],.016,p)
    elif compact:
        b.shell([(-.311,.443,.069,.078),(-.21,.457,.106,.114),(-.091,.449,.101,.115),(-.048,.438,.065,.084)],p,.48)
        b.box((.042,0,.323),(.151,.217,.025),ABS)
        for j in range(6):b.box((-.02+.024*j,0,.338),(.008,.193,.009),RU)
    else:
        b.beam((.037,0,.363),(.211,0,.606),.117,.088,ABS)
        b.beam((.159,0,.539),(.21,0,.61),.12,.094,AL)
        b.beam((.045,-.058,.382),(.146,-.058,.523),.008,.016,AL)
    for s in S:
        y=s*.053
        b.tube([(-x,y,r),(-.246,.044*s,seat[2]-.03),seat],.011,p)
        b.tube([(-x,y,r),(-.118,y,.308),crank],.014,p)
        b.tube([(x,y,r),(x-.052,y,r+.125),(.364 if not elec else .317,y,.657),(.362 if not elec else .317,0,.687)],.014,p)
        b.tube([(x,y,r),(x-.052,y,r+.125)],.018,AL)
        z=2*r+.058
        b.tube([(-x,.063*s,r),(-x-.119,s*.069,z),(-x+.096,s*.069,z),(-x,.063*s,r)],.007,AL)
        b.tube([(-x-.185,s*.071,z),(-x+.173,s*.071,z),(-.228,.017*s,.69)],.008,WI)
        b.tube([(x,.061*s,r),(x+.297*(r/.345),.03*s,1.60*r)],.0034,SP,5)
        ang=.71*i
        a=(-.084+.155*s*cos(ang),.096*s,.308+.155*s*sin(ang))
        b.tube([(-.084,.085*s,.308),a],.011,AL,6)
        b.box((a[0],.123*s,a[2]),(.086,.086,.022),RU)
        b.box((a[0]+.043,.123*s,a[2]),(.005,.069,.011),AMB)
        if compact:spring(b,(-x,.069*s,r),(-.373,.069*s,.563))
        if travel:
            b.box((-.56,.128*s,.608),(.254,.116,.191),PA)
            for j in (-.644,-.478):b.box((j,.128*s,.609),(.024,.124,.204),ST)
    for j in range(-2,3):b.axle(-x+j*.081,z,-.071,.071,.006,AL,6)
    if compact:b.ell((-x,0,z+.041),(.172,.097,.041),SE)
    b.box((-x-.171,0,z),(.029,.083,.052),WI)
    b.ell((-x-.182,0,z),(.022,.037,.021),RED,9,5)
    b.axle(-.084,.308,-.095,.095,.026,AL)
    for a,rr,hh in ((-.084,.083,.308),(-x,.041,r)):
        tire(b,(a,-.07,hh),rr,.005,WI,28,5)
        for j in range(5):
            t=tau*j/5
            b.beam((a,-.07,hh),(a+rr*cos(t),-.07,hh+rr*sin(t)),.008,.013,AL)
    for s in S:b.tube([(-x,-.07,r+s*.041),(-.084,-.07,.308+s*.084)],.0055,ST,6)
    b.tube([seat,(-.259,0,.857)],.014,AL)
    b.tube([seat,(-.229,0,seat[2]+.026)],.024,WI)
    b.shell([(-.371,.885,.051,.019),(-.343,.884,.091,.034),(-.261,.885,.077,.033),(-.198,.889,.037,.022),(-.111,.886,.023,.014)],LE if i%2==0 else SE)
    b.tube([head,(head[0]+.013,0,h-.07),(c,0,h)],.015,AL)
    handle(b,c,h,False,i,p,1 if elec and i%3 else 0)
    b.wire((c,0,h-.01),(.482,-.094,.702),(x,-.063,r),.0038)
    b.wire((c,0,h-.013),(.27,.052,.787),(-.224,.01,.758) if not step else (-.154,.009,.535),.003)
    if step and (not compact or i==17):
        center=.565 if elec else .627;low=2*r+.061
        basket(b,center,low,.141+.017*cos(i))
        for s in S:
            b.tube([(x,s*.067,r),(center,s*.084,low)],.007,WI)
            b.tube([head,(center-.116,.067*s,low+.119)],.006,WI)
    return (-.263,.052,.308+(r-.308)*.38)

def bvh(o):
    return BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons],epsilon=.005)

def weather_bikes(scene,cache):
    """Rebuild the two sheltered rows in place, preserving their names and parent transforms."""
    for n,h,r,m in [(GL,'869296',.29,.42),(LE,'654735',.67,.06)]:
        if n not in M:mat(n,h,r,m)
    mat('棚车 · 褪色号牌','aaa484',.63,.13,cache/'court-cycle-tags.jpg')
    racks=[o for o in scene.objects if o.name.startswith(('北棚 · 14','南棚 · 14','南棚 · 现浇','北棚 · 现浇'))]
    # Place the luminous surfaces under the real strips so that spokes and glass still read in shadow.
    for rack in racks:
        for f in rack.data.polygons:
            if rack.data.materials[f.material_index].name!='灯罩' or f.normal.z>-.98:continue
            led=bpy.data.lights.new('棚灯 · 旧灯管漫射','AREA')
            led.shape='RECTANGLE';led.size=.92;led.size_y=.073;led.energy=12;led.color=(1,.91,.78)
            strip=bpy.data.objects.new(led.name,led)
            bpy.data.collections['展示相机与日光'].objects.link(strip)
            strip.location=rack.matrix_world@f.center-Vector((0,0,.007))
    obstacles=[bvh(o) for o in racks]
    island=scene.objects['中央圆角岛 18.5 × 11.5 m']
    ground=(island.matrix_world@island.data.vertices[0].co).z
    vehicles=sorted([o for o in scene.objects if o.name.startswith(('自行车 ','电动车 '))],key=lambda o:int(o.name.split(' ')[1]))
    rng=random.Random(442861)
    back={2,4,5,9,11,13,16,19,20,23}
    slots=[0,2,3,4,5,6,7,9,10,11,12,0,1,2,3,4,6,7,8,9,10,11,12]
    yaw=[12,-14,-3,8,-9,-12,6,16,-4,-8,12,-14,7,14,3,-7,8,2,-13,6,-3,11,-4]
    depth=[2.94,2.62,3.08,2.72,3.17,2.78,2.57,2.67,3.04,2.89,2.64,2.83,3.12,2.68,3.00,2.72,3.06,2.54,2.89,2.62,3.09,2.87,2.72]
    for i,o in enumerate(vehicles,1):
        style=o.name.split('·')[-1].strip()
        is_scoot=style in ('双人踏板车','购物踏板车','尾箱踏板车')
        p=next(m.name for m in o.data.materials if m and '车漆' in m.name)
        b=Ride();b.shift=i*.227
        joint=(scooter if is_scoot else cycle)(b,i,p,style)
        # Roll the chassis about the ground line, then drop the kickstand onto the plane.
        a=rng.uniform(.028,.107)
        b.v=[(x,y*cos(a)+z*sin(a),z*cos(a)-y*sin(a)) for x,y,z in b.v]
        low=min(v[2] for v in b.v)
        b.v=[(x,y,z-low) for x,y,z in b.v]
        x,y,z=joint
        q=(x,y*cos(a)+z*sin(a),z*cos(a)-y*sin(a)-low)
        b.tube([q,(x-.083,.19,.034),(x-.11,.208,.009)],.011,WI)
        b.tube([q,(x-.049,.162,.172)],.006,AL)
        b.box((x-.117,.21,.006),(.063,.039,.012),ABS)
        temp=b.build('车架临时组装',o.users_collection[0]);prev=o.data;o.data=temp.data
        bpy.data.objects.remove(temp,do_unlink=True)
        if prev.users==0:bpy.data.meshes.remove(prev)
        o.data.name=o.name+' · 修复'
        sign=1 if i>11 else -1
        base=-5.965+.97*slots[i-1];d=depth[i-1]
        # The U-shaped ground rings lie between parking spaces. Keep handlebars separated
        # and test every proposed position against columns, rings and previously parked bikes.
        for attempt in range(40):
            a=math.radians(yaw[i-1] if attempt==0 else rng.uniform(-13,13))
            dx=rng.uniform(-.084,.084)
            y=d if attempt==0 else rng.uniform(2.61,3.06)
            o.location=(base+dx,sign*y,ground-.00035)
            o.rotation_euler.z=sign*pi/2+(pi if i in back else 0)+a
            bpy.context.view_layer.update()
            tree=bvh(o)
            if not any(tree.overlap(t) for t in obstacles):break
        else:raise RuntimeError('无可用净距 '+o.name)
        obstacles.append(tree)
        o['停车']='车尾向外' if i in back else '车头向外'
        o['停车偏角']=round(math.degrees(a),1)
        o['细节']='无自发光灯罩 / 胎圈及独立辐条 / 线束 / 落地边撑'
    print('棚下车辆',len(vehicles),'地面',ground,'车尾向外',len(back),flush=True)
