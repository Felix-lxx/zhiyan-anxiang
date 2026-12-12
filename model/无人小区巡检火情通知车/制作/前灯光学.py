"""前组合灯。密封框沿用车首钣金基准，单独更换投射单元、日行灯与透明面罩。"""
def fit_projectors():
    for side in ('左','右'):
        for old in ('双透镜投射模组与折线光导','后掠式消光灯腔'):
            obj=bpy.data.objects.get(side+'前灯 ｜ '+old)
            if obj:
                origins.pop(obj,None)
                bpy.data.objects.remove(obj,do_unlink=True)
    # A low-opacity clearcoat reads as an anti-reflective cover in both material preview and glTF.
    cover=material('灯具 ｜ 防护面罩与增透膜','7e969e',.065,.58,.85)
    bs=cover.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Alpha'].default_value=.031
    bs.inputs['Coat Roughness'].default_value=.066
    cover.surface_render_method='BLENDED'
    cover.use_backface_culling=True
    cover.use_transparency_overlap=False
    trim=material('灯具 ｜ 黑铬遮光衬板','171b1c',.225,.66,.36)
    backing=material('灯具 ｜ 深色棱面衬层','0c1013',.31,.34)
    chrome=material('灯具 ｜ 真空镀铝抛面','545e5d',.145,.95,.20)
    nickel=material('灯具 ｜ 钛色反光面','4d585d',.19,.90,.30)
    blue=material('灯具 ｜ 透镜边沿','374854',.070,.65,.5)
    frost=material('灯具 ｜ 透镜外环','57656a',.113,.36,.35,.21)
    phosphor=material('灯具 ｜ 扩散环','81969c',.17,.14,.37,.82)
    focus=material('灯具 ｜ 聚光区','d6edf2',.13,.14,.26,2.05)
    led=material('灯具 ｜ LED投射核心','f4ffff',.12,.12,.35,9.2)
    guide=material('灯具 ｜ 日行灯乳白光导','e9f2f5',.18,.1,.43,3.05)
    edge=material('灯具 ｜ 折射棱边','5e737c',.125,.52,.34,.18)

    outline=[(.371,.985),(.680,1.035),(.737,1.034),(.777,1.011),(.789,.942),(.737,.883),(.487,.841),(.450,.843)]
    for sign,side in sides:
        title=side+'前灯 ｜ '
        def point(y,z,d):
            return V((-1.811+.398*(y-.348)+d,sign*y,z))
        def backplate(points,d):
            return [point(y,z,d) for y,z in points]
        def rim(scale,d):
            return backplate(shrink(outline,scale),d)

        def surround(g,rings,mats,smooth=False):
            handles=[g.verts(ring) for ring in rings]
            for j,loop in enumerate(handles):
                g.bridge(loop,handles[(j+1)%len(handles)],mats[j],smooth)

        g=Mesh()
        g.prism(rim(.905,.0155),(.007,0,0),backing)
        surround(g,[rim(.899,.016),rim(.891,.0098),rim(.858,.0098),rim(.836,.014)],
                 [trim,nickel,trim,backing])
        # The stepped chrome facets are recessed behind the lower edge of each lens.
        polygon=[(.454,.884),(.478,.863),(.713,.898),(.738,.921),(.680,.912),(.500,.887)]
        g.prism(backplate(polygon,.0100),(.006,0,0),trim)
        for index in range(24):
            y=.479+index*.0095
            z=.865+.145*(y-.479)
            g.prism([point(y,z,.0099),point(y+.008,z+.0012,.0099),
                     point(y+.006,z+.011,.013),point(y+.001,z+.010,.013)],(.0011,0,0),nickel)
        g.finish(title+'后掠灯腔与下沿遮光棱',front)

        for label,yc,zc in [('内侧',.531,.916),('外侧',.688,.940)]:
            # The optical axis sits within the angled housing. Squared shoulders transition
            # into the circular coating on the lens edge and its convex luminous core.
            g=Mesh()
            def lens_ring(radius,depth,shape=2.0,count=48):
                coords=[]
                for i in range(count):
                    a=tau*(i+.5)/count
                    u=math.copysign(abs(cos(a))**(2/shape),cos(a))
                    v=math.copysign(abs(sin(a))**(2/shape),sin(a))
                    y=yc+.93*radius*u
                    z=zc+radius*v+.074*radius*u
                    coords.append(point(y,z,depth))
                return coords
            def annulus(spec,mats,smooth=True):
                surround(g,[lens_ring(*t) for t in spec],mats,smooth)
            annulus([(.042,.016,3.3,16),(.047,.010,3.3,16),(.046,.003,3.3,16),(.040,.000,3.3,16),
                     (.037,.002,3,16),(.036,.014,3,16)],
                    [backing,trim,nickel,chrome,trim,backing],False)
            annulus([(.037,.012),(.040,.002),(.039,-.0005),(.036,-.0008),(.031,.006),(.026,.012)],
                    [nickel,chrome,nickel,chrome,edge,trim])
            annulus([(.032,.011),(.034,.002),(.033,-.0008),(.030,-.0014),(.028,.0002),(.029,.010)],
                    [trim,nickel,blue,chrome,blue,trim])
            # A continuous convex optic: edge falloff, square shoulder, frosted diffuser and centre.
            profile=[(.031,.010,2.0),(.031,.0012,2.0),(.029,-.0001,2.0),(.027,-.0013,2.1),
                     (.024,-.0026,2.5),(.020,-.00365,2.8),(.017,-.00425,3.1),(.014,-.00465,3.1),(.008,-.00494,3)]
            rings=[g.verts(lens_ring(*t)) for t in profile]
            g.face(rings[0][::-1],blue)
            for a,b,mat in zip(rings,rings[1:],[trim,blue,frost,phosphor,focus,focus,led,led]):
                g.bridge(a,b,mat,True)
            g.face(rings[-1],led)
            # Serrated wing on the inboard side of each optical cup.
            foil=[(.079,.015,.012),(.036,.031,.007),(.043,.009,.003),(.041,-.024,.006),(.062,-.010,.011)]
            g.prism([point(yc-u,zc+v,d) for u,v,d in foil],(.003,0,0),nickel)
            for j in range(5):
                yy=yc-.073+j*.005
                g.rod(point(yy,zc+.012,.008-j*.001),point(yy+.012,zc-.013,.009-j*.001),.00075,chrome,6)
            g.finish(title+label+'投射灯杯与凸面透镜',front,origin=point(yc,zc,.005))

        # Bend a continuous optical guide around the outer shoulder, backed by a projecting trim rib.
        g=Mesh()
        sections=[(.414,.962,.007),(.457,.969,.010),(.673,1.002,.012),(.703,1.006,.015),
                  (.719,1.006,.015),(.730,1.004,.015),(.740,.998,.015),(.746,.990,.015),
                  (.748,.981,.015),(.748,.968,.014),(.747,.962,.010)]
        for shift,radius,mat in [(.007,.0038,trim),(.003,.0021,edge),(.0007,.0000,guide)]:
            loft=[]
            for i,(y,z,h) in enumerate(sections):
                start=sections[max(i-1,0)]
                end=sections[min(i+1,len(sections)-1)]
                delta=V((end[0]-start[0],end[1]-start[1])).normalized()
                half=h*.5+radius
                cross=[(-half,.0028),(-half,.0008),(-half+.001,-.0003),
                       (0,-.00075),(half-.001,-.0003),(half,.0008),(half,.0028)]
                loft.append([point(y-delta.y*t,z+delta.x*t,shift+d) for t,d in cross])
            g.loft(loft,mat)
        g.finish(title+'日行灯折弯光导与背托',front)
        # The gasket separates the lamp lens from the metal frame. Both sides of the polycarbonate
        # shell are modelled and joined so the border retains a real thickness in silhouette.
        g=Mesh()
        surround(g,[rim(.961,.000),rim(.956,-.0046),rim(.935,-.005),rim(.916,.001)],[seal,trim,seal,trim])
        g.finish(title+'面罩防水压条',front)
        lens=Mesh()
        curvature=[(.943,-.0049),(.931,-.0060),(.880,-.0076),(.760,-.0100),(.560,-.0128),(.32,-.0146),(.14,-.0150)]
        front_rings=[lens.verts(rim(q,d)) for q,d in curvature]
        back_rings=[lens.verts(rim(q,d+.00145)) for q,d in curvature]
        for rows in [front_rings,back_rings]:
            for a,b in zip(rows,rows[1:]):lens.bridge(a,b,cover,True)
            lens.face(rows[-1],cover,True)
        lens.bridge(front_rings[0],back_rings[0],cover)
        lens.finish(title+'弧面聚碳酸酯外罩',front)
fit_projectors()
