"""Read the saved model's textures and choose shallow, fully contained pavement failures."""
import bpy,json,tempfile
from pathlib import Path
from mathutils import Vector
import math,random
dst=Path(tempfile.gettempdir())/'zhiyan-amenities';dst.mkdir(exist_ok=True)
scene=bpy.context.scene
def extract(material,filename):
    nodes=bpy.data.materials[material].node_tree.nodes
    n=nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node
    (dst/filename).write_bytes(n.image.packed_file.data)
for m,f in [('沥青 · 补丁与裂纹','road-input.jpg'),('旧水泥方砖','walk-input.jpg'),('公告画面0','notice-input-0.jpg'),('公告画面1','notice-input-1.jpg'),('棚面 · 南棚锌板','roof-source.jpg')]:extract(m,f)
r=scene.objects['小区道路与消防车道']
faces=[[r.matrix_world@r.data.vertices[i].co for i in f.vertices] for f in r.data.polygons]
rng=random.Random(115);possible=[]
for i,poly in enumerate(faces):
    if len(poly)!=3:continue
    a,b,c=[v.xy for v in poly];weights=((b-c).length,(a-c).length,(a-b).length)
    p=(a*weights[0]+b*weights[1]+c*weights[2])/sum(weights)
    rad=abs((b-a).cross(c-a))/sum(weights)
    if rad>.40:possible.append((i,p,rad))
pits=[]
for xx,yy in [(-25,-25),(-11,9),(24,-37),(29,-13),(-26,26),(5,-8)]:
    opt=min(possible,key=lambda q:(q[1]-Vector((xx,yy))).length)
    i,p,radius=opt
    if any(math.dist(p,q['center'])<7 for q in pits):continue
    A=min(radius*.72,rng.uniform(.36,.66));B=A*rng.uniform(.43,.73);ang=rng.uniform(0,math.pi);outer=[]
    for j in range(23):
        t=j*math.tau/23;f=rng.uniform(.83,1.11);x=A*math.cos(t)*f;y=B*math.sin(t)*f
        outer.append((p.x+x*math.cos(ang)-y*math.sin(ang),p.y+x*math.sin(ang)+y*math.cos(ang)))
    pits.append(dict(face=i,center=p[:],outer=outer))
data=dict(road=[[v.xy[:] for v in f] for f in faces],pits=pits)
(dst/'road.json').write_text(json.dumps(data),'utf8')
print('PITS',[(p['face'],p['center']) for p in pits],flush=True)
# The dense strokes on the castings and vehicles are baked from this exact variant's palette.
palette={}
for obj in scene.objects:
    if obj.type!='MESH' or not obj.name.startswith(('电动车 ','自行车 ','楼边停放两轮车','室外消火栓','乒乓球台及金属网')):continue
    for m in obj.data.materials:
        if not m or m.name in ('镜片','灯罩','尾灯','牌照','琥珀转向灯','水泥路缘','路缘深','台边泛白','旧球网','帆布 · 褪橄榄'):continue
        col=[round(255*(1.055*t**(1/2.4)-.055) if t>.00313 else 255*12.92*t) for t in m.diffuse_color[:3]]
        kind={'消火栓红':'hydrant','橡胶':'tire','鞍座':'seat','蓄电盒 · 石墨塑料':'plastic'}.get(m.name,'paint')
        palette[m.name]=[m.name,[145,55,40] if m.name=='消火栓红' else col,kind]
for name,col in [('单元门 · 灰绿旧漆',[94,107,93]),('单元门 · 墨绿门框',[66,77,66])]:palette[name]=[name,col,'door']
(dst/'coatings.json').write_text(json.dumps(list(palette.values()),ensure_ascii=False),'utf8')
bs=scene.objects['中央圆角岛 18.5 × 11.5 m'].data.materials[0].node_tree.nodes.get('Principled BSDF')
for channel,tail in [('Base Color',''),('Normal','-n'),('Roughness','-r')]:
    node=bs.inputs[channel].links[0].from_node
    if channel=='Normal':node=node.inputs['Color'].links[0].from_node
    (dst/('island-floor'+tail+'.jpg')).write_bytes(node.image.packed_file.data)
