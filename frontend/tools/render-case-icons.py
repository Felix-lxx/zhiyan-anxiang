"""Blender 5.3 -b --factory-startup --python-exit-code 1 -P tools/render-case-icons.py -- patrol
Render transparent turntables for the existing 0.45 s GSAP animation. Metres, Z up.
Pass --preview to render only the hero pose or --audit to inspect the saved file.
The original patrol assembly is read in memory and is never saved over.
"""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument("kind", choices=("charging", "patrol", "kitchen"))
parser.add_argument("--preview", action="store_true")
parser.add_argument("--audit", action="store_true")
parser.add_argument("--out", type=Path, default=ROOT / "output" / "case-turntables")
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
kind = args.kind
folder = args.out.resolve() / kind
folder.mkdir(parents=True, exist_ok=True)
blend = folder / (kind + ".blend")
PI = math.pi


def point(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def selection_bounds(objects, camera):
    inverse = camera.matrix_world.inverted()
    verts = [inverse @ (o.matrix_world @ Vector(corner)) for o in objects for corner in o.bound_box]
    return [min(p[i] for p in verts) for i in range(3)], [max(p[i] for p in verts) for i in range(3)]


def position_camera(scene, camera, objects, angle, elevation, ortho=0):
    theta = math.radians(angle)
    height = math.radians(elevation)
    camera.location = Vector((math.sin(theta), -math.cos(theta), math.tan(height))) * 17
    point(camera, (0, 0, 0))
    bpy.context.view_layer.update()
    low, high = selection_bounds(objects, camera)
    vec = Vector(((high[0] + low[0])/2, (high[1] + low[1])/2, 0))
    camera.location += camera.rotation_euler.to_matrix() @ vec
    frame = max(high[0]-low[0], (high[1]-low[1]) * scene.render.resolution_x / scene.render.resolution_y)
    camera.data.ortho_scale = ortho or frame * 1.04
    bpy.context.view_layer.update()
    return frame


def build_patrol():
    name = "无人小区巡检火情通知车"
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / "model" / name / (name + ".blend")), load_ui=False, use_scripts=False)
    sc = bpy.context.scene
    sc.frame_set(1)
    sc.timeline_markers.clear()
    for item in sc.objects:
        if item.name == "影棚地台":
            item.hide_render = True
    sc.render.use_compositing = False
    sc.world = sc.world.copy()
    for node in sc.world.node_tree.nodes:
        if node.type == "BACKGROUND":
            node.inputs["Strength"].default_value = 1.22
    return [o for o in sc.objects if o.type == "MESH" and not o.hide_render
            and not any(c.name.startswith("90") for c in o.users_collection)]


def render():
    objects = build_patrol() if kind == "patrol" else build_studio()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 10
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.samples = 8 if args.preview else 16
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.adaptive_threshold = .045
    scene.render.film_transparent = True
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = 448, 294
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1.0
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.use_persistent_data = True
    scene.render.use_border = False
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = .25 if kind == 'patrol' else -.12
    camera = bpy.data.objects.new("Case icon | turntable", bpy.data.cameras.new("Turntable orthographic"))
    scene.collection.objects.link(camera)
    camera.data.type = "ORTHO"
    camera.data.clip_end = 200
    scene.camera = camera
    a, b, elevation = {
        "patrol": (219,181,18),
        "kitchen": (28,-11,22),
        "charging": (27,-13,17),
    }[kind]
    poses=[a+(b-a)*i/15 for i in range(16)]
    frame=max(position_camera(scene,camera,objects,angle,elevation) for angle in poses)
    for i, angle in enumerate(poses[:1] if args.preview else poses):
        position_camera(scene,camera,objects,angle,elevation,frame*1.016)
        if i==0 and not args.preview:
            bpy.context.preferences.filepaths.save_version = 0
            bpy.ops.file.pack_all()
            bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True, copy=True)
        scene.render.filepath = str(folder/("preview.png" if args.preview else f"{i:02}.png"))
        bpy.ops.render.render(write_still=True)
        print("Turntable",kind,i,"span",round(frame,3),flush=True)

def srgb(hex_color):
    values = [int(hex_color[i:i+2],16)/255 for i in (0,2,4)]
    return [(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4) for c in values]+[1]


