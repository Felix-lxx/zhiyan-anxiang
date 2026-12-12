# Front corner stampings fit around the optical units and give the nose its red wraparound.
for s,sd in sides:
    yz=[(.385,.743),(.399,.823),(.431,.982),(.463,1.034),(.609,1.048),(.753,1.013),(.807,.961),(.807,.747),(.746,.697),(.508,.697)]
    g=Mesh()
    front_ring=[(-1.750+(abs(y)-.60)*.018,s*y,z) for y,z in yz]
    rear_ring=[(-1.647,s*(y+.014),z+.021) for y,z in yz]
    g.loft([front_ring,rear_ring],red);g.finish(sd+'前脸包角 ｜ 灯窝连接翼板',front,bev=.007)
    # Separate black lower intake sits below each headlamp, in the red corner.
    face=[(.505,.795),(.745,.822),(.763,.804),(.753,.776),(.515,.750),(.496,.763)]
    end_plate(sd+'车首下格栅凹槽',[(s*y,z) for y,z in face],-1.752,-.004,void,front,bev=.004)
    g=Mesh()
    for j in range(7):
        y=.526+j*.032;z=.775+(y-.505)*.12
        g.rod((-1.758,s*y,z-.008),(-1.758,s*(y+.006),z+.013),.0018,iron,8)
    g.finish(sd+'下格栅分格',front)
    # Sloped access plates are mapped onto the actual chamfer, including seating hardware.
    n=V((0,s*.207,.163)).normalized()
    def shoulder(x,t,h=0):
        return V((x,s*(.833-.163*t),1.263+.207*t))+n*h
    for j,(x0,x1,t0,t1) in enumerate([(.506,.917,.19,.72),(-.414,-.238,.43,.75)]):
        pts=cham_rect(x0,t0,x1,t1,.016)
        shape(sd+'肩部盖板密封 '+str(j+1),[shoulder(x,t,.0008) for x,t in pts],n*.003,seal,hull,bev=.001)
        pts=cham_rect(x0+.005,t0+.018,x1-.005,t1-.018,.014)
        shape(sd+'肩部嵌装盖 '+str(j+1),[shoulder(x,t,.0039) for x,t in pts],n*.0035,deck,hull,bev=.001)
        g=Mesh()
        for x in (x0+.021,x1-.021):
            for t in (t0+.080,t1-.080):g.bolt(shoulder(x,t,.0076),n,.006)
        g.finish(sd+'肩盖压紧螺钉 '+str(j+1),hull)
    g=Mesh()
    for x in (-.42,-.095,.207,.474,.955):
        for t in (.09,.91):g.bolt(shoulder(x,t,.0008),n,.007,iron)
    g.finish(sd+'折面肩线铆钉',hull)
    # Angled line separates the nose access panel from the central compartment.
    g=Mesh();g.sweep([(-.804,s*.835,1.208),(-.783,s*.835,1.181),(-.58,s*.835,.893)],.003,seal,.008,8)
    g.finish(sd+'前翼板装配拼缝',hull)
    g=Mesh()
    for j in range(13):
        x=-.78+(j%5)*.017;z=1.168-(j//5)*.021
        g.rod((x,s*.835,z),(x+.008,s*.836,z+.005),.0019,dark,8)
    g.finish(sd+'机翼侧板散热冲孔',hull)
# A low bonnet intake with rolled front edge and louvred interior.
x=-1.482;z=roof_z(x)+.034;g=Mesh()
g.loft([[(x,-.206,z),(x,.206,z),(x,.206,z+.050),(x,-.206,z+.050)],
        [(x+.120,-.173,z+.036),(x+.120,.173,z+.036),(x+.120,.173,z+.077),(x+.120,-.173,z+.077)]],deck)
g.box((x-.002,0,z+.022),(.008,.361,.031),void)
for j in range(26):
    y=-.17+j*.0134;g.rod((x-.008,y,z+.010),(x-.008,y+.005,z+.034),.0018,rail,8)
g.finish('机盖前缘 ｜ 冲压进风口',hull,bev=.003)
# Central roof work lamp, fixed to a real bracket directly above the front slope.
g=Mesh();x=-.66;z=roof_z(x)+.067
for s,sd in sides:
    g.box((x+.027,s*.128,z-.041),(.074,.026,.060),rail)
g.box((x,0,z),(.071,.304,.076),rail)
g.box((x-.039,0,z),(.009,.280,.056),void)
for j in range(14):
    for k in (-1,1):
        p=(x-.044,-.127+j*.0195,z+k*.0125)
        g.spin(p,(-1,0,0),[(0,.0086),(.0015,.0085),(.0025,.0058)],reflect,12)
        g.spin((p[0]-.0025,p[1],p[2]),(-1,0,0),[(0,.0036),(.001,.0034)],white,10)
g.finish('车顶 ｜ 双排工作灯与固定脚',equip,bev=.002)
# Back panel skirts and bumper brackets tie into the rear cross member.
g=Mesh()
g.loft([[(1.523,-.595,.515),(1.523,.595,.515),(1.523,.595,.875),(1.523,-.595,.875)],
        [(1.68,-.605,.620),(1.68,.605,.620),(1.68,.605,.849),(1.68,-.605,.849)]],dark)
for s,sd in sides:
    g.box((1.692,s*.394,.592),(.238,.078,.082),dark)
    g.bolt((1.809,s*.394,.592),(1,0,0),.017)
g.finish('车尾下围板与保险杠连接座',rear,bev=.010)
g=Mesh();g.box((1.695,0,1.272),(.030,.260,.039),void)
g.box((1.715,0,1.272),(.013,.229,.021),signal)
for j in range(15):
    g.box((1.722,-.104+j*.0148,1.273),(.003,.005,.013),lightred)
g.finish('车尾高位红色提示灯',rear,bev=.004)
decal('尾门车组编号',[(1.745,.164,.886),(1.745,.522,.886),(1.745,.522,.981),(1.745,.164,.981)],'车组编号',rear,hatch)
# Recessed perimeter behind the hatch, matching the depth of the inside connectors.
g=Mesh();outer=cham_rect(-.563,.807,.563,1.254,.027)
end_ring(g,outer,shrink(outer,.966),1.687,.039,seal)
g.finish('后门止口与周圈压缩胶条',rear,bev=.002)
# Additional cast details on optical head, central sun hood and inspection lamp.
g=Mesh()
for s,sd in sides:
    g.prism([(px-.192,s*.109,2.171),(px-.047,s*.109,2.171),(px-.047,s*.109,2.152),(px-.157,s*.109,2.158)],(0,s*.010,0),rail)
    for z in (1.975,2.104):
        g.bolt((px+.004,s*.132,z),(0,s,0),.0068)
g.finish('主摄遮光眉侧裙与固定钉',equip,tilt,bev=.0018)
g=Mesh()
for s,sd in sides:
    g.spin((sx,s*.094,sz+.178),(0,s,0),[(0,.021),(.005,.020)],rail,20)
    g.spin((sx,s*.101,sz+.178),(0,s,0),[(0,.011),(.003,.010)],yellow,6,False)
for j in range(4):
    h=.041+j*.014;start=center+axis*h
    g.spin(start,axis,[(0,.068+j*.0011),(.003,.069+j*.0011)],dark,48)
g.finish('照明器 ｜ 散热筋与检修旋钮',equip,spot)


# Keep very thin lens ribs and lock tabs from collapsing when their machining bevel is evaluated.
import numpy as np
def smallest_triangle(obj):
    me=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data;me.calc_loop_triangles()
    idx=np.empty(len(me.loop_triangles)*3,dtype=np.int32);me.loop_triangles.foreach_get('vertices',idx)
    co=np.empty(len(me.vertices)*3,dtype=np.float32);me.vertices.foreach_get('co',co)
    tris=co.reshape((-1,3))[idx.reshape((-1,3))]
    return np.linalg.norm(np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]),axis=1).min()*.5
for obj in list(sc.objects):
    bevel=obj.modifiers.get('加工圆角')
    if not bevel:continue
    # Small tread bevels have two segments across their 2.4 mm radius.
    if '四列交错' in obj.name:bevel.segments=2
    for attempt in range(9):
        if smallest_triangle(obj)>1e-12:break
        bevel.width*=.54
