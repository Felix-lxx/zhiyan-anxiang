"""Two independent open entrances. Local -Y points towards the community street."""
from math import atan2, hypot, pi, radians

import bpy

from response_parts import MODEL, box, cylinder, finish, label, pivot, profile, rod


def guard_house(north):
    """Append the artist's original geometry, UVs, maps, worktable and wall clock."""
    names = ['西侧入口 · 值班岗亭', '岗亭 · 檐沟及排水', '岗亭 · 挂钟和交接班档案', '岗亭 · 值班台与灯具']
    source = MODEL / '小区场景_全区自由浏览_设施精修_岗亭玻璃与路面.blend'
    with bpy.data.libraries.load(str(source), link=False) as (src, assets):
        assert set(names) <= set(src.objects)
        assets.objects = names[:]
    body, _, _, desk = assets.objects
    for obj in assets.objects:
        bpy.context.collection.objects.link(obj)
    body.parent = None
    body.name = '门卫值班室'
    desk.name = '岗亭值班台'
    restore_fittings(body,desk)
    body.rotation_euler.z = -pi/2
    body.scale = (1.13,)*3
    body.location = (6.19, .51 if north else .67, .162)
    # The DX/WebGL viewer does not need a full scene transmission pre-pass for each window.
    glass = bpy.data.materials['岗亭 · 边缘积灰的透明窗玻璃']
    shader = glass.node_tree.nodes['Principled BSDF']
    shader.inputs['Transmission Weight'].default_value = 0.
    shader.inputs['Base Color'].default_value = (.22, .37, .37, 1.)
    shader.inputs['Alpha'].default_value = .22
    glass.surface_render_method = 'BLENDED'
    glass.use_transparency_overlap = False
    return (bpy.data.materials['岗亭 · 粉化灰绿钢板'], bpy.data.materials['岗亭 · 斑驳铝框'],
            bpy.data.materials['岗亭 · 潮痕基座'], bpy.data.materials['岗亭 · 防水卷材'])