def finish(name, color, metal=0, rough=.34, coat=.15, emit=0):
    material = bpy.data.materials.new(name)
    if not material.use_nodes:
        material.use_nodes = True
    bsdf = material.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = srgb(color)
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Coat Weight'].default_value = coat
    if emit:
        bsdf.inputs['Specular IOR Level'].default_value = .08
        bsdf.inputs['Emission Color'].default_value = srgb(color)
        bsdf.inputs['Emission Strength'].default_value = emit
    return material


def part(name, pos=(0,0,0), parent=None, yaw=0):
    obj = bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = pos
    obj.rotation_euler.z = math.radians(yaw)
    return obj


def mesh(parent,name,verts,faces,mat,pos=(0,0,0),radius=0,smooth=False):
    data=bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    data.update()
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    obj.parent=parent
    obj.location=pos
    data.materials.append(mat)
    if smooth or radius:
        for poly in data.polygons:
            poly.use_smooth=True
    if radius:
        bevel=obj.modifiers.new('Edge highlight','BEVEL')
        bevel.width=radius
        bevel.segments=5
        bevel.limit_method='ANGLE'
        bevel.angle_limit=.47
        bevel.harden_normals=True
        normal=obj.modifiers.new('Machined faces','WEIGHTED_NORMAL')
        normal.keep_sharp=True
    return obj


def box(p,name,pos,size,mat,r=.01,rot=(0,0,0)):
    x,y,z=(k/2 for k in size)
    corners=[(a,b,c) for c in (-z,z) for a,b in [(-x,-y),(x,-y),(x,y),(-x,y)]]
    faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    obj=mesh(p,name,corners,faces,mat,pos,min(r,min(x,y,z)*.94))
    obj.rotation_euler=rot
    return obj


def rings(p,name,pos,profile,mat,n=48,bevel=0,axis='Z',loop=False,smooth=True):
    # Closed turned profiles. Individual rings may be displaced for swept flames.
    vertices=[]
    for rad,level,*offset in profile:
        x,y=(offset or [0,0])
        for i in range(n):
            t=2*PI*i/n
            vertices.append((x+rad*math.cos(t),y+rad*math.sin(t),level))
    m=len(profile)
    faces=[]
    for j in range(m if loop else m-1):
        for i in range(n):
            a=(i+1)%n
            b=(j+1)%m
            faces.append((j*n+i,j*n+a,b*n+a,b*n+i))
    if not loop:
        faces += [tuple(reversed(range(n))),tuple(range((m-1)*n,m*n))]
    obj=mesh(p,name,vertices,faces,mat,pos,bevel,smooth)
    if axis=='X':obj.rotation_euler.y=PI/2
    if axis=='Y':obj.rotation_euler.x=PI/2
    return obj


def disk(p,name,pos,rad,h,mat,axis='Z',r=.008,n=48):
    return rings(p,name,pos,[(rad,-h/2),(rad,h/2)],mat,n,min(r,h*.4,rad*.25),axis)


def torus(p,name,pos,rad,tube,mat,axis='Z'):
    return rings(p,name,pos,[(rad+tube*math.cos(PI*t/8),tube*math.sin(PI*t/8)) for t in range(16)],
                 mat,56,0,axis,True)


def ball(p,name,pos,size,mat):
    phi=[-PI/2+PI*i/24 for i in range(1,24)]
    obj=rings(p,name,pos,[(math.cos(t),math.sin(t)) for t in phi],mat)
    obj.scale=size
    return obj


def pipe(p,name,points,rad,mat):
    data=bpy.data.curves.new(name,'CURVE')
    data.dimensions='3D'
    data.bevel_depth=rad
    data.bevel_resolution=4
    data.resolution_u=10
    data.use_fill_caps=True
    path=data.splines.new('BEZIER')
    path.bezier_points.add(len(points)-1)
    for node,v in zip(path.bezier_points,points):
        node.co=v
        node.handle_left_type=node.handle_right_type='AUTO'
    data.materials.append(mat)
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    obj.parent=p
    # A curve cap has duplicate vertices at the exact tube seam.
    seam=obj.modifiers.new('Seal terminal caps','WELD')
    seam.merge_threshold=.000001
    return obj


