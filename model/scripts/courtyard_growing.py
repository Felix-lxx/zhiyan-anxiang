"""Virginia creeper, domestic planting, and farmed beds for the residential courtyard."""
import math
import random
from mathutils import Vector
from courtyard_mesh import Batch

rng=random.Random(41509)
colors=['藤叶 · 墨绿','藤叶 · 橄榄','藤叶 · 叶背','藤叶 · 浅梢','藤叶 · 黄绿']
def ivy_leaf(b,point,down,across,size,material):
    """Folded three-lobed leaf with its petiole, shoulder lobes and drip tip."""
    p=Vector(point);d=Vector(down).normalized()*size;w=Vector(across).normalized()*size
    normal=d.cross(w).normalized()
    tip=p+d*1.07
    edge=[p-w*.11-d*.03,p-w*.42-d*.10,p-w*.56+d*.12,p-w*.47+d*.26,p-w*.62+d*.42,p-w*.28+d*.45,
          tip,p+w*.29+d*.46,p+w*.61+d*.37,p+w*.43+d*.24,p+w*.55+d*.07,p+w*.32-d*.11,p+w*.10]
    ridge=p+d*.32+normal*size*.135
    for i in range(len(edge)):b.face([edge[i],ridge,edge[(i+1)%len(edge)]],material)

def creeper(x,start,end,height,side):
    b=Batch();wire=Batch();len_y=end-start
    def drop_limit(y):
        t=(y-start)/len_y
        return min(height-.03,.26+1.48*sum(a*math.exp(-((t-m)/s)**2) for m,s,a in [(.03,.044,.49),(.17,.065,.83),(.32,.034,.54),(.44,.059,1),(.61,.054,.58),(.794,.063,.95),(.961,.031,.61)]))
    for i in range(int(len_y*9)):
        y=rng.uniform(start+.08,end-.08);depth=drop_limit(y)*rng.uniform(.48,1)
        spread=rng.uniform(-.36,.36);wave=rng.uniform(0,6.3);n=max(5,round(depth/.079))
        def pt(f):
            return Vector((x+side*(.129+.017*math.sin(5*f+wave)+.014*f),y+spread*f+.063*math.sin(f*7+wave),height+.069-depth*f))
        stems=[pt(j/n) for j in range(n+1)]
        wire.tube(stems,[.012*(1-.65*j/n) for j in range(n+1)],'藤本木茎',6)
        for j in range(1,n+1):
            f=j/n;p=stems[j];sgn=1 if j%2 else -1
            q=p+Vector((side*.021,sgn*rng.uniform(.07,.15),rng.uniform(.015,.06)))
            wire.tube([p,q],.004,'藤本木茎',4)
            for k in range(3):
                t=q+Vector((side*rng.uniform(.003,.045),rng.uniform(-.038,.038),rng.uniform(-.032,.014)))
                ivy_leaf(b,t,(side*rng.uniform(.08,.39),sgn*rng.uniform(-.28,.88),-1),(0,1,sgn*.3),rng.uniform(.052,.114)*(1-.23*f),rng.choices(colors,[36,36,12,9,4])[0])
    for i in range(int(len_y*110)):
        y=rng.uniform(start,end);offset=rng.uniform(-.08,.152)
        p=(x+side*offset,y,height+.096+rng.uniform(-.012,.063))
        ivy_leaf(b,p,(side*rng.uniform(.57,.99),rng.uniform(-.67,.67),rng.uniform(-.51,.06)),(0,1,.18),
                 rng.uniform(.051,.10),rng.choices(colors,[17,34,22,18,5])[0])
    return b,wire

def cabbage(b,x,y,z,rad,kind):
    for j in range(11 if kind==0 else 7):
        a=j*2.399+rng.uniform(-.27,.27);n=Vector((math.cos(a),math.sin(a),0));side=Vector((-n.y,n.x,0))
        L=rad*(1-j*.042)*rng.uniform(.82,1.28)
        p=Vector((x,y,z));width=L*(.49 if kind==0 else .10)
        tip=p+n*L+Vector((0,0,L*(.44+j*.059 if kind==0 else 1.45)))
        mid=p+.48*n*L+Vector((0,0,L*(.75 if kind==0 else .96)))
        m=rng.choices(['菜青','老菜叶','嫩菜叶','叶背灰绿'],[6,5,2,2])[0]
        for s in (-1,1):
            b.face([p,mid,mid+side*width*s+Vector((0,0,-.035))],m)
            b.face([mid,tip,mid+side*width*s+Vector((0,0,-.035))],m)