def gate(north):
    paint, zinc, concrete, felt = guard_house(north)
    steel = finish('深青色烤漆方钢', (.039,.084,.080), .46,.42, coat=.15)
    accent = finish('旧铜色收口条', (.44,.29,.14), .54,.42)
    stone = finish('暖色陶板分缝', (.41,.317,.227), .06,.69)
    base = finish('水泥压边', (.30,.30,.256), 0,.83)
    rubber = finish('再生橡胶', (.019,.024,.023), .04,.84)
    board = finish('象牙白反射漆', (.84,.85,.79), .09,.36)
    porcelain = finish('门牌釉面字', (.97,.92,.74), .12,.31, light=.48)
    amber = finish('反光条橙黄', (.94,.47,.045), .09,.42)
    red = finish('道闸朱红', (.65,.065,.026), .08,.38)
    lamp = finish('门灯暖白漫射罩', (.95,.81,.53), .04,.30, light=.78)
    downlight = finish('檐底暖光灯管', (1.,.83,.54), .04,.27, light=2.1)
    lens = finish('识别相机镀膜镜头', (.013,.052,.076), .52,.13, coat=.5)
    plate = finish('墨绿门楣搪瓷', (.026,.096,.092) if north else (.108,.128,.116), .18,.37, coat=.25)
    # The 8.20 m clear aperture is a contract with the simulation's turning envelope.
    box('岗亭防潮台基', (2.51,2.76,.13), (6.19,.51 if north else .67,.065), concrete, .031)
    for side in (-1,1):
        x = side * 4.53
        box('机制混凝土台基', (.80,.97,.28), (x,0,.14), concrete,.035)
        box('挡车钢护角', (.76,.92,.098), (x,0,.302), steel,.012)
        box('门柱主骨', (.59,.65,5.04), (x,0,2.85), paint if north else base,.023)
        box('门柱勒脚', (.69,.81,.62), (x,0,.66), concrete,.023)
        box('门柱压边', (.72,.84,.064), (x,0,.995), zinc,.009)
        box('门柱承托', (.74,.87,.21), (x,0,5.15), steel,.023)
        box('门楣承口', (.86,1.00,.129), (x,0,5.245), zinc,.013)
        if not north:
            for n in range(9):
                box('南门暖灰石材挂板', (.625,.685,.431), (x,0,1.253+n*.447), stone if n%3 else concrete,.009)
        for face in (-1,1):
            turn = pi if face == 1 else 0
            for offset in (-.242,.242):
                box('金属护边', (.036,.038,3.98), (x+offset,face*.354,3.04), steel,.005)
            box('立柱嵌线', (.105,.035,2.65), (x,face*.354,2.384), zinc if north else accent,.006)
            box('灯具检修盒', (.334,.13,.83), (x,face*.399,4.324), steel,.021)
            box('门灯透罩', (.235,.084,.683), (x,face*.483,4.324), lamp,.02)
            for h in (4.067,4.58):
                box('门灯压圈', (.28,.085,.026), (x,face*.49,h), steel,.005)
            box('防撞警示牌', (.43,.018,.22), (x,face*.415,.685), rubber,.008)
            for offset in (-.134,0,.134):
                band = box('黄黑警示反光', (.066,.006,.177), (x+offset,face*.427,.685), amber,.002)
                band.rotation_euler.y = side*.42
            for offset in (-.127,.127):
                cylinder('门灯固定件', .016,.018,(x+offset,face*.469,4.68),zinc,'y',sides=8,bevel=False)
    box('过车横梁', (9.89,.68,.495), (0,0,5.506), steel,.034)
    box('檐口板', (10.21,1.115,.128), (0,0,5.79), paint if north else zinc,.02)
    box('门楣防水卷材', (10.14,1.084,.058), (0,0,5.87), felt,.016)
    for side in (-1,1):
        turn = pi if side == 1 else 0
        box('鹰嘴滴水檐', (10.264,.065,.101), (0,side*.563,5.833), zinc,.012)
        box('搪瓷门牌衬框', (4.09,.116,.522), (0,side*.379,5.515), accent,.018)
        box('门头搪瓷面板', (4.034,.049,.473), (0,side*.442,5.515), plate,.01)
        label('门头文字', '安巷社区  ·  北门' if north else '安巷社区  ·  南门',
              (0,side*.47,5.397), .345, porcelain, turn=turn)
        for end in (-1,1):
            for z in (5.39,5.482,5.574,5.666):
                box('侧向散热格条', (1.78,.063,.033), (end*3.147,side*.352,z), zinc if north else accent,.005)
            for h in (5.332,5.7):
                cylinder('门牌暗钉', .017,.016,(end*1.96,side*.467,h),zinc,'y',sides=10,bevel=False)
        box('门洞嵌入筒灯', (.8,.15,.017), (side*2.75,0,5.25), downlight,.004)
    # Separate, unobstructed pedestrian wicket beside the vehicle lane.
    box('人行通道铺装', (1.97,3.64,.052), (-5.93,0,.026), concrete,.013)
    for i in range(6):
        box('人行防滑带', (1.27,.166,.005), (-5.885,-1.38+i*.55,.054), board,.001)
    box('人行门副柱底座', (.4,.43,.26),(-6.79,0,.13),concrete,.019)
    box('人行门副柱', (.205,.2,2.59),(-6.79,0,1.49),steel,.013)
    box('人行门雨棚', (2.18,.98,.10),(-5.887,0,2.76),zinc,.017)
    box('人行雨棚灯带', (1.21,.084,.034),(-5.89,0,2.693),downlight,.006)
    for face in (-1,1):
        box('人行指示底牌', (1.63,.061,.274),(-5.89,face*.431,2.581),plate,.009)
        label('通道文字','人行通道',(-5.89,face*.466,2.51),.198,porcelain,turn=pi if face==1 else 0)
        for h in (.59,1.02):
            rod('人行护栏横杆',(-6.79,face*.1,h),(-6.79,face*1.405,h),.032,zinc)
        cylinder('人行护栏端柱',.048,1.022,(-6.79,face*1.405,.558),steel)
        cylinder('人行栏杆地脚',.094,.052,(-6.79,face*1.405,.078),zinc)
    # Camera, bracket, shade, IR array and status lamp are separate serviceable pieces.
    for side in (-1,1):
        x, y = side*4.437, side*1.274
        box('识别立柱法兰', (.331,.352,.075),(x,y,.0375),steel,.014)
        box('门禁识别箱', (.238,.19,1.036),(x,y,.582),paint,.02)
        box('识别信息屏', (.204,.021,.311),(x,y+side*.095,.86),rubber,.007)
        for i in range(3):
            box('通行信号条', (.128-i*.022,.011,.014),(x,y+side*.11,.91-i*.055),lamp,.002)
        cylinder('相机云台支柱',.054,.285,(x,y,1.234),zinc)
        head = pivot('入场相机转台' if side == 1 else '出场相机转台',(x,y,1.398))
        head.rotation_euler.z = (pi if side == 1 else 0) + radians(33)
        box('识别机外壳',(.263,.337,.191),(0,0,.049),board,.033,head)
        box('镜头面板',(.22,.031,.151),(0,-.168,.049),steel,.017,head)
        box('摄像机遮雨帽',(.281,.38,.025),(0,-.029,.155),zinc,.009,head)
        cylinder('镜头防护筒',.06,.067,(0,-.192,.049),rubber,'y',head)
        cylinder('车牌识别镜头',.047,.012,(0,-.227,.049),lens,'y',head)
        for pos in (-1,1):
            cylinder('红外补光器',.018,.014,(pos*.084,-.185,.05),red,'y',head,12)
    if north:
        barrier(steel, board, amber, red, zinc, lamp)
    else:
        accordion(steel, board, amber, red, zinc, rubber)
    calming(amber, rubber, board)


