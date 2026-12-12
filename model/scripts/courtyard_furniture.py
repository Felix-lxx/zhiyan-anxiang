"""Editable residential courtyard furnishings in metres. XY is the local ground plane."""
import math
import random

from courtyard_mesh import Batch

rng = random.Random(611)
BLUE, YELLOW = '健身器械 · 靛蓝', '健身器械 · 旧黄'
METAL, WOOD, DARK = '旧漆钢构', '木条', '铸铁'
GROUND = '活动区 · 水泥'


def post(b,x,y,h,r=.052):
    b.box((x,y,.025),(.23,.23,.05),METAL)
    b.tube([(x,y,.05),(x,y,h)],r,BLUE,12)
    b.tube([(x,y,h-.04),(x,y,h+.025)],r+.012,YELLOW,12)


def climber():
    b=Batch()
    for x in (-1.35,1.35):
        for y in (-.43,.43):
            post(b,x,y,2.1)
        for i in range(1,7):
            z=.31*i
            b.tube([(x,-.43,z),(x,.43,z)],.022,YELLOW)
    for y in (-.43,.43):
        b.tube([(-1.35,y,2.1),(1.35,y,2.1)],.034,YELLOW)
    for j in range(9):
        x=-1.19+.298*j
        b.tube([(x,-.43,2.1),(x,.43,2.1)],.023,YELLOW)
    return b


def walker():
    b=Batch()
    for x in (-.69,.69):
        post(b,x,0,1.30,.065)
        b.tube([(x,0,1.19),(x,.32,1.33),(x,.39,1.35)],.038,BLUE)
        pivot=x*.59
        b.tube([(pivot,0,1.03),(pivot,.04,.75),(pivot,-.12,.31)],.031,YELLOW)
        b.box((pivot,-.135,.283),(.24,.42,.054),YELLOW)
        for k in range(5):b.box((pivot,-.27+.065*k,.313),(.19,.018,.011),'橡胶')
    b.tube([(-.69,0,1.03),(.69,0,1.03)],.047,BLUE)
    b.tube([(-.69,.39,1.35),(.69,.39,1.35)],.036,YELLOW)
    return b


def waist_turner():
    b=Batch()
    post(b,0,0,1.30,.076)
    for a in (0,2.094,4.189):
        x,y=math.cos(a),math.sin(a)
        b.tube([(0,0,.15),(.37*x,.37*y,.15),(.55*x,.55*y,.22)],.053,BLUE)
        b.tube([(.55*x,.55*y,.22),(.55*x,.55*y,.26)],.233,YELLOW,26)
        b.tube([(0,0,1.18),(.25*x,.25*y,1.18),(.29*x,.29*y,1.16)],.032,YELLOW)
    return b


def ping_pong():
    b=Batch()
    for x in (-.86,.86):
        for y in (-.47,.47):
            b.box((x,y,.35),(.16,.16,.70),'水泥路缘')
        b.box((x,0,.63),(.17,1.15,.17),'路缘深')
    b.box((0,0,.714),(2.76,1.54,.086),'水泥路缘')
    b.box((0,0,.761),(2.74,1.525,.02),'乒乓台 · 褪绿')
    for y in (-.747,0,.747):
        b.box((0,y,.773),(2.72,.017,.004),'路标白')
    for x in (-1.353,1.353):
        b.box((x,0,.774),(.018,1.50,.004),'路标白')
    for y in (-.835,.835):
        b.tube([(0,y,.74),(0,y,.94)],.019,'氧化钢板')
    for j in range(58):
        y=-.82+j*.0288
        b.tube([(0,y,.777),(0,y,.922)],.0028,'钢丝',4)
    for j in range(7):
        z=.783+j*.023
        b.tube([(0,-.82,z),(0,.82,z)],.0033,'钢丝',4)
    b.box((0,0,.928),(.015,1.68,.019),'路标白')
    return b