def studio_light(name,at,energy,width,color):
    light=bpy.data.lights.new(name,'AREA')
    light.energy=energy
    light.shape='DISK'
    light.size=width
    light.color=color
    obj=bpy.data.objects.new(name,light)
    bpy.context.collection.objects.link(obj)
    obj.location=at
    point(obj,(0,0,1))


def build_studio():
    global pine,teal,cream,rubber,metal,brass,red,slate,light,amber,oak
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.world=bpy.data.worlds.new('Warm white studio')
    if not sc.world.use_nodes:
        sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.9,.94,1,1)
    bg.inputs['Strength'].default_value=.42
    pine=finish('Deep eucalyptus enamel','123c35',.21,.34,.45)
    teal=finish('Verdigris enamel','16776c',.32,.28,.38)
    cream=finish('Ivory powder coat','f5e7cc',.12,.32,.26)
    rubber=finish('Rubber','182129',.03,.59,.03)
    metal=finish('Brushed steel','dae0dc',.86,.285,.13)
    brass=finish('Brushed brass','e5af5c',.76,.27,.2)
    red=finish('Vermilion enamel','d73318',.18,.23,.48)
    slate=finish('Graphite','283336',.42,.29,.21)
    light=finish('Milk glass','fff5c5',.08,.24,.13,1.1)
    amber=finish('Construction yellow','ffb333',.17,.35,.24)
    oak=finish('Honey oak','b6743f',0,.46,.09)
    studio_light('Silkbox | key',(-3.8,-4.3,6.8),630,4,(1,.89,.76))
    studio_light('Silkbox | skylight',(4,-1.8,4),325,3.7,(.72,.88,1))
    studio_light('Strip | warm rim',(2.5,2.6,6.45),400,3.8,(1,.94,.76))
    studio_light('Fill | lower fascia',(1,-5,1.2),105,3.5,(1,.93,.88))
    build_charging() if kind=='charging' else build_kitchen()
    bpy.context.view_layer.update()
    return [o for o in sc.objects if o.type in ('CURVE','MESH')]


def scooter(p,pos,yaw,paint):
    b=part("Electric scooter",pos,p,yaw)
    for y in [-.52,.52]:
        tire=part('Caster',(0,y,.235),b)
        torus(tire,'Road tyre',(0,0,0),.179,.056,rubber,'X')
        disk(tire,'Hub',(0,0,0),.136,.082,metal,'X')
        disk(tire,'Axle',(0,0,0),.073,.094,slate,'X')
        disk(tire,'Axle pin',(0,0,0),.035,.14,brass,'X')
        for s in [-1,1]:
            pipe(b,'Front fork',[(s*.075,y,.23),(s*.081,y+.052,.465),(0,y+.1,.542)],.026,metal)
        ball(b,'Wheel mudguard',(0,y,.487),(.13,.252,.064),paint)
    box(b,'Step-through board',(0,.042,.286),(.352,1.15,.12),slate,.055)
    box(b,'Battery seam',(0,.03,.357),(.318,.737,.029),metal)
    box(b,'Enamel fairing',(0,.391,.588),(.445,.678,.391),paint,.17)
    box(b,'Seat piping',(0,.346,.781),(.459,.727,.093),cream,.044)
    box(b,'Black seat',(0,.346,.83),(.46,.735,.141),rubber,.068)
    box(b,'Front skirt',(0,-.362,.62),(.414,.19,.69),paint,.087,(-.237,0,0))
    box(b,'Inset grille',(0,-.47,.65),(.128,.04,.323),slate,.019,(-.237,0,0))
    for k in range(4):
        box(b,'Cooling fin',(0,-.503+k*.009,.723-k*.044),(.098,.022,.015),metal)
    box(b,'Headstock',(0,-.236,.956),(.315,.25,.276),paint,.114)
    pipe(b,'Handlebar',[(-.331,-.24,1.032),(-.21,-.253,1.04),(0,-.292,1.04),(.21,-.253,1.04),(.331,-.24,1.032)],.026,metal)
    for s in [-1,1]:
        disk(b,'Grip',(s*.31,-.236,1.032),.041,.173,rubber,'X')
        pipe(b,'Mirror arm',[(s*.252,-.24,1.04),(s*.279,-.22,1.206),(s*.33,-.245,1.25)],.013,slate)
        ball(b,'Mirror',(s*.34,-.245,1.25),(.075,.041,.064),slate)
    disk(b,'Headlamp housing',(0,-.365,1.045),.163,.177,paint,'Y',.046)
    disk(b,'Headlamp rim',(0,-.458,1.045),.137,.044,metal,'Y')
    ball(b,'Headlamp',(0,-.483,1.045),(.11,.04,.11),light)


