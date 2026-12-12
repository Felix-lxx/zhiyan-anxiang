"""由大灯开口向轮眉折边连续放样。保留机盖固定点和六个轮心。"""
def press_fenders():
    def discard(o):
        origins.pop(o,None)
        bpy.data.objects.remove(o,do_unlink=True)
    for o in list(hull.objects)+list(front.objects):
        if any(k in o.name for k in ['引擎盖导风格栅','百叶窗 ｜','转向标志灯折光棱面','前翼板装配拼缝']):discard(o)
    shell=bpy.data.objects['折面车壳 ｜ 红色翼板与石墨主舱']
    for v in shell.data.vertices:
        p=v.co+origins[shell]
        if abs(p.x+1.448)<.0002 and .58<abs(p.y)<.70:p.z-=.013
        if p.x<-1.46:
            p.y=math.copysign(min(abs(p.y),.416 if p.x<-1.58 else .448),p.y)
        if -1.46<p.x<-.86 and abs(p.y)>.82:p.y=math.copysign(.821,p.y)
        v.co=p-origins[shell]
    for f in shell.data.polygons:
        p=f.center+origins[shell]
        if -1.45<p.x<-.801 and shell.data.materials[f.material_index]==red:
            f.material_index=shell.data.materials.find(graph.name)
    shell.data.update()
    for s,sd in sides:
        first=[p+V((.009,0,0)) for p in lamp_seams[sd]]
        # Tangential return over the outer shoulder, rolled under the lower lip.
        def section(x,tt,sh,lo,edge,span):
            return [V((x,s*y,z)) for y,z in [(.392,tt-.003), (span,tt+.003),(.753,sh+.037),
                    (.834,sh),(.834,lo+.012),(edge,lo-.019),(.458,lo-.009),(.399,lo-.008)]]
        second=section(-1.467,1.157,1.089,.825,.759,.648)
        paths=[]
        for k in range(9):
            t=k/8
            row=[]
            for i,(a,b) in enumerate(zip(first,second)):
                p=a.lerp(b,t)
                if i<4:p.z+=.007*4*t*(1-t)
                if i==3 or i==4:p.y+=s*.0012*4*t*(1-t)
                if i==4:p.z-=.050*math.sin(pi*t)
                if i==5:
                    p.z-=.034*math.sin(pi*t)
                    p.y+=s*.027*math.sin(pi*t)
                row.append(p)
            paths.append(row)
        paths.extend([section(-1.377,1.192,1.117,.897,.770,.650),
                      section(-.925,1.349,1.211,.898,.767,.662),
                      section(-.869,1.369,1.224,.911,.759,.666)])
        g=Mesh();g.loft(paths,red,[red,red,red,red,ruby,ruby,dark,red])
        wing=g.finish(sd+'前翼板 ｜ 一体冲压上肩及折边轮口',front,bev=.0036)
        for p in wing.data.polygons:
            if p.index>1 and (p.index-2)%8 in (0,1,2,3,4):p.use_smooth=True
        for e in wing.data.edges:
            a,b=e.vertices
            if abs(a-b)==8:e.use_edge_sharp=True
        wing.data.update()
        for face in wing.data.polygons:
            if face.index==1:
                if deck.name not in wing.data.materials:wing.data.materials.append(deck)
                face.material_index=wing.data.materials.find(deck.name)
            if face.index<2:continue
            ix=(face.index-2)//8
            side_ix=(face.index-2)%8
            if ix>=9 and side_ix in (0,1):
                if deck.name not in wing.data.materials:wing.data.materials.append(deck)
                face.material_index=wing.data.materials.find(deck.name)
        # A folded mating flange runs from the end of the cooling slot to the access hatch.
        g=Mesh()
        g.sweep([(-1.378,s*.420,1.187),(-1.378,s*.650,1.196),(-1.378,s*.753,1.155),
                 (-.925,s*.753,1.249),(-.868,s*.753,1.262),(-.867,s*.835,1.225)],.0028,seal,.012,8)
        g.finish(sd+'前翼板 ｜ 机盖转角密封',hull)
        # Taper the paint at the rear joint and line the edge where the panels meet.
        taper=[(-.877,1.218),(-.859,1.219),(-.699,.964),(-.749,.925),(-.877,.934)]
        side_plate(sd+'前翼板 ｜ 轮口后收边',taper,s,.831,.004,red,front,bev=.0009)
        g=Mesh()
        g.sweep([(-.865,s*.836,1.226),(-.85,s*.836,1.211),(-.694,s*.836,.967)],.0033,seal,.009,10)
        g.sweep([(-.835,s*.838,1.175),(-.826,s*.838,1.167),(-.713,s*.838,.980)],.00125,iron,.007,8)
        g.finish(sd+'前翼板 ｜ 斜向钣金拼缝',front)
        g=Mesh()
        # A pressed lamp pocket wraps the fin stack and ties back into the front crossmember.
        g.loft([[(-1.811,s*y,z) for y,z in [(.387,.502),(.555,.497),(.590,.546),(.600,.685),(.563,.711),(.397,.712)]],
                [(-1.724,s*y,z) for y,z in [(.351,.418),(.505,.463),(.592,.561),(.633,.728),(.616,.762),(.356,.779)]],
                [(-1.603,s*y,z) for y,z in [(.324,.399),(.421,.435),(.497,.562),(.582,.766),(.594,.817),(.357,.822)]]],dark)
        # The optical face is in front of the pocket. Side cheeks have a raised return and a stepped mounting flange.
        g.loft([[(-1.823,s*.576,.549),(-1.823,s*.584,.549),(-1.823,s*.584,.677),(-1.823,s*.576,.677)],
                [(-1.745,s*.612,.518),(-1.745,s*.623,.518),(-1.745,s*.670,.716),(-1.745,s*.660,.716)],
                [(-1.642,s*.525,.461),(-1.642,s*.542,.461),(-1.642,s*.602,.749),(-1.642,s*.593,.749)]],rail)
        g.finish(sd+'辅助灯座 ｜ 防溅折角与斜面包板',front,bev=.0026)
        g=Mesh()
        for x,lim in [(-1.812,.590),(-1.786,.602)]:
            for z in [.567,.665]:g.bolt((x,s*lim,z),(-.55,s*.835,0),.0049,iron)
        g.rod((-1.823,s*.584,.676),(-1.745,s*.669,.716),.0028,wheelmetal,8)
        g.finish(sd+'辅助灯座 ｜ 包板翻边及铆点',front)
        # Flush trapezoidal intake: shallow panned recess, woven metal grille and seven formed blades.
        def slot(t,q,z):
            x=-1.531+.794*t+.049*q
            y=.438-.004*t+(.123+.057*t)*q
            return (x,s*y,roof_z(x)+z)
        g=Mesh()
        g.loft([[slot(t,q,z) for q,z in [(-.026,.0),(1.028,.0),(1.028,.009),(-.026,.009)]] for t in [-.01,.044,.100,.175,.258,.301,.334,.39,.51,.65,.764,.825,.889,.942,1.009]],void)
        g.finish(sd+'机盖 ｜ 导风沉槽',hull,bev=.0018)
        g=Mesh()
        for q in [-.024,1.02]:
            g.tube([slot(j/10,q,.012) for j in range(11)],.0037,rail,10)
        for t in [-.005,1.004]:g.rod(slot(t,-.02,.011),slot(t,1.02,.011),.0037,rail,10)
        for i in range(7):
            t=.055+.147*i
            g.loft([[slot(t+u,q,z) for u,z in [(0,.009),(.017,.011),(.017,.0175),(.012,.0178),(-.003,.011)]] for q in (-.018,1.01)],rail)
        g.finish(sd+'机盖 ｜ 低矮导风片与包边',hull,bev=.0007)
        g=Mesh()
        for way in [-1,1]:
            for j in range(-24,112):
                a=j/93
                q0,q1=sorted([(-a)/(.185*way),(1-a)/(.185*way)])
                q0,q1=max(0,q0),min(1,q1)
                if q1-q0<.015:continue
                def at(q):return slot(a+q*.185*way,q,.0118+way*.00076)
                g.tube([at(q0+(q1-q0)*f/4) for f in range(5)],.00081,iron if way==1 else rail,6)
        g.finish(sd+'机盖 ｜ 菱纹冲孔护网',hull)
press_fenders()
