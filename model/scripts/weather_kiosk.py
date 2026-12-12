"""Replace the west gatehouse with a small demountable booth on its existing pavement."""
import math
import bpy
import bmesh
from mathutils import Vector
from courtyard_mesh import Batch, M, mat

CLAD = '岗亭 · 粉化灰绿钢板'
TRIM = '岗亭 · 斑驳铝框'
STONE = '岗亭 · 潮痕基座'
ROOF = '岗亭 · 防水卷材'
GLASS = '岗亭 · 积灰玻璃'
SEAL = '岗亭 · 旧胶条'
IN = '岗亭 · 旧米色内衬'
WHITE = '岗亭 · 泛黄纸张'
STEEL = '岗亭 · 拉手与铰链'
WOOD = '岗亭 · 棕色木纹台面'
GLOW = '岗亭 · 泛暖灯管'
BLUE = '岗亭 · 旧蓝文件夹'
RED = '岗亭 · 枣红保温壶'
PLATE = '岗亭 · 蓝底搪瓷牌'

def surfaces(cache):
    for name, key, value, metal in [(CLAD,'clad','69796d',.19), (TRIM,'metal','77786e',.61),
                                     (STONE,'concrete','88806f',0), (ROOF,'roof','79776d',0)]:
        mat(name,value,.72,metal,cache/f'kiosk-{key}.jpg',cache/f'kiosk-{key}-n.jpg',cache/f'kiosk-{key}-r.jpg')
    mat(SEAL,'343936',.80)
    mat(IN,'b6b3a0',.74)
    mat(WHITE,'dbd4b9',.84)
    mat(BLUE,'485768',.63)
    mat(RED,'803932',.43)
    mat(STEEL,'9f9a87',.38,.76)
    mat(WOOD,'745034',.72,0,cache/'wood.jpg' if (cache/'wood.jpg').exists() else cache/'kiosk-metal.jpg')
    mat(PLATE,'445862',.48,.1,cache/'kiosk-plate.jpg')
    lamp = mat(GLOW,'dcd0a8',.45).node_tree.nodes.get('Principled BSDF')
    lamp.inputs['Emission Color'].default_value=(1,.80,.54,1)
    lamp.inputs['Emission Strength'].default_value=1.45
    glass = mat(GLASS,'a9bdba',.17,0,rt=cache/'kiosk-glass-r.jpg')
    bs = glass.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Transmission Weight'].default_value=.96
    bs.inputs['IOR'].default_value=1.47
    bs.inputs['Alpha'].default_value=.33
    glass.surface_render_method='DITHERED'

class Facade:
    """Horizontal run, outside depth and height in metres. Outer normals point away from the booth."""
    def __init__(self,b,side):
        self.b=b
        self.side=side
    def point(self,u,d,z):
        if self.side=='front':return (d,u,z)
        if self.side=='door':return (-u,d,z)
        if self.side=='back':return (-d,-u,z)
        return (u,-d,z)
    def box(self,u,d,z,w,t,h,m):
        dims=(t,w,h) if self.side in ('front','back') else (w,t,h)
        self.b.box(self.point(u,d,z),dims,m)
    def window(self,left,right,d,sliding):
        w=right-left;mid=(left+right)*.5
        self.box(mid,d,1.038,w+.012,.111,.046,TRIM)
        self.box(mid,d+.017,1.022,w+.021,.142,.017,STEEL)
        self.box(mid,d+.083,1.003,w+.019,.010,.031,TRIM)
        for zz in (1.077,2.157):
            self.box(mid,d,zz,w,.094,.028,TRIM)
            for y in (-.025,.025):
                self.box(mid,d+y,zz+(.015 if zz<1.5 else -.015),w,.012,.012,SEAL)
        for u in (left+.015,right-.015):
            self.box(u,d,1.614,.030,.088,1.116,TRIM)
        intervals=[(left+.029,right-.029,0)]
        if sliding:
            offset=.461 if self.side=='front' else .044
            intervals=[(left+.029+offset,mid+.020+offset,.021),(mid-.020,right-.029,-.018)]
        for a,c,bias in intervals:
            y=d+bias
            for xx in (a+.014,c-.014):
                self.box(xx,y,1.617,.028,.036,1.046,TRIM)
                self.box(xx + (.016 if xx<c-.020 else -.016),y,1.617,.006,.018,.988,SEAL)
            for zz in (1.109,2.126):
                self.box((a+c)/2,y,zz,c-a-.054,.036,.029,TRIM)
            self.box((a+c)/2,y,1.618,c-a-.057,.004,.995,GLASS)
            if sliding:
                self.box(c-.017,y+.021,1.504,.013,.014,.096,SEAL)
                self.box(c-.017,y+.029,1.504,.011,.006,.073,STEEL)
        for zz in (1.159,2.079):
            for xx in (left+.014,right-.014):
                self.b.ell(self.point(xx,d+.045,zz),(.003,.003,.003),STEEL,8,4)

