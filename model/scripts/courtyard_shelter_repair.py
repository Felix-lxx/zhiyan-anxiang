"""Aged sheet-metal canopies and the mix of resident two-wheelers under them."""
import math
import random
import bpy
from courtyard_mesh import Batch,mat,M
from courtyard_cycles import bike,scooter,tire,fender,shell

def basket(b,x,z,wide=.15,depth=.24):
    for k in range(4):
        f=k/3;half=wide*(.72+.28*f);d=depth*(.80+.20*f)*.5
        b.tube([(x-d,-half,z+f*.17),(x+d,-half,z+f*.17),(x+d,half,z+f*.17),(x-d,half,z+f*.17),(x-d,-half,z+f*.17)],.0045,'钢丝',5)
    for i in range(-3,4):
        for s in (-1,1):
            b.tube([(x+i/3*depth*.4,s*wide*.72,z),(x+i/3*depth*.50,s*wide,z+.17)],.0031,'钢丝',4)
            b.tube([(x+s*depth*.4,i/3*wide*.72,z),(x+s*depth*.50,i/3*wide,z+.17)],.0031,'钢丝',4)

def battery_cycle(paint,kind):
    b=Batch()
    compact=kind=='小轮踏板电动车'
    r=.237 if compact else .284
    rear=-.49 if compact else -.57
    front=.49 if compact else .57
    z=r+.032
    for x in (rear,front):
        tire(b,(x,0,z),r,.032,'橡胶',40,9)
        tire(b,(x,0,z),r-.037,.014,'铝合金',32,7)
        hub=.084 if x==rear else .030
        b.tube([(x,-.054,z),(x,.054,z)],hub,'氧化钢板' if x==rear else '铝合金',18)
        for j in range(24):
            a=math.tau*j/24
            b.tube([(x+hub*math.cos(a+.44),(-1)**j*.042,z+hub*math.sin(a+.44)),(x+(r-.046)*math.cos(a),0,z+(r-.046)*math.sin(a))],.0026,'辐条',4)
        fender(b,(x,0,z),r+.045,-.12,math.pi+.19,.043,paint)
    for sign in (-1,1):
        b.tube([(front,sign*.047,z),(.39,sign*.048,.61),(.32,sign*.033,.72)],.015,'铝合金',9)
        b.tube([(rear,sign*.047,z),(-.13,sign*.04,.285),(-.25,sign*.02,.74)],.017,paint,9)
        b.tube([(rear,sign*.047,z),(-.27,sign*.037,.62)],.013,paint)
    crank=(-.11,0,.282)
    b.tube([crank,(.085,0,.28),(.305,0,.60),(.322,0,.74)],.032 if compact else .027,paint,12)
    if compact:
        shell(b,[(-.27,.37,.068,.074),(-.22,.38,.119,.102),(-.045,.369,.115,.087),(.025,.34,.066,.062)],paint)
        b.box((.003,0,.299),(.29,.21,.029),'橡胶')
    else:
        b.beam((.067,0,.344),(.235,0,.578),.090,.099,'蓄电盒 · 石墨塑料')
        b.beam((.089,-.048,.389),(.199,-.048,.548),.010,.020,'铝合金')
    b.tube([(-.245,0,.626),(-.27,0,.802)],.019,'铝合金')
    b.ell((-.265,0,.818),(.138,.096,.039),'鞍座')
    b.tube([(.322,0,.716),(.35,0,.873),(.325,0,.926)],.018,'铝合金')
    for s in (-1,1):
        b.tube([(.33,0,.926),(.31,.16*s,.932),(.235,.264*s,.966)],.012,'铝合金',9)
        b.tube([(.271,.209*s,.952),(.232,.271*s,.969)],.018,'橡胶')
        b.tube([(.29,.19*s,.944),(.376,.12*s,.819),(.389,.032*s,.690)],.004,'钢丝',5)
        b.tube([(-.11,.060*s,.282),(-.11+.107*s,.077*s,.282+s*.022)],.010,'铝合金')
        b.box((-.11+.107*s,.105*s,.282+s*.022),(.075,.059,.017),'橡胶')
        b.tube([(rear,s*.052,z),(rear-.10,s*.065,z+r+.069),(-.27,s*.065,z+r+.069)],.009,'铝合金')
    tire(b,(-.11,-.050,.282),.071,.008,'铝合金',24,5)
    b.tube([(rear,-.055,z+.052),(-.109,-.055,.355),(-.056,-.055,.338)],.012,'氧化钢板')
    b.box((rear-.03,0,z+r+.074),(.37,.146,.022),'氧化钢板')
    b.ell((.354,0,.785),(.043,.053,.044),'灯罩')
    b.ell((rear-.183,0,z+r+.086),(.021,.045,.024),'尾灯')
    if not compact:basket(b,.49,.651)
    else:b.ell((rear-.017,0,z+r+.111),(.174,.101,.038),'鞍座')
    b.tube([(-.22,.019,.28),(-.34,.142,.016),(-.38,.154,.014)],.010,'钢丝')
    return b

