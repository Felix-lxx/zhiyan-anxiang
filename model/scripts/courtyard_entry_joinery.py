"""Steel entrance joinery, glazing, hardware and dogleg stairs in the four residential blocks."""
import math
from courtyard_mesh import mat,M
from courtyard_fixture_repair import maps
def finishes(cache):
    for key,name,col,metal in [('entry-enamel','门扇 · 旧青灰烤漆','677973',.23),('entry-jamb','单元门 · 钢框','495750',.31),('entry-terrazzo','门厅 · 磨石踏步','888775',0),('entry-wall','门厅 · 石灰墙','aba994',0),('entry-dado','门厅 · 旧漆墙裙','758170',0)]:maps(cache,key,name,col,metal)
    mat('门厅 · 胶条','3c413c',.77);mat('门厅 · 铝压条','9a9a90',.39,.68)
    mat('单元门 · 旧不锈钢','92948c',.42,.78)
    mat('楼梯 · 黑铁栏杆','50534a',.69,.38)
    m=mat('门扇 · 旧清玻璃','e2ebe6',.13,0,rt=cache/'entry-glass-r.jpg')
    bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Transmission Weight'].default_value=.98;bs.inputs['IOR'].default_value=1.49
    for i in range(1,6):mat('单元搪瓷牌 '+str(i),'567575',.42,.18,cache/f'entry-number-{i}.jpg')
def hall(b,W,H):
    plaster='门厅 · 石灰墙';dado='门厅 · 旧漆墙裙';floor='门厅 · 磨石踏步';rail='楼梯 · 黑铁栏杆';steel='单元门 · 旧不锈钢'
    far=4.43;left=-W/2+.018;split=.06
    b.box((0,far/2,-.036),(W+.03,far,.073),floor)
    for s in (-1,1):
        b.box((s*(W/2+.028),far/2+.065,H/2+.15),(.052,far-.13,H+.30),plaster)
        b.box((s*(W/2-.001),far/2+.065,.513),(.012,far-.13,1.026),dado)
        b.box((s*(W/2-.010),far/2+.065,.055),(.014,far-.13,.110),floor)
    b.box((0,far,H/2+.15),(W+.11,.11,H+.30),plaster);b.box((0,far-.061,.515),(W,.014,1.03),dado)
    b.box((0,far/2+.067,H+.34),(W+.10,far,.10),plaster)
    b.box((0,3.88,.535),(W-.031,.99,1.07),floor)
    for k in range(7):
        y=1.36+k*.29;h=(k+1)*.153
        b.box(((left+split)/2,y+.145,h/2),(split-left,.29,h),floor)
        # The nose projects 13 mm and has two fine slip grooves.
        b.box(((left+split)/2,y+.005,h-.010),(split-left+.003,.037,.022),floor)
        for dd in (.026,.042):b.box(((left+split)/2,y+dd,h+.001),(split-left-.025,.004,.002),rail)
        r=W/2-.02;zy=1.07+.153*(7-k)
        b.box(((split+.05+r)/2,y+.145,zy-.074),(r-split-.05,.29,.148),floor)
        if k in (0,2,4,6):
            x=split-.045;b.tube([(x,y+.115,h),(x,y+.115,h+.835)],.012,rail,10)
    x=split-.045;b.tube([(x,1.36,.973),(x,1.49,1.00),(x,3.28,1.94),(x,3.48,1.95)],.024,rail,14)
    for k in range(9):
        y=1.47+k*.217;z=1.00+(y-1.49)*.525
        b.tube([(x,y,max(.153,(int((y-1.36)/.29)+1)*.153)),(x,y,z-.014)],.0069,rail,8)
    # Surface-mounted electrical conduit, a service cabinet and an oblong wall fixture.
    b.box((W/2-.026,2.28,1.44),(.046,.36,.49),'门扇 · 旧青灰烤漆')
    b.tube([(W/2-.026,2.28,1.69),(W/2-.026,2.28,2.32),(W/2-.026,3.88,2.32)],.009,steel)
    b.box((.08,far-.093,2.26),(.34,.071,.129),'单元门 · 钢框')
    b.box((.08,far-.136,2.26),(.296,.022,.086),'门厅 · 乳白罩')
