"""FP-U06 前围。沿灯腔的后掠平面放样，保留中网、车灯及折边翼板的独立网格。"""
def rebuild_front():
    legacy = ('前脸 ｜ 深凹冷却风道','中网 ｜ 八角压铸护圈','中网 ｜ 立体蜂窝金属格','车鼻六角徽章')
    corners = ('前灯 ｜ 斜切翼形灯框','前灯 ｜ 黑色光室','双投射灯与日行灯导光条',
               '前脸包角 ｜ 灯窝连接翼板','车首下格栅凹槽','下格栅分格')
    for name in [*legacy, *(sd + item for _, sd in sides for item in corners)]:
        obj = bpy.data.objects.get(name)
        if obj:
            origins.pop(obj, None)
            bpy.data.objects.remove(obj, do_unlink=True)

    # Original shoulder sections taper directly into the rear flange of each lamp.
    shell = bpy.data.objects['折面车壳 ｜ 红色翼板与石墨主舱']
    origin = origins[shell]
    for vert in shell.data.vertices:
        x,y,z = vert.co + origin
        if abs(x+1.735)<.00001:
            vert.co.y = math.copysign(.470 if abs(y)>.70 else .440, y)-origin.y
        elif abs(x+1.627)<.00001:
            vert.co.y = math.copysign(.685 if abs(y)>.70 else .585, y)-origin.y
    shell.data.update()

    def closed_rim(g, paths, mats):
        loops = [g.verts(path) for path in paths]
        for j, ring in enumerate(loops):
            g.bridge(ring, loops[(j+1)%len(loops)], mats[j])

    def facepath(x, yz):
        return [(x,y,z) for y,z in yz]

    # Horizontal hexagonal cells, a pressed forward crown and a stepped interior light trap.
    outer = [(-.350,1.040),(.350,1.040),(.439,.854),(.373,.689),
             (.338,.670),(-.338,.670),(-.373,.689),(-.439,.854)]
    inner = [(-.321,.977),(.321,.977),(.387,.856),(.336,.732),
             (.315,.716),(-.315,.716),(-.336,.732),(-.387,.856)]
    grill=Mesh()
    closed_rim(grill,[facepath(-1.721,outer),facepath(-1.778,outer),
                      facepath(-1.806,shrink(outer,.959)),facepath(-1.807,shrink(inner,1.036)),
                      facepath(-1.797,inner),facepath(-1.753,inner),facepath(-1.750,shrink(inner,.969))],
               [graph,deck,graph,iron,rail,seal,void])
    grill.finish('中网 ｜ 折边石墨外框与内翻边',front,bev=.0021)
    end_plate('前脸 ｜ 进风道消光背板',shrink(inner,1.065),-1.735,-.013,void,front,bev=.002)
    g=Mesh()
    for z in (.737,.782,.827,.872,.917,.962):
        g.box((-1.756,0,z),(.010,.651,.003),dark)
    g.finish('中网 ｜ 后置横向散热翅片',front)
    cells=Mesh()
    radius=.0300
    half_h=.0125
    for col in range(-8,9):
        y=col*1.5*radius
        for row in range(-6,7):
            z=.848+(2*row+col%2)*half_h
            if not .704<z<.990 or abs(y)>.39-.47*abs(z-.85):continue
            cell=[(y+radius*u,z+half_h*v) for u,v in ((1,0),(.5,1),(-.5,1),(-1,0),(-.5,-1),(.5,-1))]
            closed_rim(cells,[facepath(-1.766,shrink(cell,.999)),facepath(-1.784,shrink(cell,.999)),
                              facepath(-1.784,shrink(cell,.924)),facepath(-1.782,shrink(cell,.896)),
                              facepath(-1.766,shrink(cell,.896))],[dark,iron,steel,dark,void])
    cells.finish('中网 ｜ 扁六角深孔冲压网',front)
    # Join the upper forward fold to the main bonnet.
    cap=Mesh()
    cap.loft([[(-1.782,-.354,1.025),(-1.782,.354,1.025),(-1.782,.343,1.041),(-1.782,-.343,1.041)],
              [(-1.677,-.380,1.039),(-1.677,.380,1.039),(-1.677,.379,1.073),(-1.677,-.379,1.073)]],deck)
    cap.finish('机盖头缘 ｜ 斜切包边',front,bev=.002)
    badge=Mesh()
    for s,sd in sides:
        badge.bolt((-1.807,s*.288,1.006),(-1,0,0),.007,iron)
    shield=[(-.049,.918),(0,.931),(.049,.918),(.048,.871),(.038,.850),(0,.833),(-.038,.850),(-.048,.871)]
    badge.prism(facepath(-1.781,shield),(-.023,0,0),dark)
    badge.prism(facepath(-1.804,shrink(shield,.862)),(-.003,0,0),iron)
    badge.prism(facepath(-1.807,shrink(shield,.789)),(-.002,0,0),rail)
    badge.prism(facepath(-1.809,[(-.006,.901),(.006,.901),(.011,.890),(0,.858),(-.011,.890)]),(-.002,0,0),steel)
    badge.prism(facepath(-1.811,[(0,.899),(.007,.890),(0,.861)]),(-.001,0,0),rail)
    badge.finish('前格栅 ｜ 镶边盾徽与压钉',front,bev=.00018)
    lining=material('灯腔 ｜ 半哑黑镀膜','16191b',.24,.54,.25)
    projector=material('投射模组 ｜ 微蓝玻璃','a3c2cc',.10,.34,.46,.17)
    emitter=material('近光灯芯 ｜ 冷白陶瓷','edfaff',.19,.08,.22,7.4)
    guide=material('日间灯带 ｜ 乳白导光罩','d4e4ea',.14,.21,.48,3.9)
    for s,sd in sides:
        def wp(y,z,d=0):
            return V((-1.811+.398*(y-.348)+d, s*y, z))
        def path(points,d):
            return [wp(y,z,d) for y,z in points]
        rim=[(.371,.985),(.680,1.035),(.737,1.034),(.777,1.011),(.789,.942),(.737,.883),(.487,.841),(.450,.843)]
        arch=[(.354,1.038),(.677,1.070),(.748,1.063),(.823,1.033),(.827,.909),(.737,.773),(.464,.747),(.421,.771)]
        # The lamp cut-out continues around the fender as a single folded red stamping.
        front_edge=[wp(y,z,depth) for (y,z),depth in zip(arch,(.021,.014,.014,.019,.023,.020,.022,.030))]
        back_edge=[V(p)+V((.012,0,0)) for p in front_edge]
        lamp_seams[sd]=front_edge
        wing=Mesh()
        closed_rim(wing,[back_edge,front_edge,path(shrink(rim,1.028),-.004),path(rim,-.001),
                         path(rim,.026),path(shrink(rim,.978),.031)],
                   [red,red,red,ruby,ruby,ruby])
        wing.finish(sd+'前翼板 ｜ 后掠灯窝与钣金翻边',front,bev=.003)
        ring=Mesh()
        closed_rim(ring,[path(rim,.020),path(rim,-.0007),path(shrink(rim,.965),-.0035),
                         path(shrink(rim,.912),.0015),path(shrink(rim,.873),.010),path(shrink(rim,.866),.018)],
                   [seal,seal,lining,rail,lining,void])
        ring.finish(sd+'前灯 ｜ 黑铬密封框与内切亮边',front,bev=.0012)
        shape(sd+'前灯 ｜ 后掠式消光灯腔',path(shrink(rim,.892),.014),(.012,0,0),lining,front,bev=.002)
        lamps=Mesh()
        optical_axis=V((-1,s*.18,0)).normalized()
        for y,z in [(.528,.916),(.693,.944)]:
            base=wp(y,z,.015)
            lamps.spin(base,optical_axis,[(-.010,.038),(-.002,.044),(.006,.048),(.011,.046),(.012,.040),(.006,.035),(-.004,.036)],rail,12,False,True)
            lamps.spin(base,optical_axis,[(.004,.036),(.011,.039),(.013,.037),(.012,.032),(.008,.031)],bright,12,False,True,pi/12)
            lamps.spin(base,optical_axis,[(.002,.033),(.009,.034),(.013,.032),(.016,.029)],projector,40)
            lamps.spin(base,optical_axis,[(.015,.024),(.017,.024),(.021,.022),(.023,.016),(.0235,.008)],emitter,40)
            # Tapered reflector wings feed the central projection lens.
            foil=[(y-.086,z+.013),(y-.034,z+.031),(y-.041,z+.011),(y-.040,z-.023),(y-.066,z-.010)]
            lamps.prism(path(foil,.010),(.006,0,0),iron)
            lamps.prism(path([(y-.070,z+.007),(y-.045,z+.017),(y-.044,z+.014),(y-.063,z+.007)],.009),(.002,0,0),steel)
            for j in range(-2,3):
                y1=y+.005*j
                lamps.rod(wp(y1,z-.040,.009),wp(y1+.002,z-.033,.008),.0012,steel,6)
        # Vertical side prism and a slim, rising DRL with a dark lower reveal.
        strip=[(.407,.967),(.690,1.013),(.728,1.012),(.754,.994),(.754,.975),(.744,.975),(.722,.998),(.688,1.000),(.412,.956)]
        lamps.prism(path(strip,.002),(.013,0,0),guide)
        lamps.prism(path([(.446,.929),(.461,.933),(.478,.910),(.460,.905)],.006),(.009,0,0),iron)
        lamps.spin(wp(.451,.928,.004),optical_axis,[(0,.008),(.003,.008),(.005,.006)],steel,12)
        lamps.spin(wp(.451,.928,.000),optical_axis,[(0,.005),(.002,.005)],lining,12)
        for j in range(5):
            y=.589+.005*j
            z=.919+.0008*j
            lamps.rod(wp(y,z-.014,.009),wp(y+.011,z+.009,.010),.0013,iron,6)
        lamps.finish(sd+'前灯 ｜ 双透镜投射模组与折线光导',front,bev=.00015)
        bolts=Mesh()
        for y,z in ((.511,.799),(.699,.826)):
            bolts.bolt(wp(y,z,.008),(-1,s*.398,0),.006,rail)
        bolts.finish(sd+'前翼板 ｜ 灯下压紧件',front)
lamp_seams={}
rebuild_front()