def build_charging():
    p=part("Shelter | street side")
    curb=finish('Warm cast concrete','c7bb9e',.04,.56,.04)
    box(p,'Footing',(0,0,.062),(4.62,2.48,.145),curb,.061)
    box(p,'Slab',(0,0,.164),(4.59,2.46,.089),cream,.041)
    box(p,'Paving',(0,.01,.214),(4.385,2.24,.036),slate,.015)
    for x in (-1.83,-.62,.64):
        box(p,'Reflective parking boundary',(x,0,.236),(.047,2.063,.009),amber)
    for x in (-2,2):
        box(p,'Column shoe',(x,.82,.35),(.305,.335,.316),pine,.06)
        box(p,'Steel post',(x,.82,1.287),(.161,.182,2.13),teal,.022)
        box(p,'Gusset',(x,.223,2.055),(.095,1.228,.092),pine,.023,(-.48,0,0))
        box(p,'Rafter',(x,.004,2.292),(.124,1.965,.123),pine,.041)
    box(p,'Rear safety panel',(0,.902,1.26),(3.955,.076,1.92),cream,.027)
    box(p,'Charger rail',(0,.841,1.405),(3.948,.084,.344),teal,.032)
    for x in (-1.2,.064):
        box(p,'Charger socket',(x,.75,1.398),(.324,.166,.248),slate,.044)
        box(p,'Socket indicator',(x,.655,1.437),(.202,.034,.038),light)
    # Rolled fascia with one large lightning flash, readable at 70 CSS px.
    box(p,'Underside',(0,.05,2.371),(4.614,2.12,.21),pine,.089)
    box(p,'Brass edge',(0,.05,2.458),(4.654,2.147,.083),brass,.039)
    box(p,'Crown',(0,.05,2.619),(4.75,2.22,.338),teal,.157)
    box(p,'Skylight',(0,.08,2.778),(4.143,1.593,.073),finish('Matte roof panel','20443c',.06,.51,.02),.033)
    for k in range(9):
        box(p,'Roof rib',(-1.906+.476*k,.088,2.819),(.019,1.435,.011),teal)
    box(p,'Strip light',(0,-.87,2.26),(3.9,.084,.057),light,.024)
    disk(p,'Sign rim',(0,-1.095,2.55),.427,.129,brass,'Y',.037)
    disk(p,'Sign face',(0,-1.163,2.55),.376,.06,pine,'Y')
    bolt=[(.035,.314),(-.216,-.023),(-.036,-.023),(-.108,-.327),(.225,.054),(.04,.054),(.144,.314)]
    verts=[(x,y,z) for y in [-.041,.041] for x,z in bolt]
    faces=[tuple(range(7)),tuple(reversed(range(7,14)))]
    faces.extend(((i+1)%7,i,i+7,(i+1)%7+7) for i in range(7))
    mesh(p,'Lightning emblem',verts,faces,amber,(0,-1.21,2.55),.012)
    charger=part('Charging post',(1.354,-.16,.239),p)
    box(charger,'Plinth',(0,0,.075),(.707,.573,.15),pine,.042)
    box(charger,'Powder coat',(0,0,.76),(.576,.444,1.472),amber,.115)
    box(charger,'Display bezel',(0,-.203,1.098),(.462,.071,.464),slate,.034)
    box(charger,'Display',(0,-.247,1.132),(.319,.024,.191),teal)
    box(charger,'Indicator',(0,-.254,.941),(.205,.018,.032),light)
    disk(charger,'Port',(0,-.221,.647),.119,.097,pine,'Y')
    pipe(charger,'Charging lead',[(.216,.035,1.33),(.515,.02,1.23),(.538,-.045,.66),(.443,-.154,.255),(.20,-.281,.223),(0,-.32,.34),(0,-.32,.655)],.049,rubber)
    box(charger,'Handle',(.004,-.306,.647),(.137,.137,.27),slate,.046)
    scooter(p,(-1.144,-.197,.247),-29,red)
    scooter(p,(.054,-.149,.247),-30,cream)


