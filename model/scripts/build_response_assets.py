"""Rebuild the three workbench assets in metres with Blender's glTF exporter."""

from math import pi, radians, sin, cos
from pathlib import Path
import os
import sys

import bpy


ROOT = Path(__file__).resolve().parents[1] / 'workbench-response'
ROOT.mkdir(exist_ok=True)


def finish(name, color, metal=0., roughness=.46, transmission=0., light=0.):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    surface = mat.node_tree.nodes['Principled BSDF']
    surface.inputs['Base Color'].default_value = (*color, 1)
    surface.inputs['Metallic'].default_value = metal
    surface.inputs['Roughness'].default_value = roughness
    surface.inputs['Transmission Weight'].default_value = transmission
    surface.inputs['Emission Color'].default_value = (*color, 1)
    surface.inputs['Emission Strength'].default_value = light
    return mat


def mesh_object(obj, name, material, radius=0.):
    obj.name = name
    obj.data.materials.append(material)
    if radius:
        fillet = obj.modifiers.new('manufactured edge radius', 'BEVEL')
        fillet.width, fillet.segments = radius, 3
        fillet.affect = 'EDGES'
        weighted = obj.modifiers.new('weighted face normals', 'WEIGHTED_NORMAL')
        weighted.keep_sharp = True
    return obj


def box(name, dims, position, material, radius=.018, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=position)
    obj = bpy.context.object
    obj.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.parent = parent
    return mesh_object(obj, name, material, radius)


def cylinder(name, radius, depth, position, material, axis='z', parent=None, sides=32):
    rotation = {'x': (0, pi/2, 0), 'y': (pi/2, 0, 0), 'z': (0, 0, 0)}[axis]
    bpy.ops.mesh.primitive_cylinder_add(vertices=sides, radius=radius, depth=depth, location=position, rotation=rotation)
    obj = bpy.context.object
    obj.parent = parent
    for face in obj.data.polygons:
        face.use_smooth = len(face.vertices) == 4
    return mesh_object(obj, name, material, min(radius * .12, .012))


def pivot(name, position):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = position
    return obj


def label(name, text, position, size, material, *, turn=0., parent=None):
    obj = bpy.data.objects.new(name, bpy.data.curves.new(name, 'FONT'))
    bpy.context.collection.objects.link(obj)
    font_path = Path(os.environ.get('BLENDER_CJK_FONT', 'C:/Windows/Fonts/simhei.ttf'))
    if not font_path.is_file():
        raise RuntimeError('Set BLENDER_CJK_FONT to a Chinese TrueType font.')
    obj.data.font = bpy.data.fonts.load(str(font_path), check_existing=True)
    obj.data.body, obj.data.size, obj.data.align_x = text, size, 'CENTER'
    obj.data.space_character = 1.1
    obj.location, obj.rotation_euler = position, (pi/2, 0, turn)
    obj.parent = parent
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    obj.data.materials.append(material)


