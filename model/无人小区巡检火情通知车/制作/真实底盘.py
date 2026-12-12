"""FP-U06 下车体装配。坐标和安装点遵循已建成的六个轮心及前轮主销。"""

def assemble_running_gear():
    old_parts = ['防护底壳 ｜ 中央电池包', '梯形车架 ｜ 双纵梁与五根横梁',
                 '传动与悬挂 ｜ 三桥、半轴与六组黄色螺旋弹簧', '前桥斜置防护滑板']
    for name in old_parts:
        obj = bpy.data.objects.get(name)
        if obj:
            origins.pop(obj, None)
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if not data.users:
                bpy.data.meshes.remove(data)

    boot=material("前桥 · 氯丁橡胶防尘套","353332",.307,.16,.362)
    forward, middle, tail = AX
    axle_names = ('前', '中', '后')
    pivots = dict(steering)
    hubs = {(k, s): obj for k, s, obj in rollers}
    pin_y = TRACK - .079
    down = (0, 0, -1)
    up = (0, 0, 1)
    long_axis = (1, 0, 0)

    def finish(g, name, edge=0, parent=None):
        o = g.finish(name, chassis, parent, edge)
        if edge:
            mod = o.modifiers.get('加工圆角')
            mod.segments = 2
        return o

    def strut(g, p, q, width, height, m, taper=1):
        """Rectangular forged link with optional reduced outer end."""
        a, b = V(p), V(q)
        u, v, _ = axes(b - a)
        rings = []
        for origin, scale in [(a, 1), (b, taper)]:
            rings.append([origin + (i*width*u + j*height*v) * (.5*scale)
                          for i, j in [(-1,-1), (1,-1), (1,1), (-1,1)]])
        g.loft(rings, m)

    def bushing(g, pt, axis, width, radial):
        a = V(axis).normalized()
        h = width * .5
        g.spin(pt, a, [(-h, radial*.89), (-h+.004, radial), (h-.004, radial),
                       (h, radial*.89)], iron, 16)
        for sign in [-1, 1]:
            v = sign*a
            g.spin(pt, v, [(h-.001, radial*.72), (h+.004, radial*.72)], seal, 16)
            g.spin(pt, v, [(h+.003, radial*.46), (h+.012, radial*.46)], steel, 6, False)

    # Taper the lower skirt towards its mounts, exposing the rear suspension at ground level.
    skirt = bpy.data.objects.get('车尾下围板与保险杠连接座')
    if skirt:
        for vertex in skirt.data.vertices:
            pos=vertex.co+skirt.location
            if abs(pos.y)>.570:
                vertex.co.y=math.copysign(.433 if pos.z<.75 else .563,pos.y)-skirt.location.y

    # The rails kick upwards over the axles. Nothing passes through the central service bay.
    rail_path = [(-1.735,.493), (-1.563,.505), (-1.411,.591), (-.901,.591),
                 (-.796,.554), (-.641,.386), (-.555,.359), (-.014,.359),
                 (.086,.399), (.246,.559), (.316,.585), (1.486,.585), (1.691,.536)]
    for s, side in sides:
        g = Mesh()
        rail_y = .316*s
        sections = []
        for x, z in rail_path:
            sections.append([(x,rail_y+s*y,z+h) for y,h in
                             [(-.04,-.052), (.04,-.052), (.04,.052), (-.04,.052)]])
        g.loft(sections, dark)
        for x1, x2, z in [(-1.405,-.908,.591), (-.553,-.02,.359), (.337,1.485,.585)]:
            g.box(((x1+x2)/2, rail_y, z-.051), (x2-x1, .090, .011), rail)
        finish(g, side+'纵梁 ｜ 拱形封闭梁与下翼缘', .003)
        g = Mesh()
        for x,z in [(-1.351,.590), (-.957,.590), (-.49,.356), (-.091,.356),
                    (.394,.582), (.887,.582), (1.369,.582)]:
            g.box((x, s*.360, z), (.105,.010,.080), iron)
            for i in [-1,1]:
                for j in [-1,1]:
                    g.bolt((x+i*.033, s*.366,z+j*.022), (0,s,0), .008)
        finish(g, side+'纵梁 ｜ 节点补强板及铆栓')

    g = Mesh()
    for x, z in [(-1.645,.522), (-1.358,.588), (-.949,.589), (-.056,.448),
                 (.325,.597), (.893,.601), (1.458,.596), (1.610,.555)]:
        g.box((x,0,z), (.074,.588,.066), dark)
        for s, side in sides:
            g.prism([(x-.094,s*.279,z-.033), (x+.094,s*.279,z-.033),
                     (x,s*.173,z-.033)], (0,0,-.009), iron)
    # The lower bumper, running boards and upper shell seat directly on these brackets.
    g.box((-1.698,0,.472), (.090,.871,.055), rail)
    g.box((1.636,0,.522), (.081,.862,.076), dark)
    for s, side in sides:
        g.box((-1.675,s*.335,.596), (.111,.111,.167), dark)
        g.box((1.617,s*.343,.594), (.102,.118,.101), dark)
        for x in [-.512,-.053]:
            g.box((x,s*.568,.407), (.064,.48,.054), iron)
        for x,z,w in [(-1.341,.889,.112), (-.96,.889,.110), (.416,.890,.132),
                      (.934,.890,.129), (1.351,.890,.129)]:
            g.box((x,s*.318,.741), (w,.067,.221), dark)
            g.box((x,s*.318,z-.021), (w+.028,.151,.046), rail)
    finish(g,'车架横梁 ｜ 三角加强片、舱体支承及踏板悬臂',.003)

    # Dark double skins behind the wheel arches. Crown clearance accommodates the steered tyres.
    g = Mesh()
    for a,b,half,top,bottom in [(-1.44,-.888,.378,.889,.655), (.269,1.54,.437,.891,.649)]:
        g.box(((a+b)*.5,0,(top+bottom)*.5), (b-a,2*half,top-bottom), dark)
        for s,side in sides:
            g.box(((a+b)*.5,s*.507,top-.014), (b-a,.315,.028), void)
    for x in [-.41,-.158]:
        for s,side in sides:
            g.box((x,s*.187,.375), (.236,.197,.095), graph)
            g.box((x,s*.187,.328), (.220,.191,.011), iron)
    finish(g,'轮舱内衬、设备托架与两侧电池箱底板',.004)

    # Front undertray, formed longitudinal swages, return flanges and rear service aperture cover.
    g = Mesh()
    pans = [(-1.821,.376,.367), (-1.803,.361,.361), (-1.664,.216,.295),
            (-1.553,.219,.265), (-1.361,.252,.258), (-1.043,.257,.229), (-.892,.281,.211)]
    g.loft([[(x,-w,z),(x,w,z),(x,w,z+.015),(x,-w,z+.015)] for x,z,w in pans],steel)
    for s,side in sides:
        g.loft([[(x,s*(w-.013),z+.008),(x,s*w,z+.008),(x,s*w,z+.073),
                 (x,s*(w-.013),z+.073)] for x,z,w in pans], iron)
        for x1,x2,z1,z2,w in [(-1.691,-1.621,.311,.474,.305),(-1.337,-1.298,.288,.523,.251),
                               (-.979,-.941,.283,.567,.226)]:
            strut(g,(x1,s*w,z1),(x2,s*.303,z2),.046,.037,dark)
    for y in [-.222,-.111,0,.111,.222]:
        rings = []
        for x,z,w,h in [(-1.800,.357,.011,.004),(-1.790,.344,.021,.023),
                        (-1.683,.237,.021,.023),(-1.673,.225,.012,.004)]:
            rings.append([(x,y-w,z+.006),(x,y+w,z+.006),
                          (x,y+w*.6,z-h),(x,y-w*.6,z-h)])
        g.loft(rings,steel)
    g.box((-1.175,0,.251), (.218,.316,.014),iron)
    finish(g,'前下护板 ｜ 折边滑板、五道冲压加强筋与检修口',.0025)
    g = Mesh()
    for s,side in sides:
        for x,y,z in [(-1.692,.258,.245),(-1.580,.227,.219),(-1.369,.224,.251),(-.965,.183,.267),
                      (-1.259,.128,.244),(-1.093,.128,.244)]:
            g.bolt((x,s*y,z),down,.011)
    finish(g,'滑板沉座紧固件')

    # Pressed splash shields follow both front wheel houses, including full steering lock.
    for s,side in sides:
        g=Mesh()
        for x,rad,start,stop in [(forward,.456,.085*math.pi,.727*math.pi),
                                  (middle,.437,.53*math.pi,math.pi+.015),
                                  (tail,.437,-.01,.47*math.pi)]:
            loops=[]
            for j in range(27):
                ang=start+(stop-start)*j/26
                loops.append([(x+(rad+dr)*cos(ang),s*y,R+(rad+dr)*sin(ang))
                              for y,dr in [(.540 if x==forward else .408,.003),(.645,.003),(.814,.011),(.823,.018),
                                           (.823,.031),(.816,.031),(.810,.021),(.645,.014),(.540 if x==forward else .408,.014)]])
            g.loft(loops,seal)
        finish(g,side+'轮仓 ｜ 弧面耐磨内衬与卷边')
        g=Mesh()
        g.loft([[(-1.782,s*.332,.370),(-1.782,s*.388,.374),(-1.782,s*.478,.486),
                 (-1.782,s*.542,.640),(-1.782,s*.338,.643)],
                [(-1.699,s*.289,.228),(-1.699,s*.322,.252),(-1.699,s*.411,.351),
                 (-1.699,s*.517,.669),(-1.699,s*.311,.650)],
                [(-1.611,s*.300,.237),(-1.611,s*.318,.268),(-1.611,s*.367,.381),
                 (-1.611,s*.461,.658),(-1.611,s*.313,.669)]],rail)
        finish(g,side+'护板 ｜ 绞盘架外侧折板',.0032)

    # Two external drainage pipes and three clamps at each equipment bay.
    g=Mesh()
    for s,side in sides:
        for j in range(2):
            y=s*(.165+.049*j)
            pts=[(-1.027,s*.136,.386),(-.858,y,.369),(-.665,y,.321),(-.603,y,.300),
                 (-.021,y,.302),(.120,y,.327),(.276,y,.436),(.376,y,.487),
                 (.573,y,.489),(.732,y,.463),(1.03,y,.468),(1.242,y,.505),(1.5,y,.534)]
            g.sweep(pts,.013 if j else .011,iron if j else steel,.045,12)
            for x,z in [(-.565,.302),(-.301,.301),(-.067,.302),(.521,.488),(.893,.465)]:
                g.spin((x,y,z),long_axis,[(-.011,.017),(.011,.017)],dark,16)
        for x in [-.564,-.301,-.067]:
            g.box((x,s*.191,.322),(.025,.135,.015),dark)
            g.bolt((x,s*.241,.316),down,.008)
        for x in [.666,1.116]:
            g.box((x,s*.196,.531),(.247,.148,.050),graph)
            for off in [-.096,.096]:
                g.bolt((x+off,s*.214,.505),down,.010)
    finish(g,'设备舱 ｜ 回流钢管及托架')
    # Three final drives and the through drive of the middle axle.
    for k, x in enumerate(AX):
        g = Mesh()
        g.spin((x,0,R),(0,1,0),
               [(-.201,.051),(-.171,.057),(-.139,.073),(-.108,.077),(-.086,.115),(-.045,.128),
                (.039,.128),(.082,.115),(.111,.075),(.147,.070),(.179,.054),(.201,.051)],iron,32)
        for sign in [-1,1]:
            side_axis = (0,sign,0)
            g.spin((x,0,R),side_axis,[(.177,.056),(.182,.062),(.196,.062),(.207,.052)],dark,24)
            if k:
                g.spin((x,0,R),side_axis,[(.203,.048),(.252,.041),(.618,.041),
                                          (.66,.048),(.708,.048)],dark,24)
                for y in [.366,.488,.589,.653]:
                    g.spin((x,0,R),side_axis,[(y-.007,.044),(y-.004,.047),(y+.005,.047),
                                             (y+.008,.044)],iron,24)
            else:
                g.spin((x,0,R),side_axis,[(.195,.048),(.231,.048),(.231,.024),(.705,.024)],iron,20)
                for u,orient in [(.228,1),(.693,-1)]:
                    profile=[(0,.046),(.01,.051)]
                    for j in range(6):
                        radius=.0645-j*.0044
                        profile += [(.016+.014*j,radius),(.021+.014*j,radius),(.028+.014*j,radius-.013)]
                    profile += [(.104,.032),(.114,.032)]
                    g.spin((x,sign*u,R),(0,sign*orient,0),profile,boot,36)
                    g.spin((x,sign*u,R),(0,sign*orient,0),[(.102,.032),(.106,.034),(.112,.034),(.113,.031)],iron,28)
                    g.spin((x,sign*u,R),(0,sign*orient,0),[(.003,.050),(.009,.053)],steel,20)
        end = -1 if k == 0 else 1
        if k != 1:
            g.spin((x,0,R),(end,0,0),[(.065,.100),(.078,.114),(.091,.114),(.092,.101),
                                      (.124,.080),(.138,.045)],dark,32)
            for j in range(10):
                a=j*tau/10
                g.bolt((x+end*.092,.104*cos(a),R+.104*sin(a)),(end,0,0),.009)
        for sign in ([1] if k==0 else ([-1,1] if k==1 else [-1])):
            g.spin((x,0,R),(sign,0,0),[(.065,.092),(.122,.078),(.149,.052),(.179,.051),
                                       (.185,.061),(.196,.061),(.201,.043)],wheelmetal,24)
            for j in range(6):
                a = j*tau/6
                g.bolt((x+sign*.196,.051*cos(a),R+.051*sin(a)),(sign,0,0),.0075)
        g.bolt((x+.022,0,R-.126),down,.015,iron)
        finish(g,axle_names[k]+'桥 ｜ 主减速壳、法兰与'+('等速万向节' if k==0 else '半轴套管'))

    # Two-piece front and tandem prop shafts, with grease seals, yokes and telescopic splines.
    g = Mesh()
    for x1,x2 in [(forward+.195,-.590),(-.345,middle-.195),(middle+.195,tail-.195)]:
        a,b=x1+.052,x2-.052
        g.rod((a,0,R),(b,0,R),.0305,rail,24)
        for x,sign in [(x1,1),(x2,-1)]:
            g.spin((x,0,R),(sign,0,0),[(0,.039),(.012,.043),(.024,.041),(.026,.029),
                                      (.053,.031),(.060,.037),(.099,.037),(.112,.031)],iron,20)
            g.rod((x+sign*.031,-.042,R),(x+sign*.031,.042,R),.017,steel,16)
            g.rod((x+sign*.031,0,R-.043),(x+sign*.031,0,R+.043),.016,steel,16)
        for dx in (.108,.124,.140):
            g.spin((x1,0,R),long_axis,[(dx,.034),(dx+.007,.034)],steel,16)
    g.box((-.472,0,.381),(.261,.224,.131),iron)
    for j in range(7):
        g.box((-.564+j*.030,0,.311),(.012,.191,.016),steel)
    for s,side in sides:
        g.box((-.474,s*.174,.392),(.118,.171,.052),dark)
    finish(g,'中央分动箱与两段传动轴 ｜ 十字节及花键防尘套')

    # Front double-wishbone suspension. The line through both ball joints is the animated kingpin.
    for s,side in sides:
        x=forward
        g = Mesh()
        for level,z0,z1,spread,arm_width in [('下',.307,.257,.209,.071),('上',.512,.480,.157,.050)]:
            for sign in [-1,1]:
                xx=x+sign*spread
                g.box((xx,s*.287,(.553+z0)*.5),(.062,.064,.56-z0),dark)
                # The arm narrows before reaching the full-lock wheel envelope.
                sections = []
                for y,spread_x,h,width,depth in [(.307,spread,z0,arm_width,.043),
                        (.483,.124 if level=="下" else .110,z0+(z1-z0)*.40,arm_width*.88,.043),
                        (.609,.041,z0+(z1-z0)*.73,arm_width*.68,.038),
                        (pin_y-.014,.010,z1,arm_width*.58,.033)]:
                    sections.append([(x+sign*spread_x+i*width*.5,s*y,h+j*depth*.5)
                                     for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]])
                g.loft(sections,steel if sign==-1 else iron)
                if level=='下':
                    g.sweep([(xx,s*.315,z0-.018),(x+sign*.111,s*.483,z0+(z1-z0)*.4-.016),
                             (x+sign*.041,s*.609,z0+(z1-z0)*.73-.015),
                             (x+sign*.01,s*.706,z1-.011)],.006,steel,.028,8)
            g.box((x,s*(pin_y-.037),z1),(.083,.097,.034),iron)
        finish(g,side+'前悬 ｜ 上下三角叉臂及车架耳座',.0015)
        g=Mesh()
        for z0,z1,spread in [(.307,.257,.209),(.512,.480,.157)]:
            for sign in [-1,1]:
                bushing(g,(x+sign*spread,s*.300,z0),long_axis,.080,.038)
            g.spin((x,s*pin_y,z1),up,[(-.027,.019),(-.016,.036),
                                       (.011,.035),(.022,.023)],dark,20)
            g.bolt((x,s*pin_y,z1-.026),down,.015,steel)
        finish(g,side+'前悬 ｜ 双球头与摆臂衬套')
        g=Mesh()
        for sign in [-1,1]:
            strut(g,(x,s*pin_y,R+sign*.043),(x,s*pin_y,R+(.088 if sign>0 else -.135)),.048,.045,iron)
        g.spin((x,0,R),(0,s,0),[(.684,.048),(.731,.067),(.767,.067),(.786,.073),(.801,.073)],iron,24)
        finish(g,side+'前转向节 ｜ 上下主销座',.002,pivots[s])

    # Rear axle longitudinal location is set by paired trailing links on upper/lower ears.
    for k in [1,2]:
        x=AX[k]
        toward=1 if k==1 else -1
        g=Mesh()
        for s,side in sides:
            for side_y, axle_z, mount_z in [(.416,.331,.397),(.252,.448,.500)]:
                a=(x+toward*.035,s*side_y,axle_z)
                b=(x+toward*.368,s*(side_y-.027),mount_z)
                g.rod(a,b,.024 if axle_z<.38 else .018,iron,16)
                for p in [a,b]:bushing(g,p,(0,1,0),.057,.031)
                g.box((a[0],a[1],(axle_z+R)/2),(.047,.046,abs(axle_z-R)+.023),dark)
                g.box((b[0],b[1],(mount_z+.555)/2),(.061,.052,.573-mount_z),dark)
                g.box((b[0],s*.316,.541),(.071,.198,.035),rail)
            g.box((x,s*.518,.441),(.121,.117,.032),iron)
            # U-bolts wrap the axle tube below the spring perch.
            for j in [-1,1]:
                y=s*(.518+j*.035)
                g.sweep([(x-.048,y,.467),(x-.048,y,.343),(x+.048,y,.343),(x+.048,y,.467)],
                        .006,steel,.041,8)
                for off in [-.048,.048]:
                    g.bolt((x+off,y,.458),up,.010)
        finish(g,axle_names[k]+'桥 ｜ 上下纵向推力杆、吊耳与骑马螺栓')

    # Coilovers are seated between upper crosshead and either the front A-arm or rear axle perch.
    for k,x in enumerate(AX):
        for s,side in sides:
            label = side+axle_names[k]+'悬架'
            if k==0:
                foot = V((x-.107,s*.477,.537))
                crown = V((x-.150,s*.458,.836))
            else:
                foot = V((x,s*.518,.465))
                crown = V((x+.061,s*.500,.815))
            vec = crown-foot
            length = vec.length
            u,v,axis = axes(vec)
            g=Mesh()
            g.box((crown.x,s*.434,.846),(.137,.349,.047),dark)
            for sign in [-1,1]:
                g.box((crown.x+sign*.047,crown.y,.824),(.014,.082,.072),iron)
            if k: strut(g,(crown.x,s*.334,.648),(crown.x,s*.475,.842),.073,.044,iron)
            if k==0:
                strut(g,(x-.124,s*.399,.503),foot,.060,.041,dark)
                for offset in (-.038,.038):
                    strut(g,(x-.107+offset,s*.477,.499),foot+V((offset,0,.003)),.013,.053,iron)
            finish(g,label+' ｜ 横梁上座与叉耳',.003)
            g=Mesh()
            bushing(g,foot,long_axis,.071,.027)
            bushing(g,crown,long_axis,.083,.028)
            g.spin(foot,axis,[(.008,.019),(.031,.019),(.037,.034),(.049,.036),(.059,.032),
                              (length*.50,.029),(length*.55,.027)],rail,24)
            g.rod(foot+vec*.53,foot+vec*.97,.014,bright,20)
            g.spin(crown,-axis,[(.018,.018),(.032,.035),(.056,.035),(.065,.029),
                                (.085,.027),(.091,.018)],seal,24)
            for a,d in [(foot,axis),(crown,-axis)]:
                g.spin(a,d,[(.037,.033),(.042,.060),(.048,.063),(.055,.061),
                            (.055,.055),(.050,.049),(.050,.031)],iron,32,True,True)
            for j in range(4):
                h=.061+j*.013
                g.spin(foot,axis,[(h,.038),(h+.004,.038)],steel,20)
            finish(g,label+' ｜ 减振筒、活塞杆与弹簧座')
            g=Mesh()
            points=[]
            turns=6 if k==0 else 6
            # Close-wound end coils sit flat in their seats.
            for j in range(turns*20+1):
                t=j/(turns*20)
                angle=t*tau*turns
                pitch=(t-math.sin(t*tau)*.39/tau)
                height=.059+(length-.118)*pitch
                points.append(foot+axis*height+.049*(u*cos(angle)+v*sin(angle)))
            g.tube(points,.0072 if k==0 else .0087,yellow,14)
            finish(g,label+' ｜ 黄色螺旋弹簧')

    # Real discs and hats rotate with the wheel. Calipers and their brackets follow only the knuckle.
    for k,x in enumerate(AX):
        for s,side in sides:
            axis=(0,s,0)
            g=Mesh()
            g.spin((x,0,R),axis,[(.733,.048),(.750,.054),(.799,.062),(.824,.077),
                                  (.866,.080),(.883,.066)],wheelmetal,32)
            for base in [.808,.825]:
                g.spin((x,0,R),axis,[(base,.069),(base,.146),(base+.002,.148),
                                      (base+.008,.148),(base+.010,.146),(base+.010,.069)],steel,40,True,True)
            g.spin((x,0,R),axis,[(.817,.068),(.817,.135),(.826,.135),(.826,.068)],rail,40,True,True)
            for j in range(8):
                a=j*tau/8
                g.bolt((x+.065*cos(a),s*.811,R+.065*sin(a)),(0,-s,0),.008,iron)
            finish(g,side+axle_names[k]+'轮 ｜ 通风制动盘与轮毂轴承',0,hubs[k,s])
            g=Mesh()
            # Split caliper jaws embrace both sides of the disc, joined above its outer edge.
            for y in [.791,.848]:
                g.box((x+.118,s*y,R),(.052,.025,.101),iron)
            g.box((x+.151,s*.820,R),(.018,.078,.099),iron)
            strut(g,(x+.017,s*.743,R),(x+.123,s*.785,R),.034,.036,rail)
            for dz in [-.029,.029]:
                g.bolt((x+.116,s*.776,R+dz),(0,-s,0),.010)
            finish(g,side+axle_names[k]+'轮 ｜ 制动卡钳与支座',.00065,pivots[s] if k==0 else root)

    # Hydraulic and electrical lines follow the inside wall of the longitudinal beams.
    for s,side in sides:
        g=Mesh()
        for n,(offset,rad,m) in enumerate([(.253,.008,seal),(.231,.005,steel)]):
            pts=[(-1.477,s*offset,.563),(-.882,s*offset,.561),(-.621,s*offset,.367),
                 (-.042,s*offset,.367),(.246,s*offset,.536),(1.490,s*offset,.536)]
            g.sweep(pts,rad,m,.062,10)
            for x,z in [(-1.218,.562),(-.970,.561),(.395,.536),(.676,.536),
                        (1.095,.536),(1.352,.536)]:
                g.box((x,s*.255,z+.012),(.016,.065,.007),iron)
                g.spin((x,s*offset,z),long_axis,[(-.008,rad+.003),(.008,rad+.003)],iron,12)
        for x in AX[1:]:
            g.sweep([(x,s*.237,.536),(x-.091,s*.239,.49),(x-.077,s*.245,.41),
                     (x-.047,s*.327,.407),(x-.051,s*.60,.405),(x,s*.69,.42),
                     (x+.088,s*.761,.414),(x+.117,s*.779,.414)],.0065,seal,.027,10)
            for y in [.311,.591]:
                g.spin((x-.05,s*y,.406),(0,s,0),[(-.009,.009),(.009,.009)],steel,12)
        finish(g,side+'底盘 ｜ 制动软管、线束夹与回路管')

    # Front steering bridge behind the differential, with concertina rack gaiters.
    g=Mesh()
    x=forward+.129
    g.spin((x,0,.446),(0,1,0),[(-.3,.027),(-.176,.029),(-.155,.043),(.150,.043),
                                (.175,.031),(.296,.031)],iron,24)
    for s,side in sides:
        g.box((x,s*.226,.493),(.048,.061,.104),dark)
        g.rod((x,s*.269,.446),(x-.047,s*.682,.432),.013,steel,16)
        profile=[(.255,.029)]
        for j in range(6):
            a=.261+j*.015
            profile.extend([(a,.037),(a+.006,.037),(a+.012,.023)])
        profile.append((.363,.016))
        g.spin((x,0,.446),(0,s,0),profile,seal,20)
        # Tie rod enters a spherical boot at the inner end of the steering arm.
        g.spin((x-.047,s*.657,.432),(0,s,0),[(0,.023),(.017,.027),(.046,.025)],seal,16)
        g.rod((x-.044,s*.692,.432),(forward,s*pin_y,.432),.018,iron,16)
    finish(g,'前转向桥 ｜ 齿条套筒、防尘褶套与拉杆')

assemble_running_gear()