def build_kitchen():
    p=part("Kitchen | double burner")
    box(p,'Dark plinth',(0,0,.092),(3.664,1.62,.173),pine,.075)
    box(p,'Ivory range',(0,0,.315),(3.775,1.742,.515),cream,.184)
    box(p,'Brass pinstripe',(0,0,.557),(3.815,1.773,.057),brass,.025)
    box(p,'Enamel hob',(0,0,.657),(3.85,1.81,.165),pine,.08)
    box(p,'Dial surround',(0,-.879,.319),(3.08,.055,.356),teal,.026)
    for x in (-.877,.877):
        h=part("Burner",(x,0,.742),p)
        disk(h,'Tray',(0,0,.025),.706,.05,metal,r=.019)
        disk(h,'Porcelain',(0,0,.056),.628,.067,slate,r=.022)
        torus(h,'Burner rim',(0,0,.102),.456,.041,brass)
        for j in range(6):
            support=part('Trivet',parent=h,yaw=j*60)
            box(support,'Cast iron foot',(.475,0,.123),(.383,.092,.156),rubber,.023)
        disk(h,'Dial brass rim',(0,-.924,-.422),.157,.08,brass,'Y',.019)
        disk(h,'Knob',(0,-.977,-.422),.116,.123,slate,'Y',.027)
        box(h,'Dial mark',(0,-1.041,-.366),(.024,.018,.077),cream,.007)
    for i in range(6):
        box(p,'Vent',(-.331+.13*i,-.91,.323),(.062,.017,.157),pine,.008)
    # Enamelled Dutch oven. Turn the rolled lip, matching lid and a brass knob.
    pot=part('Dutch oven',(-.883,.06,.944),p,-8)
    rings(pot,'Casserole',(0,0,0),[(.512,0),(.597,.021),(.646,.07),(.685,.15),(.695,.231),(.701,.566),(.697,.614),(.68,.647)],red,64,.012)
    torus(pot,'Polished edge',(0,0,.619),.695,.021,brass)
    rings(pot,'Lid',(0,0,0),[(.729,.646),(.746,.667),(.719,.691),(.569,.77),(.292,.815),(.153,.83)],red,64,.012)
    for rad,z in ((.585,.77),(.474,.797),(.34,.818)):
        torus(pot,'Pressed lid profile',(0,0,z),rad,.011,red)
    rings(pot,'Knob',(0,0,.821),[(.092,0),(.073,.063),(.148,.093),(.161,.122),(.147,.158)],brass,48,.009)
    for s in (-1,1):
        pipe(pot,'Handle',[(s*.624,-.209,.479),(s*.824,-.199,.521),(s*.877,0,.532),(s*.824,.199,.521),(s*.624,.209,.479)],.054,red)
    pan=part('Skillet',(.842,-.002,.944),p,13)
    rings(pan,'Cast iron pan',(0,0,0),[(.475,0),(.535,.037),(.647,.137),(.731,.274),(.755,.347),(.747,.372),(.705,.377),(.676,.345),(.64,.27),(.529,.135),(.403,.09)],slate,72,.008)
    torus(pan,'Polished rim',(0,0,.359),.737,.018,metal)
    box(pan,'Tang',(.774,0,.289),(.49,.147,.105),metal,.04,(0,-.236,0))
    box(pan,'Grip',(1.205,0,.398),(.705,.217,.165),rubber,.076,(0,-.247,0))
    disk(pan,'Rivet',(1.406,0,.531),.045,.011,brass)
    # Nested, swept solid tongues are legible in silhouette and at oblique angles.
    outer=finish('Flame | vermilion','ff5807',0,.54,0,.36)
    gold=finish('Flame | amber','ffac0e',0,.55,0,.65)
    core=finish('Flame | core','ffea94',0,.55,0,1.27)
    def flame(name,pos,height,width,sway,material):
        profile=[(.45,.0,0),(.81,.09,-.15),(1,.255,-.05),(.81,.469,.2),(.536,.61,.42),(.223,.763,.29),(.093,.899,.069),(.008,1,-.27)]
        tongue=rings(pan,name,pos,[(width*r,height*z,x*sway,0) for r,z,x in profile],material,20)
        tongue.scale.y=.78
        sub=tongue.modifiers.new('Continuity','SUBSURF')
        sub.levels=sub.render_levels=2
    flame('Outer',(0,.015,.203),1.703,.49,.49,outer)
    flame('Left lick',(-.339,-.049,.214),1.067,.244,.33,outer)
    flame('Right lick',(.349,.038,.231),1.257,.296,-.451,outer)
    flame('Inner front',(.028,-.272,.244),1.216,.39,-.371,gold)
    flame('Inner right',(.309,-.195,.235),.845,.249,.24,gold)
    flame('Core',(.064,-.472,.263),.76,.254,.328,core)
    bulb=bpy.data.lights.new("Reflected flame",'POINT')
    bulb.energy=14
    bulb.color=(1,.247,.026)
    bulb.shadow_soft_size=.52
    source=bpy.data.objects.new('Skillet glow',bulb)
    bpy.context.collection.objects.link(source)
    source.location=(.629,-.49,1.47)


