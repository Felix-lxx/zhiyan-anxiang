"""Three above-ground cast hydrants with working-scale couplings and tether chains."""
import math,bpy,bmesh
from mathutils import Vector
from courtyard_mesh import Batch,mat,M
import random
from courtyard_fixture_repair import maps
def hydrants(s,cache):
    red=maps(cache,'cast-red','消火栓 · 风化铸铁朱漆','944c3a',.20).name
    caps=maps(cache,'cast-cap','消火栓 · 端盖剥漆','995541',.23).name
    neck=maps(cache,'cast-neck','消火栓 · 接头铸漆','92674d',.15).name
    for m in (red,neck,caps):
        for node in M[m].node_tree.nodes:
            if node.type=='NORMAL_MAP':node.inputs['Strength'].default_value=.64
    iron=mat('消火栓 · 露底铸铁','5c574a',.71,.65).name
    nut=mat('消火栓 · 氧化螺帽','6e5543',.53,.67).name
    dark=mat('消火栓 · 老化垫片','363832',.90).name
    brass=mat('消火栓 · 接口锁圈','8c7452',.47,.66).name
    for idx,o in enumerate(sorted((o for o in s.objects if o.name.startswith('室外消火栓 ')),key=lambda o:o.name)):
        b=Batch()
        def turn(origin,axis,profile,ma,n=48,phase=0,flat=False):
            origin=Vector(origin);z=Vector(axis).normalized()
            u=Vector((1,0,0)) if abs(z.x)<.1 else Vector((0,1,0));v=z.cross(u)
            rings=[]
            for h,r in profile:
                rings.append([origin+z*h+r*(u*math.cos(phase+k*math.tau/n)+v*math.sin(phase+k*math.tau/n)) for k in range(n)])
            horizontal=abs(z.z)<.25
            if horizontal and ma==red:ma=neck if profile[0][0]<.159 else caps
            def project(q,rr):
                offset=q-origin
                return (.50+.475*offset.dot(u)/rr,.50+.475*offset.z/rr)
            for rr,face in [(profile[0][1],rings[0][::-1]),(profile[-1][1],rings[-1])]:
                b.face(face,ma,[project(q,rr) for q in face] if horizontal else [(.50+.45*(q.x-origin.x)/rr,.50+.45*(q.y-origin.y)/rr) for q in face])
            for j,(r1,r2) in enumerate(zip(rings,rings[1:])):
                for k in range(n):
                    k2=(k+1)%n;pts=[r1[k],r1[k2],r2[k2],r2[k]]
                    if horizontal:
                        # Axial/circumferential mapping on the side wall, planar mapping on the lid/rounded lip.
                        radius=max(profile[j][1],profile[j+1][1]);width=abs(profile[j+1][0]-profile[j][0])
                        if (ma==caps and direction[1]<0) or width<.003 or abs(profile[j+1][1]-profile[j][1])>width*.75:
                            uv=[project(q,max(r for _,r in profile) if ma==caps else radius) for q in pts]
                        else:
                            uv=[(k/n,.27+profile[j][0]*2.8),((k+1)/n,.27+profile[j][0]*2.8),((k+1)/n,.27+profile[j+1][0]*2.8),(k/n,.27+profile[j+1][0]*2.8)]
                    else:uv=[(k/n+idx*.011,pts[0].z/.94),((k+1)/n+idx*.011,pts[1].z/.94),((k+1)/n+idx*.011,pts[2].z/.94),(k/n+idx*.011,pts[3].z/.94)]
                    b.face(pts,ma,uv,smooth=not flat)
        up=(0,0,1)
        # The reference has a separate plinth, lower spool and two bolted base flanges.
        # Only the embedded plinth touches paving. Its irregular arrises are outside the cast flange.
        rng=random.Random(119+idx)
        footprint=[(-.182,-.153),(-.167,-.179),(.117,-.181),(.126,-.165),(.137,-.179),(.170,-.174),(.188,-.150),(.185,.136),(.165,.172),(-.136,.178),(-.180,.155)]
        rings=[]
        for z,scale in [(-.0001,1),(.044,.995),(.065,.965)]:
            rings.append([(x*scale,y*scale,z+(.0 if z<0 else rng.uniform(-.0018,.0018))) for x,y in footprint])
        mineral='院墙 · 风蚀水泥帽石';trim='院墙 · 碎砂浆断面'
        for i in range(2):
            for j in range(len(footprint)):
                jj=(j+1)%len(footprint);p=[rings[i][j],rings[i][jj],rings[i+1][jj],rings[i+1][j]]
                b.face(p,trim if i==1 and j in (1,2,7) else mineral,[(3*(x+y),3*z+.25) for x,y,z in p])
        b.face(rings[-1],mineral,[(2.9*x+.47,2.9*y+.41) for x,y,z in rings[-1]])
        for profile,ma in [
            ([(.063,.112),(.068,.123),(.080,.124),(.086,.114),(.087,.09)],red),
            ([(.085,.085),(.092,.088),(.188,.086),(.195,.095)],red),
            ([(.192,.100),(.197,.122),(.202,.126),(.214,.125)],red),
            ([(.214,.123),(.220,.123)],dark),
            ([(.219,.124),(.224,.127),(.239,.125),(.244,.106),(.251,.091)],red),
            ([(.244,.093),(.254,.089),(.302,.088),(.569,.087),(.617,.090),(.675,.097),(.726,.090),(.770,.088),(.781,.107)],red),
            ([(.776,.100),(.781,.121),(.786,.126),(.797,.126)],red),
            ([(.796,.124),(.803,.124)],dark),
            ([(.803,.125),(.806,.128),(.820,.127),(.826,.115),(.841,.111),(.857,.100),(.874,.082),(.885,.061),(.892,.048)],red),
            ([(.889,.051),(.896,.052),(.905,.046)],red)]:
            turn((0,0,0),up,profile,ma)
        turn((0,0,0),up,[(.904,.038),(.934,.037),(.939,.035)],red,4,.50,True)
        for zz,radius,num in [(.079,.105,6),(.237,.108,8),(.775,.110,6)]:
            for k in range(num):
                ang=(k+.25)*math.tau/num;xx=radius*math.cos(ang);yy=radius*math.sin(ang)
                turn((xx,yy,0),up,[(zz,.0118),(zz+.003,.0118),(zz+.012,.0094)],nut,6,.11*k,True)
        for direction,r,height in [((0,-1,0),.071,.611),((1,0,0),.053,.685),((-1,0,0),.053,.685)]:
            center=(0,0,height)
            turn(center,direction,[(.061,r*1.11),(.10,r*1.15),(.128,r),(.142,r),(.149,r*1.12)],red)
            turn(center,direction,[(.148,r*1.085),(.158,r*1.09)],brass)
            turn(center,direction,[(.158,r*1.07),(.164,r*1.07)],dark)
            turn(center,direction,[(.163,r*1.16),(.173,r*1.21),(.187,r*1.20),(.198,r*.97),(.205,r*.84)],red)
            turn(center,direction,[(.201,r*.57),(.206,r*.578),(.211,r*.51)],red)
            turn(center,direction,[(.209,r*.43),(.222,r*.43),(.226,r*.38)],red,6 if direction[1]<0 else 4,.35,True)
            ax=Vector(direction);left=Vector((ax.y,-ax.x,0))
            for j in range(6):
                t=math.tau*j/6;rad=left*math.cos(t)+Vector((0,0,math.sin(t)))
                a=Vector(center)+ax*.174+rad*r*1.18
                b.tube([a,a+ax*.012],.006,iron,7)
            # The chains really join the free cap ear to the barrel, each sagging under its own weight.
            start=Vector(center)+ax*.183+left*r*.75+Vector((0,0,-r*.79))
            end=ax*.086+left*.015+Vector((0,0,height-(.120 if direction[1]==0 else .045)))
            def pt(t):return start.lerp(end,t)-Vector((0,0,(.084 if direction[1]==0 else .108)*4*t*(1-t)))
            for j in range(13):
                t=j/12;p=pt(t);tangent=(pt(min(1,t+.03))-pt(max(0,t-.03))).normalized()
                width=tangent.cross(left).normalized() if j%2 else left
                path=[p+tangent*.012*math.cos(a*math.tau/12)+width*.006*math.sin(a*math.tau/12) for a in range(13)]
                b.tube(path,.0018,iron,5)
            for point in (start,end):b.ell(point,(.009,.009,.012),red,9,6)
        # Two reinforcing ribs taper into the barrel and die out below the neck.
        for sg in (-1,1):
            b.beam((sg*.083,.004,.542),(sg*.096,.001,.649),.009,.012,red)
        tmp=b.build('栓体临时网格',o.users_collection[0]);o.data=tmp.data;bpy.data.objects.remove(tmp,do_unlink=True)
        bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000011)
        for e in bm.edges:
            if e.is_manifold:e.smooth=e.calc_face_angle(0)<.71
        bm.to_mesh(o.data);bm.free()
        o.rotation_euler.z=math.radians((26,14,11)[idx])
        o['栓体构造']='三路接口、栓帽锁圈、顶阀五角螺母、底座锚栓和交错帽链'
