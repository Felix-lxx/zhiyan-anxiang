"""Van livery, light optics and rolling stock using the project's fleet PBR library."""
from math import cos, pi, sin
from pathlib import Path
import os

import bpy

from response_parts import MODEL, box, cylinder, finish, pivot
from vehicle_surfaces import badge, corner_path, loft, path, wrap_letters


def fleet_finishes():
    names = ['白漆','胎肩','框','冲压钢圈','警蓝']
    with bpy.data.libraries.load(str(MODEL/'消防车/消防车.blend'),link=False) as (source,target):
        assert set(names) <= set(source.materials)
        target.materials=names[:]
    paint,tyre,trim,hub,signal=target.materials
    paint.name='双组分白色车漆'
    paint.node_tree.nodes.get('Principled BSDF', next(n for n in paint.node_tree.nodes
                              if n.type=='BSDF_PRINCIPLED')).inputs['Coat Weight'].default_value=.29
    tyre.name='硫化胎壁橡胶'
    trim.name='纹理防擦塑料'
    hub.name='轮毂冲压钢'
    signal.name='左警灯蓝色透罩'
    shader=next(n for n in signal.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Transmission Weight'].default_value=0.
    shader.inputs['Emission Color'].default_value=(.009,.098,.677,1.)
    shader.inputs['Emission Strength'].default_value=.27
    second=signal.copy()
    second.name='右警灯蓝色透罩'
    return paint,tyre,trim,hub,{-1:signal,1:second}


def lightbar(trim, rubber, alloy, white, bright, lenses):
    def shell(name,height,base,half,depth,radius,mat,x=0.,parent=None):
        outline=corner_path([(-half,-depth),(half,-depth),(half,depth),(-half,depth)],radius,7)
        rings=[]
        for t,offset in ((0.,.014),(.11,.004),(.23,0.),(.71,0.),(.92,.006),(1.,.015)):
            rings.append([(x+u*(1-offset/half),.162+v*(1-offset/depth),base+height*t) for u,v in outline])
        return loft(name,rings,mat,parent=parent,angle=.962)
    shell('警灯底座',.034,2.749,.736,.148,.121,rubber)
    shell('警灯基板',.024,2.78,.773,.163,.126,alloy)
    shell('警灯防水密封带',.012,2.799,.758,.156,.115,trim)
    shell('警灯压顶盖',.021,2.906,.761,.155,.122,bright)
    shell('警灯散热器',.117,2.801,.196,.151,.027,trim)
    for direction in (-1,1):
        for i in range(4):
            box('警灯扬声器格栅',(.32,.012,.009),(0,.162+direction*.154,2.826+.021*i),alloy,.003)
        for offset in (-.174,.174):
            cylinder('灯架固定螺丝',.01,.012,(offset,.162+direction*.154,2.862),bright,'y',sides=10)
    for side,prefix in ((-1,'左'),(1,'右')):
        shell(prefix+'警灯透罩',.102,2.808,.282,.149,.106,lenses[side],side*.476)
        for direction in (-1,1):
            # Six reflecting collimators behind separate narrow optical strips.
            for i in range(6):
                x=(.244+.073*i)*side
                y=.162+direction*.15
                box('警灯光室隔板',(.064,.011,.073),(x,y,2.858),trim,.005)
                box(prefix+'警灯透罩光室',(.059,.018,.063),(x,y+direction*.005,2.858),lenses[side],.008)
                for dz in (-.014,.014):
                    box(prefix+'警灯光导棱镜',(.044,.007,.009),(x,y+direction*.016,2.858+dz),lenses[side],.003)
        for x in (.218,.639):
            cylinder('灯壳不锈钢压钉',.013,.008,(x*side,.162,2.93),trim,sides=12)
    for i in (-1,1):
        box('车顶纵筋',(.042,2.086,.021),(i*.625,-1.238,2.754),white,.009)
    # Roof extract unit with perimeter gasket, cover and rear-facing exhaust slots.
    box('换气扇防水圈',(.832,.801,.038),(0,-1.453,2.76),rubber,.017)
    box('救护舱换气机组',(.812,.785,.104),(0,-1.453,2.81),alloy,.046)
    box('换气面罩',(.84,.784,.091),(0,-1.445,2.891),white,.042)
    for i in range(10):
        box('换气机百叶',(.59,.024,.008),(0,-1.709+.052*i,2.938),trim,.003)


def flank_details(side, red, navy, trim, rubber, alloy, white, glass, frosted, medical_mark):
    # Recessed side window and the milky translucent privacy panel are distinct materials.
    def project(y,z,d): return (side*(1.019+d),y,z)
    outline=[(-1.858,1.817),(-.213,1.817),(-.213,2.434),(-1.858,2.434)]
    path('后舱密封条',[project(y,z,.006) for y,z in corner_path(outline,.071)],.016,trim,closed=True)
    for index,cy in enumerate((-1.418,-.662)):
        ymin,ymax = cy-.375,cy+.375
        pane=[(ymin,1.859),(ymax,1.859),(ymax,2.382),(ymin,2.382)]
        badge('救护舱滑窗',pane,project,glass,start=-.039,depth=.028,radius=.036)
        lower=[(ymin+.011,1.862),(ymax-.011,1.862),(ymax-.011,2.093),(ymin+.011,2.093)]
        badge('救护舱磨砂隐私膜',lower,project,frosted,start=-.01,depth=.002,radius=.023)
        for h in (2.106,2.124):
            box('防窥膜渐隐带',(.004,.722,.006),project(cy,h,-.008),frosted,.001)
    box('推拉窗中梃',(.046,.049,.524),project(-1.038,2.123,-.014),rubber,.009)
    box('侧窗内拉锁',(.029,.094,.051),project(-1.003,2.183,-.014),alloy,.008)
    medical_mark((side*1.019,-2.174,2.109),.401,side,navy,white)
    medical_mark((side*1.018,.453,.825),.268,side,navy,white)
    # Graphics face the reader on either side. System fonts are converted to mesh for release.
    latin = Path(os.environ.get('BLENDER_LATIN_BOLD','C:/Windows/Fonts/arialbd.ttf'))
    han = Path(os.environ.get('BLENDER_CJK_BOLD','C:/Windows/Fonts/msyhbd.ttc'))
    assert latin.is_file() and han.is_file()
    def print_text(name,body,size,center,z,font,tint):
        wrap_letters(name,body,(0,0,0),size,tint,
                     lambda x,v:project(center+x*side,z+v,.0022),font=font)
    origin = -1.342 if side<0 else -1.203
    print_text('救护标识','120',.39,origin-side*.414,1.414,latin,red)
    print_text('救护标识','急 救',.324,origin+side*.332,1.426,han,red)
    print_text('车身文字','A M B U L A N C E',.131,origin,1.282,latin,navy)
    # Sliding side door on the passenger flank, continuous seam to the rocker and rear guide.
    if side > 0:
        pts=[(-.156,.657),(-.156,2.389),(-.197,2.465),(-1.887,2.465),(-1.932,2.428),
             (-1.932,.706),(-1.885,.706)]
        path('移门外接缝',[project(y,z,.001) for y,z in pts],.004,trim)
        box('移门水平滑轨内衬',(.021,.491,.046),project(-2.198,1.764,.005),trim,.009)
        box('移门水平滑轨压条',(.017,.47,.018),project(-2.198,1.776,.015),alloy,.006)
        box('移门锁槽',(.019,.259,.088),project(-.346,1.637,.007),rubber,.008)
        box('移门拉手',(.044,.196,.041),project(-.347,1.651,.023),trim,.014)
    else:
        box('医用气体舱检修门',(.021,.292,.217),project(-2.259,.816,.005),alloy,.01)
        box('检修门锁',(.019,.094,.024),project(-2.26,.882,.018),trim,.006)
        for i in range(4):
            box('气瓶舱散热槽',(.014,.197,.009),project(-2.26,.753+.023*i,.016),trim,.004)
    for i in range(4):
        box('车尾腰线反光块',(.007,.046,.084),project(-2.399+i*.073,1.135,.011),white,.002)
    for y in (-2.215,-.383):
        box('侧向爆闪灯外壳',(.036,.253,.111),project(y,2.634,-.008),trim,.016)
        box('侧向爆闪灯压条',(.029,.227,.094),project(y,2.634,.012),alloy,.009)


def wheel_details(axle,side,trim,alloy,rubber,bright):
    # Annular rolled sidewall ridges and dished hubcap; the tread pads rotate with the wheel.
    for radius,x in ((.338,.119),(.328,.122),(.262,.125),(.232,.119)):
        path('胎侧模压线',[(side*x,radius*cos(i*pi/24),radius*sin(i*pi/24))
                         for i in range(48)],.0027,rubber,closed=True,parent=axle,sides=5)
    for n in range(36):
        a=n*pi/18
        for hand in (-1,1):
            t=a+.025*hand
            verts=[]
            for da,r in ((-.041,.37),(.041,.37),(.041,.378),(-.041,.378)):
                verts.extend([(hand*x,r*cos(t+da+.033*i),r*sin(t+da+.033*i))
                             for i,x in enumerate((.06,.096))])
            from response_parts import part
            pad=part('胎肩节块',verts,[(0,1,3,2),(2,3,5,4),(4,5,7,6),(6,7,1,0),(0,2,4,6),(1,7,5,3)],
                     (0,0,0),rubber,parent=axle)
    rings=[]
    for radius,depth in ((.079,.143),(.082,.157),(.093,.154),(.124,.139),(.147,.131),
                         (.157,.127),(.157,.119),(.088,.121)):
        rings.append([(side*depth,radius*cos(i*pi/20),radius*sin(i*pi/20)) for i in range(40)])
    loft('冲压轮毂中心锥面',rings,alloy,loop=True,parent=axle)
    path('轮辋凸缘',[(side*.117,.217*cos(i*pi/24),.217*sin(i*pi/24)) for i in range(48)],
         .008,bright,closed=True,parent=axle,sides=7)
    cylinder('总成中心盖',.035,.012,(side*.167,0,0),alloy,'x',axle)
    cylinder('气门嘴',.007,.035,(side*.134,.201,0),rubber,'x',axle,10)