def van_profile(name, width, outline, material, radius):
    verts = [(side * width/2, y, z) for side in (-1, 1) for y, z in outline]
    n = len(outline)
    faces = [tuple(reversed(range(n))), tuple(range(n, 2*n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return mesh_object(obj, name, material, radius)


def wheel_arch(panel, y, steel):
    tool = cylinder('wheel-arch profile', .45, 2.4, (0, y, .39), steel, 'x')
    for item in list(tool.modifiers):
        tool.modifiers.remove(item)
    cut = panel.modifiers.new('wheel-arch cut', 'BOOLEAN')
    cut.operation, cut.object = 'DIFFERENCE', tool
    bpy.context.view_layer.objects.active = panel
    bpy.ops.object.modifier_move_to_index(modifier=cut.name, index=0)
    bpy.ops.object.modifier_apply(modifier=cut.name)
    bpy.data.objects.remove(tool, do_unlink=True)


def ambulance():
    paint = finish('有光白色车漆', (.87,.9,.9), .12,.27)
    trim = finish('灰黑粉末涂层', (.034,.043,.046), .25,.58)
    rubber = finish('硫化轮胎与密封胶', (.014,.017,.016), 0,.87)
    alloy = finish('机加工铝合金', (.55,.59,.62), .83,.31)
    glass = finish('烟灰夹层玻璃', (.075,.17,.22), .25,.16,.38)
    surface = finish('救护舱抗菌内衬', (.64,.73,.71), .05,.53)
    red = finish('红色反光腰线', (.63,.045,.032), .18,.29)
    amber = finish('琥珀信号灯', (.98,.45,.07), .06,.27, light=.25)
    blue = finish('警示灯蓝透罩', (.025,.21,.81), .05,.22, light=.45)
    white = finish('LED 透罩', (.9,.94,.99), .05,.21, light=.22)
    box('底盘纵梁', (1.58,4.72,.2), (0,0,.45), trim, .055)
    base = van_profile('机盖、前轮拱与侧裙', 2.02, [(-.06,.55),(2.50,.55),(2.53,1.16),(2.40,1.28),(1.41,1.49),(-.06,1.49)], paint,.065)
    wheel_arch(base, 1.47, trim)
    box('前保险杠', (2.05,.17,.24), (0,2.47,.69), trim, .055)
    box('后保险杠及踏板', (2.04,.25,.13), (0,-2.48,.55), trim, .038)
    box('散热格栅', (1.11,.066,.27), (0,2.54,1.012), trim, .035)
    for n in range(4):
        box('横向格栅嵌条', (.92,.02,.016), (0,2.58,.925+n*.051), alloy, .004)
    van_profile('驾驶舱安全骨架', 1.93, [(-.06,1.43),(1.48,1.43),(.91,2.25),(-.06,2.25)], paint, .072)
    wind = box('风挡外侧密封', (1.76,.035,.79), (0,1.213,1.848), rubber, .04)
    wind.rotation_euler.x = radians(35)
    pane = box('前风挡', (1.68,.035,.72), (0,1.232,1.86), glass, .04)
    pane.rotation_euler.x = wind.rotation_euler.x
    box('救护舱地板', (1.48,2.42,.11), (0,-1.27,.69), surface)
    box('高顶围板', (2.06,2.53,.19), (0,-1.265,2.69), paint,.085)
    box('救护舱前隔板', (1.98,.12,1.86), (0,-.062,1.65), surface)
    for side, hand in ((-1,'left'),(1,'right')):
        rear_side = box('救护舱侧壁与后轮拱', (.12,2.46,2.06), (side*.97,-1.27,1.565), paint,.035)
        wheel_arch(rear_side, -1.58, trim)
        box('救护舱后轮包', (.27,.84,.26), (side*.826,-1.58,.813), surface,.044)
        box('侧窗密封', (.035,.82,.44), (side*1.035,-1.23,2.22), rubber,.036)
        box('隔热侧窗', (.038,.75,.37), (side*1.060,-1.23,2.22), glass,.036)
        box('车门玻璃', (.023,1.06,.52), (side*.971,.59,1.87), glass,.055)
        box('横向反光腰线', (.018,3.69,.16), (side*1.025,-.42,1.41), red,.009)
        box('后视镜支臂', (.16,.055,.054), (side*1.031,.98,1.85), trim)
        box('后视镜壳', (.12,.23,.25), (side*1.109,.96,1.86), trim,.045)
        box('镜面', (.094,.026,.17), (side*1.117,.834,1.86), alloy)
        box('主灯壳', (.48,.10,.21), (side*.746,2.47,1.103), trim,.035)
        box('日行灯与投影透镜', (.42,.055,.145), (side*.744,2.536,1.105), white,.033)
        cylinder('前照灯投影模组', .053,.027,(side*.81,2.572,1.104), alloy,'y')
        box('前转向灯', (.14,.054,.06), (side*.90,2.535,1.019), amber)
        box('纵向尾灯', (.13,.047,.43), (side*.99,-2.535,1.26), red,.021)
        label('救护标识', '120 急救', (side*1.042,-1.39,1.69), .20, red, turn=side*pi/2)
        rail_x = side*.30
        box('担架地板铝轨', (.045,1.94,.035), (rail_x,-1.35,.762), alloy,.004)
        box('担架装载导轨倒角', (.078,.26,.039), (rail_x,-2.26,.76), alloy,.009)
        hinge = pivot('door-'+hand, (side*.99,-2.50,.67))
        box('后门叶外板', (.965,.09,1.94), (-side*.488,-.007,.977), paint,.041,hinge)
        box('后门内衬', (.856,.028,1.82), (-side*.488,.048,.977), surface,.023,hinge)
        box('后门观察窗', (.63,.035,.39), (-side*.49,-.062,1.486), glass,.042,hinge)
        box('后门把手', (.19,.047,.053), (-side*.79,-.078,.74), trim,.013,hinge)
        box('门锁扣', (.031,.05,.09), (-side*.957,.06,.83), alloy,.008,hinge)
        for z in (.24,1.73):
            cylinder('外露门轴',.028,.12,(0,-.044,z),alloy,parent=hinge)
        for axis,y in (('front',1.47),('back',-1.58)):
            wheel = pivot(f'wheel-{axis}-{hand}', (side*.917,y,.381))
            cylinder('径向轮胎',.379,.246,(0,0,0),rubber,'x',wheel,48)
            cylinder('轮缘',.227,.026,(side*.124,0,0),alloy,'x',wheel)
            cylinder('轮毂端盖',.091,.031,(side*.145,0,0),trim,'x',wheel)
            for n in range(6):
                angle = n*pi/3
                cylinder('轮毂紧固件',.022,.022,(side*.163,cos(angle)*.13,sin(angle)*.13),alloy,'x',wheel,6)
    box('警灯底座', (1.36,.29,.061), (0,.17,2.786), trim,.021)
    for x in (-.48,-.19,.19,.48):
        box('警灯透罩', (.27,.26,.126), (x,.17,2.866), blue,.037)
    label('车头急救标识','急救', (0,2.504,1.304), .103,red,turn=pi)


def gate(north):
    paint = finish('灰绿喷涂钢板', (.22,.31,.28), .28,.56)
    steel = finish('深灰钢框', (.064,.107,.103), .56,.48)
    zinc = finish('压边镀锌钢', (.48,.55,.53), .66,.42)
    concrete = finish('微暖清水混凝土', (.47,.46,.41), .04,.77)
    seam = finish('雨淋接缝与基座风化', (.27,.29,.25), .03,.82)
    glass = finish('门卫室浅绿玻璃', (.13,.27,.24), .1,.21,.58)
    board = finish('门牌浅灰搪瓷', (.79,.84,.77), .14,.36)
    amber = finish('反光标条', (.89,.43,.063), .09,.42)
    lamp = finish('门灯暖白漫射罩', (.91,.78,.48), .04,.37, light=.4)
    for hand in (-1,1):
        x = hand * 4.50
        box('机制混凝土台基', (.76,.91,.27), (x,0,.135), concrete,.045)
        box('基座滴水与沉积边', (.74,.89,.037), (x,0,.265), seam,.008)
        box('门柱主骨', (.52,.52,5.13), (x,0,2.765), paint if north else concrete,.039)
        for side in (-1,1):
            box('金属接缝盖板', (.035,.061,4.93), (x+side*.194,-.267,2.77), steel,.006)
        box('门灯底托', (.29,.129,.42), (x,-.273,4.21), steel,.027)
        box('门灯透罩', (.20,.045,.29), (x,-.353,4.21), lamp,.018)
    box('过车横梁', (9.50,.42,.27), (0,0,5.38), steel,.039)
    box('薄檐滴水压边', (9.62,.61,.057), (0,0,5.54), zinc,.017)
    box('门头搪瓷面板', (3.6,.049,.35), (0,-.254,5.46), board,.014)
    label('门头文字', '安巷社区  北门' if north else '南门  消防通道', (0,-.284,5.382), .218,steel)
    if north:
        x = 5.60
        box('岗亭台基', (1.64,2.32,.23), (x,.54,.115), concrete,.037)
        box('岗亭背板', (1.45,.15,2.24), (x,1.47,1.30), paint,.027)
        for hand in (-1,1):
            box('岗亭侧壁', (.137,1.94,2.24), (x+hand*.66,.5,1.30), paint,.028)
        box('值班窗下墙脚', (1.45,.15,1.05), (x,-.45,.75), paint,.018)
        box('岗亭薄檐', (1.66,2.26,.115), (x,.53,2.49), steel,.027)
        box('窗槛泛水板', (1.20,.187,.066), (x,-.51,1.31), zinc,.011)
        box('值班窗玻璃', (1.18,.056,.99), (x,-.444,1.85), glass,.011)
        for offset in (-.61,0,.61):
            box('窗框立料', (.048,.083,1.04), (x+offset,-.483,1.85), steel,.005)
        box('岗亭顶窗框', (1.26,.084,.046), (x,-.483,2.36), steel,.004)
        box('值班铭牌', (.73,.024,.185), (x,-.537,1.085), board,.014)
        label('值班标识','门卫值班室',(x,-.556,1.033),.098,steel)
        box('道闸基座', (.30,.37,1.04), (4.45,-1.02,.52), paint,.049)
        box('竖立道闸杆', (.095,.072,2.56), (4.44,-1.02,2.21), board,.013)
        for z in (1.47,2.02,2.57,3.12):
            box('道闸橙色反射面', (.095,.008,.23), (4.44,-1.062,z), amber,.004)
    else:
        x = 4.54
        for n in range(5):
            station = -.21+n*.19
            box('收拢伸缩门框', (.385,.048,1.38), (x,station,.81), zinc,.013)
            for direction in (-1,1):
                brace = box('剪式活动杆', (.051,.052,1.06), (x,station,.77), steel,.007)
                brace.rotation_euler.y = direction*.30
            for side in (-1,1):
                cylinder('收拢门滚轮', .072,.054,(x+side*.145,station,.119),steel,'x',sides=16)
        box('消防通道反光编号牌', (.62,.042,.22), (x,-.31,1.47), amber,.008)
        label('南门编号','消防通道',(x,-.335,1.42),.109,steel)


def export(name, build):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.
    build()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / f'{name}.blend'), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(ROOT / f'{name}.glb'), export_format='GLB',
                             export_apply=True, export_yup=True, export_animations=False)


assets = {'ambulance': ambulance, 'gatenorth': lambda: gate(True), 'gatesouth': lambda: gate(False)}
requested = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
for name in requested or assets:
    export(name, assets[name])