def shell():
    b=Batch()
    b.box((0,0,.059),(2.04,1.83,.182),STONE)
    b.box((0,0,.152),(1.84,1.603,.016),ROOF)
    for x in (-.868,.868):
        for y in (-.752,.752):
            b.box((x,y,1.195),(.084,.083,2.093),CLAD)
            b.box((x*1.041,y*1.050,1.194),(.019,.018,2.08),TRIM)
    for side,half,d in [('front',.71,.871),('alley',.826,.755),('door',.826,.755),('back',.71,.871)]:
        f=Facade(b,side)
        a=-half if side!='door' else -.005
        c=half;mid=(a+c)/2;w=c-a
        f.box(mid,d,.597,w,.064,.875,CLAD)
        f.box(mid,d+.033,.215,w,.019,.088,TRIM)
        f.box(mid,d-.037,.587,w,.012,.85,IN)
        for xx in [a+.011,c-.011,mid]:
            f.box(xx,d+.036,.604,.014,.011,.837,CLAD)
            for zz in (.285,.929):b.ell(f.point(xx,d+.044,zz),(.004,.004,.004),STEEL,8,5)
        f.box(0,d,2.202,2*half,.078,.078,CLAD)
        if side!='back':
            f.window(a,c,d,side!='door')
        else:
            f.box(0,d,1.601,w,.064,1.134,CLAD)
            f.box(0,d-.038,1.601,w,.014,1.134,IN)
            f.box(0,d+.032,1.88,.833,.024,.309,TRIM)
            for k in range(7):
                f.box(0,d+.046,1.758+k*.04,.791,.012,.019,SEAL)
                f.box(0,d+.056,1.773+k*.04,.80,.025,.009,TRIM)
    # Service plaque and pass-through sill face the lane.
    f=Facade(b,'front')
    f.box(0,.915,.706,.623,.014,.174,TRIM)
    b.face([f.point(u,.923,z) for u,z in [(-.305,.623),(.305,.623),(.305,.789),(-.305,.789)]],PLATE,[(0,0),(1,0),(1,1),(0,1)])
    for x in (-.287,.287):
        for z in (.642,.769):b.ell((.925,x,z),(.003,.005,.005),STEEL,8,5)
    f.box(-.38,.932,1.041,.664,.175,.022,TRIM)
    for y in (-.635,-.127):
        b.beam((.913,y,.919),(1.003,y,1.029),.016,.016,TRIM)
    # One hinged door on the paved side of the booth.
    f=Facade(b,'door')
    for xx in (-.802,-.029):f.box(xx,.754,1.161,.044,.090,2.013,TRIM)
    f.box(-.414,.757,.171,.78,.099,.022,STEEL)
    f.box(-.417,.756,.601,.721,.047,.836,CLAD)
    for xx in (-.753,-.077):f.box(xx,.755,1.568,.048,.051,1.134,CLAD)
    f.box(-.416,.754,2.119,.725,.056,.065,CLAD)
    f.box(-.416,.757,1.033,.722,.053,.052,CLAD)
    f.box(-.416,.753,1.574,.63,.004,1.03,GLASS)
    for xx in (-.728,-.104):f.box(xx,.765,1.572,.008,.012,1.033,SEAL)
    for zz in (.319,1.176,1.967):
        b.tube([(.776,.788,zz-.054),(.776,.788,zz+.054)],.012,STEEL,12)
    f.box(-.111,.782,.986,.063,.014,.143,TRIM)
    b.tube([(.109,.782,.987),(.109,.838,.987),(.124,.846,.987),(.223,.846,.987)],.011,STEEL,12)
    return b

