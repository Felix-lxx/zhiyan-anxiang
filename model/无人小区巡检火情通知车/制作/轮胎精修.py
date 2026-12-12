"""在联动轮轴上补全胎肩护块、胎侧硫化纹与轮毂装配细节。"""


def detail_running_gear():
    hubs = {(index, sign): obj for index, sign, obj in rollers}
    labels = ['前轮', '中轮', '后轮']

    def make_side(sign, chinese):
        centre = V((AX[0], sign*TRACK, R))
        outward = (0, sign, 0)

        def at(angle, h, r):
            return centre + V((r*cos(angle), sign*h, r*sin(angle)))

        def link_axles(mesh, title):
            obj = mesh.finish(chinese+labels[0]+' ｜ '+title, wheels,
                              hubs[0,sign], origin=centre)
            for k in (1,2):
                duplicate = obj.copy()
                duplicate.data = obj.data
                duplicate.name = chinese+labels[k]+' ｜ '+title
                register(duplicate, wheels, (AX[k], sign*TRACK, R), hubs[k,sign])

        # 在圆弧胎肩上按原来第 4 排胎块的节距延伸。三层截面分别表现拔模斜度与切角。
        def body_height(radius):
            if radius < .325:
                return .158 - (radius-.295)*(.010/.030)
            if radius < .350:
                return .148 - (radius-.325)*(.019/.025)
            return .129 - (radius-.350)*(.019/.010)

        shoulder = Mesh()
        pitch = tau/40
        for j in range(40):
            offset = (j+.53)*pitch
            if j % 2:
                outline = [
                    (-.33,.357), (.34,.357), (.35,.346), (.23,.341), (.26,.334),
                    (.40,.328), (.38,.319), (.24,.311), (.00,.311), (-.10,.320),
                    (-.07,.329), (-.30,.333)]
            else:
                outline = [
                    (-.34,.357), (.32,.357), (.31,.346), (.17,.344), (.08,.334),
                    (.15,.331), (.06,.324), (-.19,.324), (-.33,.338), (-.37,.345)]
            rings = []
            for width, layer in [(1.0,0),(.97,1),(.81,2)]:
                ring = []
                for u,r0 in outline:
                    r = .339 + (r0-.339)*width
                    a = offset+(width*u + (r-.339)*4.35)*pitch
                    # 侧保护块外缘跨过胎肩的圆弧折点，和主胎面齐接。
                    h = body_height(r)-.003
                    if layer:
                        h = .165 - max(0,r-.335)*.73 - max(0,r-.350)*.52
                        if layer == 1:
                            h -= .0032
                    ring.append(at(a,h,r))
                rings.append(ring)
            shoulder.loft(rings, blockrub)
            # 窄槽两侧的独立短肋与主护块错位，提升低角度胎肩剪影。
            if j % 2 == 0:
                small = [(-.22,.320),(.13,.320),(.24,.317),(.14,.311),(-.14,.311)]
                rings = []
                for width, lift in [(1.0,-.0016),(.85,.0095)]:
                    rings.append([at(offset+(u*width-.15)*pitch, body_height(r)+lift,r)
                                  for u,r in small])
                shoulder.loft(rings, blockrub)
        link_axles(shoulder, '包肩交错护块与断续抓地肋')

        # 硫化模具的窄加强筋与放射细纹避开胎字丝印。
        mould = Mesh()
        for height,r,thickness in [(.154,.232,.0014),(.157,.246,.0015),
                                   (.155,.306,.0013),(.153,.310,.0015)]:
            mould.spin(centre, outward, [
                (height-.0015, r-thickness),
                (height+.0007, r-thickness),
                (height+.0013, r),
                (height+.0005, r+thickness),
                (height-.0015, r+thickness)],rubber,96,True,True)
        for j in range(128):
            a = j*tau/128
            r = .236 if j%4 else .234
            outline = [(a-.004,r),(a+.004,r),(a+.019,.244),(a+.011,.244)]
            mould.loft([[at(angle, .1540+(rad-.233)*.18+height, rad)
                         for angle,rad in outline] for height in (-.0016,.0018)],rubber)
        for j in range(10):
            a = (j+.24)*tau/10
            triangle = [(a-.017,.304),(a+.017,.304),(a,.3105)]
            mould.loft([[at(angle,body_height(rad)+h,rad) for angle,rad in triangle]
                        for h in (-.001,.0026)],blockrub)
        link_axles(mould, '胎圈放射纹及胎肩磨耗指示')

        hub = Mesh()
        # 压圈双台阶和密封圈，中心短盖带端面小螺钉。
        def ring(profile, mat, n=72):
            hub.spin(centre, outward, profile, mat, n, True, True)

        ring([(.146,.195),(.151,.195),(.153,.197),(.153,.199),
              (.150,.201),(.146,.201)], wheelmetal)
        ring([(.148,.183),(.151,.183),(.152,.185),(.152,.193),(.150,.195),(.148,.195)],iron)
        ring([(.152,.183),(.153,.185),(.153,.187),(.151,.187),(.150,.184)], steel)
        ring([(.142,.175),(.146,.176),(.150,.180),(.1505,.183),
              (.149,.184),(.146,.182),(.141,.179)], wheelmetal)
        ring([(.108,.092),(.126,.091),(.128,.094),(.125,.097),(.107,.098)], rail)
        ring([(.141,.067),(.144,.069),(.147,.069),(.149,.066),(.146,.064)], rail, 48)
        ring([(.147,.063),(.150,.066),(.152,.066),(.155,.063),(.155,.061),(.151,.059)], steel, 48)
        ring([(.152,.059),(.155,.062),(.158,.062),(.159,.061),(.159,.051),(.154,.051)], dark, 48)
        hub.spin(centre,outward,[(.156,.052),(.159,.054),(.161,.0535),
                                (.1625,.050),(.1630,.044)], iron,48)
        ring([(.162,.041),(.163,.042),(.1636,.041),(.1636,.0395),(.162,.039)], wheelmetal,48)

        # 孔内深色六角与机加工垫肩独立分色，借助现有紧固件底座。
        for j in range(8):
            a = tau*j/8
            position = at(a,.126,.082)
            hub.spin(position,outward,[(0,.0143),(.002,.0150),(.004,.0150),
                                       (.005,.013),(.005,.011),(.003,.010)], dark,16,True,True)
            hub.spin(position,outward,[(.006,.0116),(.0135,.0116),(.015,.0099)], steel,6,False)
            hub.spin(position,outward,[(.015,.0077),(.0156,.0077)],rail,12)
            hub.spin(position,outward,[(.0156,.0055),(.017,.0052),(.018,.0047)],iron,12)
            position = at(a+pi/8, .158, .0574)
            hub.spin(position,outward,[(0,.0034),(.002,.0034),(.0028,.0028)], steel,10)
            hub.spin(position,outward,[(.0028,.0018),(.003,.0018)],void,6,False)
        for j in range(18):
            position = at(tau*j/18,.148,.190)
            hub.spin(position,outward,[(0,.0058),(.001,.0060),(.002,.0058)], rail,12)
            hub.spin(position,outward,[(.002,.0045),(.0046,.0045),(.005,.0040)], steel,10)
            hub.spin(position,outward,[(.005,.0028),(.0056,.0028)],void,6,False)
        link_axles(hub, '轮辋压边及轮毂端盖紧固件')

    make_side(-1, '左')
    make_side(1, '右')


detail_running_gear()