def barrier(steel, board, amber, red, zinc, lamp):
    x, y = 4.384, -1.14
    box('道闸基座',(.442,.455,.112),(x,y,.056),steel,.016)
    box('道闸驱动箱',(.333,.36,1.035),(x,y,.618),amber,.031)
    box('道闸检修门',(.268,.018,.76),(x,y-.181,.61),steel,.008)
    box('状态指示条',(.172,.018,.033),(x,y-.197,.79),lamp,.005)
    cylinder('道闸转轴',.106,.226,(x,y-.171,1.027),steel,'y')
    cylinder('道闸轴承盖',.071,.066,(x,y-.297,1.027),zinc,'y')
    beam = pivot('barrier-hinge',(x,y-.244,1.027))
    box('竖立道闸杆',(.119,.062,3.61),(0,0,1.756),board,.01,beam)
    for i in range(6):
        for side in (-1,1):
            box('道闸红色反射面',(.11,.006,.26),(0,side*.033,.361+i*.576),red,.002,beam)
    box('道闸软封头',(.127,.078,.104),(0,0,3.557),steel,.009,beam)


def accordion(steel, board, amber, red, zinc, rubber):
    # All frames fold *along X*, outboard of the portal. The pivots are at the wheel axes.
    y, pitch = -1.32, .202
    for i in range(6):
        x = 4.622 + i*pitch
        frame = pivot(f'fold-{i+1:02d}',(x,y,.106))
        box('收拢伸缩门框',(.068,.526,.073),(0,0,1.303),zinc,.014,frame)
        box('门框下拉杆',(.071,.51,.076),(0,0,.082),steel,.008,frame)
        for face in (-1,1):
            box('门框插接立柱',(.056,.066,1.232),(0,face*.217,.673),zinc,.011,frame)
            box('伸缩门警示环',(.06,.07,.086),(0,face*.217,1.102),amber,.006,frame)
            cylinder('收拢门滚轮',.092,.065,(0,face*.222,-.014),rubber,'y',frame,20)
            cylinder('滚轮轴端',.037,.071,(0,face*.23,-.014),zinc,'y',frame,12)
            if i == 5:
                continue
            for direction in (-1,1):
                brace = box('剪式活动杆',(.034,.024,hypot(pitch,.887)+.048),
                            (pitch/2,face*(.284+direction*.014),.627),steel,.006,frame)
                brace.rotation_euler.y = direction*atan2(pitch,.887)
            for offset, height in ((0,.1835),(pitch/2,.627),(0,1.0705)):
                cylinder('剪叉活动轴',.022,.084,(offset,face*.286,height),zinc,'y',frame,12)
    box('伸缩门机头',(.338,.671,1.452),(4.294,y,.818),steel,.046)
    box('机头防雨帽',(.366,.7,.094),(4.294,y,1.558),zinc,.022)
    for face in (-1,1):
        box('消防通道反光编号牌',(.258,.018,1.10),(4.294,y+face*.336,.841),red,.007)
        label('南门编号','消\n防\n通\n道',(4.294,y+face*.349,1.129),.212,board,
              turn=pi if face == 1 else 0)
        cylinder('机头驱动轮',.107,.098,(4.294,y+face*.247,.107),rubber,'y')