def eaves():
    b=Batch()
    b.box((0,0,2.273),(2.011,1.746,.088),IN)
    b.box((0,0,2.324),(2.09,1.884,.033),TRIM)
    for j in range(3):
        x=(j-1)*.689
        b.box((x,0,2.344+j*.001),(.694,1.854,.013),ROOF)
        if j:b.box((x-.342,0,2.352+j*.001),(.016,1.851,.005),ROOF)
    for sign in (-1,1):
        b.box((0,sign*.934,2.308),(2.088,.021,.103),TRIM)
        b.box((0,sign*.933,2.255),(2.091,.029,.009),STEEL)
        b.box((sign*1.037,0,2.305),(.023,1.854,.098),TRIM)
        for j in range(7):
            x=-.925+.308*j
            b.ell((x,sign*.946,2.297),(.005,.003,.005),STEEL,8,4)
    # Turned gutter, hanger straps and two bends into the downpipe at the rear corner.
    b.box((-1.080,0,2.272),(.078,1.862,.009),TRIM)
    b.box((-1.117,0,2.304),(.008,1.862,.073),TRIM)
    for yy in (-.924,.924):b.box((-1.08,yy,2.304),(.072,.011,.072),TRIM)
    for yy in (-.827,-.381,.21,.813):
        b.tube([(-1.01,yy,2.305),(-1.059,yy,2.26),(-1.115,yy,2.26),(-1.125,yy,2.329)],.007,STEEL,7)
    b.tube([(-1.080,-.649,2.273),(-1.080,-.649,2.193),(-.982,-.649,2.09),(-.967,-.649,2.06),(-.967,-.649,.315),(-1.067,-.649,.196)],.033,TRIM,22)
    for zz in (.49,1.24,2.015):
        b.tube([(-.967,-.649,zz-.016),(-.967,-.649,zz+.016)],.037,STEEL,18)
        b.box((-.929,-.649,zz),(.047,.031,.024),STEEL)
    return b

def desk():
    b=Batch()
    b.box((.516,-.066,.947),(.562,1.237,.042),WOOD)
    for x in (.29,.733):
        for y in (-.634,.50):
            b.box((x,y,.541),(.042,.042,.767),TRIM)
    b.box((.513,-.474,.751),(.449,.355,.343),WOOD)
    for k in range(2):
        b.box((.281,-.474,.675+.156*k),(.016,.329,.141),WOOD)
        b.box((.268,-.474,.702+.156*k),(.016,.067,.012),STEEL)
    for x in (-.466,-.107):
        for y in (-.401,-.041):
            b.tube([(x,y,.16),(x,y,.604)],.016,TRIM,11)
    b.box((-.286,-.221,.609),(.416,.419,.032),WOOD)
    for yy in (-.40,-.042):b.tube([(-.474,yy,.608),(-.555,yy,1.123)],.014,TRIM,10)
    for z in (.967,1.068):b.box((-.536-(z-.967)*.14,-.219,z),(.021,.394,.080),WOOD)
    # A register, pen holder, thermos flask and a weathered desk fan.
    for j in range(3):
        b.box((.389+j*.008,.019-j*.014,.973+.012*j),(.266,.335,.012),BLUE if j!=1 else WHITE)
    b.box((.400,-.012,1.010),(.230,.288,.002),WHITE)
    b.tube([(.375,.011,1.015),(.423,.114,1.015)],.004,BLUE,7)
    b.tube([(.702,-.527,.968),(.702,-.527,.989),(.702,-.527,1.246),(.702,-.527,1.275)],[.058,.067,.065,.043],RED,24)
    b.tube([(.702,-.527,1.273),(.702,-.527,1.333)],.048,IN,20)
    b.tube([(.641,-.527,1.202),(.603,-.527,1.19),(.602,-.527,1.048),(.647,-.527,1.038)],.008,RED,11)
    b.tube([(.536,-.361,.967),(.536,-.361,1.072)],.038,IN,18)
    b.tube([(.503,-.361,1.05),(.476,-.361,1.051),(.476,-.361,1.006),(.503,-.361,1.01)],.005,IN,9)
    b.tube([(.554,.333,.968),(.554,.333,.994)],.089,CLAD,24)
    b.tube([(.554,.333,.987),(.554,.333,1.21)],.017,TRIM,16)
    b.tube([(.522,.333,1.232),(.615,.333,1.232)],.051,CLAD,20)
    for i in range(3):
        a=i*math.tau/3
        b.ell((.514,.333+.071*math.cos(a),1.232+.071*math.sin(a)),(.016,.055,.052),IN,12,6)
    def ring(r,x):return [(x,.333+r*math.cos(i*math.tau/40),1.232+r*math.sin(i*math.tau/40)) for i in range(41)]
    for rr in (.043,.083,.12,.151):b.tube(ring(rr,.482),.0024,STEEL,6)
    b.tube(ring(.151,.541),.0035,TRIM,6)
    for i in range(0,40,2):b.tube([ring(.018,.476)[i],ring(.15,.482)[i],ring(.151,.543)[i],ring(.034,.553)[i]],.0018,STEEL,5)
    b.tube([(.474,.333,1.232),(.525,.333,1.232)],.021,TRIM,16)
    b.box((-.048,-.085,2.197),(.772,.125,.056),TRIM)
    for y in (-.113,-.054):b.tube([(-.392,y,2.17),(.297,y,2.17)],.016,GLOW,14)
    b.box((-.818,.035,1.493),(.021,.659,.482),WOOD)
    for i in range(3):
        y=-.165+i*.20
        b.box((-.806,y,1.502+.011*i),(.004,.177,.271),WHITE)
        b.ell((-.803,y,1.62+i*.011),(.003,.006,.006),RED,8,5)
        for j in range(8):b.box((-.802,y,1.57+.011*i-j*.019),(.001,.122-.012*(j%3),.0028),TRIM)
    return b