def gardens():
    soil=Batch();plants=Batch();rack=Batch()
    plots=[(-10.38,-41.74,2.85,2.20,0),(-6.88,-41.87,3.25,2.05,1),(-3.01,-41.80,3.25,2.33,0),
           (-10.73,-38.74,2.5,2.64,1),(-7.27,-38.92,3.12,2.69,0),(-3.5,-38.72,3.05,2.52,2)]
    for i,(x,y,w,d,kind) in enumerate(plots):
        soil.box((x,y,.075),(w,d,.144),'畦沟湿土')
        for s in (-1,1):
            for j in range(math.ceil(w/.49)):
                step=w/math.ceil(w/.49);xx=x-w/2+(j+.5)*step
                soil.box((xx,y+s*d/2,.089+rng.uniform(-.018,.018)),(step-.012,.075,.17),rng.choice(['巷口砖红','埂石灰','土棕砖']))
            for j in range(math.ceil(d/.48)):
                step=d/math.ceil(d/.48)
                soil.box((x+s*w/2,y-d/2+(j+.5)*step,.086),(.078,step-.011,.164),rng.choice(['埂石灰','土棕砖']))
        if kind==2:
            for j in range(4):
                xx=x+(j-1.5)*.79
                rack.tube([(xx,y-.72,.12),(xx+.05,y-.1,1.42)],.017,'旧竹竿')
                rack.tube([(xx+.05,y-.1,1.42),(xx-.07,y+.65,.12)],.016,'旧竹竿')
                for k in range(26):
                    z=.18+k*.044;yy=y-.72+(z-.12)*.52
                    ivy_leaf(plants,(xx+.085*math.sin(k*.6),yy,z),(.4,1,-.5),(1,-.2,0),rng.uniform(.061,.113),rng.choice(colors[:4]))
            rack.tube([(x-1.4,y-.10,1.42),(x+1.43,y-.1,1.43)],.021,'旧竹竿')
        for j in range(5 if kind==0 else 6):
            for k in range(6):
                if rng.random()<(0.24 if i in (3,5) else .09):continue
                xx=x+(j/((4 if kind==0 else 5))-.5)*(w-.45)+rng.uniform(-.085,.085)
                yy=y+(k/5-.5)*(d-.36)+rng.uniform(-.07,.07)
                cabbage(plants,xx,yy,.15,rng.uniform(.15,.302)*(1.15 if kind==0 else .78),kind)
    # A loose wire garden fence, not a continuous wall, outlines the outside beds.
    for y in (-43.24,-36.96):
        for xx in (-12.12,-8.65,-5.24,-1.44):
            rack.tube([(xx,y,0),(xx+.038,y,.91+rng.uniform(-.11,.16))],.026,'旧竹竿')
        for k in range(4):
            rack.tube([(-12.10,y,.22+.174*k),(-8.65,y,.196+.174*k),(-5.24,y,.21+.174*k),(-1.44,y,.2+.174*k)],.006,'钢丝',5)
    return soil,plants,rack

def flower_clump(b,x,y,z,r,palette):
    for j in range(5):
        a=rng.random()*math.tau;s=rng.uniform(0,r*.59)
        xx=x+s*math.cos(a);yy=y+s*math.sin(a);h=rng.uniform(.45,1.05)*r
        b.face([(x-.004,y,z),(x+.004,y,z),(xx+.003,yy,z+h),(xx-.003,yy,z+h)],'老菜叶')
        for k in range(5):
            a=k*math.tau/5;u,v=math.cos(a),math.sin(a);L=rng.uniform(.018,.031)
            b.face([(xx,yy,z+h),(xx+u*L*.74-v*L*.49,yy+v*L*.74+u*L*.49,z+h+.004),(xx+u*L,yy+v*L,z+h+.014),(xx+u*L*.74+v*L*.49,yy+v*L*.74-u*L*.49,z+h+.004)],palette)
    cabbage(b,x,y,z,r*.42,1)