def clothesline():
    b=Batch()
    for x in (-2.35,2.35):
        for y in (-.44,.44):
            b.tube([(x,y,0),(x,y,1.98)],.031,'氧化钢板')
        b.tube([(x,-.58,2.00),(x,.58,2.00)],.031,'氧化钢板')
    for idx,y in enumerate((-.42,.42)):
        def z(x):return 1.98-.093*(1-(x/2.35)**2)
        b.tube([(x,y,z(x)) for x in [-2.35+i*.47 for i in range(11)]],.008,'钢丝',5)
        for j in range(5 if idx==0 else 3):
            x=-2+j*.84+rng.uniform(0,.16)
            w=rng.uniform(.34,.70);drop=rng.uniform(.47,.85)
            fabric=rng.choice(['布 · 米白','布 · 靛青','布 · 灰粉','布 · 鼠尾草'])
            def point(k,row):
                u=x+w*k/10
                return (u,y+.043*math.sin(1.9*k+.24*row)+row*.031,z(u)-drop*row/3+.022*math.sin(k*.51)*row/3)
            for row in range(3):
                for k in range(10):
                    b.face([point(k,row),point(k+1,row),point(k+1,row+1),point(k,row+1)],fabric)
            for u in (x+.04,x+w-.04):b.box((u,y,z(u)+.012),(.026,.032,.076),WOOD)
    return b


def seat(chair=True):
    b=Batch()
    w,h=(.52,.443) if chair else (.97,.755)
    for x in (-1,1):
        for y in (-1,1):
            p=(x*w*.48,y*w*.48,.01)
            q=(x*w*.39,y*w*.39,h)
            b.beam(p,q,.045,.045,METAL)
    for j in range(5):
        b.box((0,w*(j-2)/5,h),(w,w*.187,.04),WOOD)
    if chair:
        for x in (-.21,.21):b.tube([(x,.20,.40),(x,.27,.84)],.018,METAL)
        for z in (.65,.76):b.box((0,.24+(z-.65)*.15,z),(.51,.029,.086),WOOD)
    return b


def wheeled_bin(color):
    b=Batch()
    for y in (-.215,.215):
        b.tube([(-.185,y-.025,.085),(-.185,y+.025,.085)],.081,'橡胶',16)
    rings=[]
    for z,w,d in ((.07,.45,.43),(.78,.57,.53),(.84,.59,.54)):
        rings.append([(i*w/2,j*d/2,z) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]])
    for low,high in zip(rings,rings[1:]):
        for i in range(4):
            j=(i+1)%4;b.face([low[i],low[j],high[j],high[i]],color)
    b.face(rings[0][::-1],color);b.face(rings[-1],color)
    b.box((0,0,.867),(.627,.579,.046),color)
    b.tube([(-.16,.255,.87),(-.16,.255,.914),(.16,.255,.914),(.16,.255,.87)],.012,METAL)
    b.box((0,-.261,.62),(.19,.009,.144),'布 · 米白')
    return b


def display_board(index):
    b=Batch()
    for x in (-1.21,1.21):
        b.box((x,0,.043),(.25,.25,.086),'水泥路缘')
        b.box((x,0,1.09),(.087,.091,2.13),METAL)
    b.box((0,0,1.38),(2.66,.097,1.20),WOOD)
    for y,s in ((-.052,1),(.052,-1)):
        b.face([(-s*1.245,y,.849),(s*1.245,y,.849),(s*1.245,y,1.914),(-s*1.245,y,1.914)],'公告画面'+str(index),[(0,0),(1,0),(1,1),(0,1)])
    b.box((0,0,2.085),(2.88,.39,.068),'氧化钢板')
    return b


def kiosk():
    b=Batch()
    b.box((0,0,.075),(2.13,1.86,.15),'路缘深')
    b.box((0,0,.59),(1.82,1.58,.89),'岗亭 · 灰绿')
    for x in (-.87,.87):
        for y in (-.74,.74):b.box((x,y,1.60),(.09,.09,1.36),METAL)
    for y in (-.755,.755):
        b.box((0,y,1.59),(1.68,.045,1.05),'岗亭 · 玻璃')
        b.box((0,y*1.04,1.59),(.046,.036,1.13),METAL)
        b.box((0,y*1.05,1.03),(1.87,.086,.074),METAL)
    for x in (-.88,.88):
        b.box((x,0,1.59),(.052,1.44,1.05),'岗亭 · 玻璃')
        b.box((x*1.04,0,1.59),(.035,.047,1.14),METAL)
    b.box((0,0,2.22),(1.89,1.64,.18),'岗亭 · 灰绿')
    b.box((0,0,2.34),(2.14,1.91,.13),'路缘浅')
    b.box((0,0,2.415),(1.91,1.69,.027),'路缘深')
    return b