def shape(batch,name,collection):
    ob=batch.build(name,collection)
    mesh=ob.data
    uv=mesh.uv_layers.active
    for face in mesh.polygons:
        label=mesh.materials[face.material_index].name
        if label not in (CLAD,STONE,TRIM,ROOF,GLASS):continue
        axis=max(range(3),key=lambda i:abs(face.normal[i]))
        for k in face.loop_indices:
            x,y,z=mesh.vertices[mesh.loops[k].vertex_index].co
            if axis==2:u,v=.5+x/2.12,.5+y/1.90
            else:
                s=y if axis==0 else x
                u=(s+.94)/1.88+.18*axis+.23*face.normal[axis]
                if label==STONE:v=max(.01,min(.99,z/.153))
                elif label==CLAD:v=max(.015,min(.985,(z-.16)/(.88 if face.center.z<1.02 else 2.065)))
                elif label==GLASS:v=max(.01,min(.99,(z-1.1)/1.02))
                else:u,v=s*.82+.15*axis,z*.82
            uv.data[k].uv=(u,v)
    bm=bmesh.new();bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000013)
    edges=[e for e in bm.edges if e.is_manifold and e.calc_face_angle(0)>.89 and e.calc_length()>.11 and all(mesh.materials[p.material_index].name in (CLAD,TRIM,STONE,WOOD,IN) for p in e.link_faces)]
    if edges:bmesh.ops.bevel(bm,geom=edges,offset=.00155,segments=2,affect='EDGES',clamp_overlap=True)
    bm.to_mesh(mesh);bm.free()
    return ob

def weather_kiosk(scene,cache):
    surfaces(cache)
    source=scene.objects['西侧入口 · 值班岗亭']
    collection=source.users_collection[0]
    source.location.y-=.30
    bpy.context.view_layer.update()
    tmp=shape(shell(),'岗亭 · 墙体及推拉窗',collection)
    source.data=tmp.data
    bpy.data.objects.remove(tmp,do_unlink=True)
    for batch,name in [(eaves(),'岗亭 · 檐沟及排水'),(desk(),'岗亭 · 值班台与灯具')]:
        part=shape(batch,name,collection);part.parent=source
    # Pull the roots just beyond the new foundation and its downpipe into the existing turf.
    actual=source.matrix_world.inverted()
    moved=0
    for obj in scene.objects:
        if not obj.name.startswith(('坡地细草 ','常绿灌木 ')):continue
        if (obj.matrix_world.translation-source.matrix_world.translation).length>2.85:continue
        pts=[actual@obj.matrix_world@Vector(c) for c in obj.bound_box]
        if min(p.y for p in pts)>.94 or max(p.y for p in pts)<-.94:continue
        x=max(p.x for p in pts)
        if x>=-1.102 and min(p.x for p in pts)<.80:
            move=source.matrix_world.to_3x3()@Vector((-1.114-x,0,0))
            if obj.parent:move=obj.parent.matrix_world.to_3x3().inverted()@move
            obj.location+=move;moved+=1
    lamp=bpy.data.lights.new('岗亭 · 值班灯','AREA')
    lamp.shape='RECTANGLE';lamp.size=.65;lamp.size_y=.095
    lamp.energy=22.0;lamp.color=(1,.846,.668)
    ob=bpy.data.objects.new('岗亭 · 值班照明',lamp)
    bpy.data.collections['展示相机与日光'].objects.link(ob)
    ob.location=source.matrix_world@Vector((-.048,-.085,2.135))
    bpy.context.view_layer.update()
    print('KIOSK',source.matrix_world.translation[:],'adjusted hedge and grass',moved,flush=True)