def audit():
    """Re-open a copy independently. Source assets may contain open decals and shells."""
    import bmesh
    bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    scene.frame_set(1)
    deps=bpy.context.evaluated_depsgraph_get()
    report=dict(blender=bpy.app.version_string,units='m',model=kind,meshes=0,triangles=0,
        open_surfaces=[],degenerate=[],no_uv=[],missing_textures=[],no_materials=[],no_geometry=[],
        frames=[f'{i:02}.png' for i in range(16)])
    for obj in scene.objects:
        if obj.hide_render or obj.type not in {'MESH','CURVE'}:continue
        evaluated=obj.evaluated_get(deps)
        data=evaluated.to_mesh()
        try:
            data.calc_loop_triangles()
            report['meshes']+=1
            report['triangles']+=len(data.loop_triangles)
            if not data.materials:report['no_materials'].append(obj.name)
            if not data.uv_layers:report['no_uv'].append(obj.name)
            if not data.loop_triangles:report['no_geometry'].append(obj.name)
            grid=bmesh.new()
            grid.from_mesh(data)
            openings=sum(not edge.is_manifold for edge in grid.edges)
            volume=grid.calc_volume(signed=True)
            if openings or volume<=0:report['open_surfaces'].append([obj.name,openings,round(volume,10)])
            tiny=sum(face.calc_area()<1e-13 for face in grid.faces)
            if tiny:report['degenerate'].append([obj.name,tiny])
            grid.free()
        finally:
            evaluated.to_mesh_clear()
    for image in bpy.data.images:
        if image.source=='FILE' and not image.packed_file and not Path(bpy.path.abspath(image.filepath)).is_file():
            report['missing_textures'].append(image.name)
    if kind=='patrol':
        report['decals']=[entry for entry in report['open_surfaces']
                          if entry[1]==4 and entry[2]==0 and any(key in entry[0] for key in ('车标','车号','编号','铭牌','胎字'))]
        report['open_surfaces']=[entry for entry in report['open_surfaces'] if entry not in report['decals']]
    report['projection']=scene.camera.data.type
    report['materials']='project patrol materials and decals' if kind=='patrol' else 'solid enamel, metal and lamp materials; UV mapping is unused'
    report['bounds']=selection_bounds([o for o in scene.objects if o.type=='MESH' and not o.hide_render], scene.camera)
    (folder/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print('AUDIT',kind,{k:len(v) if isinstance(v,list) else v for k,v in report.items()})
    if report['missing_textures'] or report['no_geometry'] or report['no_materials'] or not report['triangles']:
        raise RuntimeError('See '+str(folder/'audit.json'))
    if report['open_surfaces'] or report['degenerate']:
        raise RuntimeError('Check surface topology in '+str(folder/'audit.json'))
    if not all((folder/f).is_file() for f in report['frames']):
        raise RuntimeError('Incomplete frame set')


if __name__ == "__main__":
    if args.audit:
        audit()
    else:
        render()