def calming(amber, rubber, board):
    # Below 55 mm and individually tagged for the lane-clearance check.
    for i in range(11):
        pos = (i-5)*.28
        hump = profile('减速带模块', .275, [(-4.257,.008),(-3.943,.008),(-3.955,.02),
                      (-4.037,.048),(-4.163,.048),(-4.245,.02)], amber if i%2 else rubber,.004,x=pos)
        hump['road_surface'] = True
    for side in (-1,1):
        for offset in range(3):
            strip = box('门口导流标线',(.09,.435,.003),
                        (side*(1.351-offset*.104),-1.309-.807*offset,.0107),board,.001)
            strip.rotation_euler.z = -side*.115
            strip['road_surface'] = True
        band = box('停车让行线', (1.212,.135,.003), (side*.732,-3.48,.0107),board,.001)
        band['road_surface'] = True

def restore_fittings(body,desk):
    """Restore the thin labels and three fan guard wires crushed in the touring export."""
    import bmesh
    import numpy as np
    bm=bmesh.new()
    bm.from_mesh(body.data)
    plaques=[f for f in bm.faces if '搪瓷牌' in body.material_slots[f.material_index].name]
    if plaques and any(not e.is_manifold for f in plaques for e in f.edges):
        bmesh.ops.solidify(bm,geom=plaques,thickness=.002)
        bm.to_mesh(body.data)
    bm.free()
    bm=bmesh.new()
    bm.from_mesh(desk.data)
    unseen=set(bm.verts)
    components=[]
    while unseen:
        stack=[min(unseen,key=lambda v:v.index)]
        vertices=set(stack)
        unseen.difference_update(vertices)
        while stack:
            v=stack.pop()
            for e in v.link_edges:
                step=e.other_vert(v)
                if step in unseen:
                    unseen.remove(step)
                    vertices.add(step)
                    stack.append(step)
        faces={f for v in vertices for f in v.link_faces}
        if any(f.calc_area()<1e-11 for f in faces):
            components.append(vertices)
    for vertices in components:
        pts=np.array([tuple(v.co) for v in sorted(vertices,key=lambda v:v.index)])
        bounds=pts.max(axis=0)-pts.min(axis=0)
        center=(pts.max(axis=0)+pts.min(axis=0))/2
        if bounds[0]<.002 and bounds[1]>.10:
            box('档案签压条',tuple(bounds),tuple(center),bpy.data.materials['岗亭 · 斑驳铝框'],.0003,desk)
        else:
            pts-=pts.mean(axis=0)
            axis=np.linalg.svd(pts,full_matrices=False)[2][0]
            delta=axis*(np.ptp(pts@axis)/2)
            rod('电扇护网钢丝',center-delta,center+delta,.00172,bpy.data.materials['岗亭 · 拉手与铰链'],desk)
        bmesh.ops.delete(bm,geom=list(vertices),context='VERTS')
    bm.to_mesh(desk.data)
    bm.free()