def vehicle(style,paint,idx):
    if style in ('小轮踏板电动车','中置电池助力车'):
        return battery_cycle(paint,style)
    if style in ('城市低跨车','通勤菱形车','旅行车'):
        b=bike(paint,style=='城市低跨车',style=='城市低跨车')
        if style=='旅行车':
            for side in (-1,1):
                b.tube([(.439,side*.19,.962),(.51,side*.224,.945),(.54,side*.224,.905),(.49,side*.23,.870),(.445,side*.23,.869)],.014,'橡胶')
                b.ell((-.53,side*.113,.602),(.14,.058,.109),'帆布 · 褪橄榄')
        else:
            b.ell((.483,0,.774),(.044,.031,.029),'灯罩')
            b.ell((-.702,0,.712),(.016,.033,.021),'尾灯')
        return b
    b=scooter(paint,style=='尾箱踏板车')
    if style=='双人踏板车':
        shell(b,[(-.825,.684,.071,.022),(-.76,.695,.136,.039),(-.57,.695,.155,.036),(-.46,.672,.144,.030)],'鞍座')
        for sy in (-1,1):
            b.tube([(-.53,.143*sy,.611),(-.72,.153*sy,.650),(-.808,.123*sy,.667)],.013,'铝合金')
            b.beam((-.43,.158*sy,.375),(-.35,.215*sy,.365),.032,.020,'橡胶')
    elif style=='购物踏板车':
        basket(b,.54,.687,.16,.235)
    for sy in (-1,1):
        b.tube([(-.545,.076*sy,.26),(-.622,.128*sy,.482)],.016,'氧化钢板')
        coil=[]
        for k in range(39):
            t=k/38;a=math.tau*t*6
            coil.append((-.545-.077*t+.019*math.cos(a),sy*(.073+.054*t)+.019*math.sin(a),.27+.18*t))
        b.tube(coil,.0055,'铝合金',5)
        b.ell((.433,.112*sy,.690),(.022,.024,.021),'琥珀转向灯')
    return b

def build_shelters(cache,root):
    scene=bpy.context.scene
    mat('蓄电盒 · 石墨塑料','43463f',.62)
    if '琥珀转向灯' not in M:mat('琥珀转向灯','b67b43',.30)
    mat('帆布 · 褪橄榄','66664d',.88)
    for i,col in enumerate(('738e8c','8b4342','cec1a5','3c4e61','55524c','a78d83','4d695c','6a7584','ab784d','777054','483f4c')):
        mat('居民车漆 '+str(i),col,.37,.30)
    mat('车棚 · 老化垫圈','464941',.82)
    mat('车棚 · 钝锌螺帽','838178',.66,.54)
    garages=bpy.data.collections['04 中央钢构车棚']
    for idx,sign in enumerate((-1,1)):
        ob=next(o for o in garages.objects if ('南棚' if sign<0 else '北棚') in o.name and '14.5' in o.name)
        name='棚面 · '+('南' if sign<0 else '北')+'棚锌板'
        panel=mat(name,'989b94',.72,.28,cache/f'final-sheet-{idx}.jpg',cache/f'final-sheet-{idx}-n.jpg',cache/f'final-sheet-{idx}-r.jpg')
        me=ob.data
        me.materials.append(panel)
        uv=me.uv_layers.active
        center=2.95*sign
        count=0
        for poly in me.polygons:
            if me.materials[poly.material_index].name!='镀锌折板' or poly.normal.z<.39:continue
            coords=[me.vertices[v].co for v in poly.vertices]
            if max(v.y for v in coords)-min(v.y for v in coords)<3.59:continue
            poly.material_index=len(me.materials)-1
            for k,v in zip(poly.loop_indices,coords):
                uv.data[k].uv=((v.x+7.25)/14.5,.5-(v.y-center)*sign/3.6)
            count+=1
        assert count==364,(ob.name,count)
        bolts=Batch();pitch=14.5/91
        for i in range(1,91,3):
            x=-7.25+(i+.795)*pitch
            for offset in (-1.64,0,1.64):
                y=center+offset*sign;z=2.91-.101*offset+.041+.031
                bolts.tube([(x,y,z+.001),(x,y,z+.008)],.022,'车棚 · 老化垫圈',10)
                bolts.tube([(x,y,z+.008),(x,y,z+.022)],.012,'车棚 · 钝锌螺帽',6)
        obj=bolts.build(('南' if sign<0 else '北')+'棚 · 压板螺钉和垫圈',garages);obj.parent=root
    cycles=bpy.data.collections['05 自行车与电动车']
    old=sorted([o for o in cycles.objects if o.name.startswith(('自行车 ','电动车 '))],key=lambda o:(o.location.y>0,o.location.x))
    assert len(old)==23,len(old)
    pedal={1:'城市低跨车',5:'旅行车',10:'通勤菱形车',13:'通勤菱形车',17:'城市低跨车',21:'旅行车'}
    electric=['双人踏板车','中置电池助力车','小轮踏板电动车','尾箱踏板车','购物踏板车']
    rng=random.Random(5701);e=0
    for i,original in enumerate(old):
        name=pedal.get(i)
        if not name:
            name=electric[e%len(electric)];e+=1
        pos=original.location.copy();rot=original.rotation_euler.z
        bpy.data.objects.remove(original,do_unlink=True)
        color=(i*7+i//4)%11
        shaped=vehicle(name,'居民车漆 '+str(color),i)
        ob=shaped.build(('自行车' if i in pedal else '电动车')+f' {i+1:02d} · '+name,cycles)
        ob.parent=root;ob.rotation_euler.z=rot+rng.uniform(-.080,.080)
        size=rng.uniform(.965,1.036)
        ob.scale=(size*rng.uniform(.982,1.025),size,size)
        ob.location=pos
        ob.location.z=.159-min(v[2] for v in shaped.v)*size
        ob['车型']=name
