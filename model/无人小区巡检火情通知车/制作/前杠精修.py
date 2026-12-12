"""前防撞架按实物的套管、立板、辅助灯和牵引座分件装配。"""
def rebuild_nose_frame():
    for name in ['前防撞杠 ｜ 环抱钢管与四眼辅助灯','牵引绞盘 ｜ 卷筒、导绳器与红色拖带']:
        obj = bpy.data.objects.get(name)
        if obj:
            origins.pop(obj,None)
            data=obj.data
            bpy.data.objects.remove(obj,do_unlink=True)
            if not data.users:
                bpy.data.meshes.remove(data)
    towpaint=material('救援红 · 铸钢卸扣粉末面漆','891722',.39,.51,.12)
    xnose=-1.886
    main_width=.374
    top_z=.720
    foot_z=.463
    front_axis=(-1,0,0)
    def panel(g, outline, x, depth, mat):
        g.prism([(x,y,z) for y,z in outline],(depth,0,0),mat)
    def capscrew(g,p,axis,r):
        a=V(axis)
        g.spin(p,a,[(-.002,r*1.36),(.001,r*1.39),(.003,r*1.26)],void,20)
        g.spin(p,a,[(.003,r),(.007,r),(.008,r*.84)],wheelmetal,12)
        g.spin(V(p)+a*.008,a,[(0,r*.55),(.001,r*.53)],void,6,False)
    def finish(g,name,edge=0):
        obj=g.finish(name,front,bev=edge)
        if edge:
            mod=obj.modifiers.get('加工圆角')
            mod.segments=2
            for _ in range(6):
                if smallest_triangle(obj)>1e-12:
                    break
                mod.width*=.60
        return obj

    # Paired tubular hoops with a continuous dog-leg at the outside and separate clamping shells.
    g=Mesh()
    for z in [foot_z,top_z]:
        g.rod((xnose,-.385,z),(xnose,.385,z),.0265,rail,32)
        for y in [-.238,0,.238]:
            g.spin((xnose,y,z),(0,1,0),[(-.008,.030),(-.005,.0307),(.005,.0307),(.008,.030)],wheelmetal,24)
    for s,side in sides:
        pts=[(xnose,s*.370,top_z),(xnose,s*.469,top_z),(-1.842,s*.694,.754),
             (-1.821,s*.790,.758),(-1.812,s*.821,.755),(-1.806,s*.850,.746),(-1.802,s*.873,.731),(-1.800,s*.886,.710),(-1.799,s*.889,.690),
             (-1.799,s*.889,.570),(-1.802,s*.886,.547),(-1.807,s*.873,.527),(-1.816,s*.852,.512),(-1.828,s*.816,.501),
             (-1.858,s*.653,.468),(xnose,s*.492,foot_z),(xnose,s*.370,foot_z)]
        g.sweep(pts,.026,rail,.086,32)
        for z in [foot_z,top_z]:
            g.spin((xnose,s*main_width,z),(0,s,0),
                   [(-.062,.029),(-.057,.035),(-.048,.037),(.048,.037),(.057,.035),(.061,.029)],iron,24)
        for col_z in [.454,.728]:
            g.sweep([(-1.821,s*.778,col_z+.026),(-1.750,s*.734,col_z+.004),
                     (-1.671,s*.637,col_z+.007),(-1.669,s*.533,col_z+.007)],.019,rail,.051,16)
    finish(g,'前防撞杠 ｜ 两侧整弯护管与三段接套')
    for s,side in sides:
        g=Mesh()
        profile=[(-1.926,.459),(-1.926,.713),(-1.917,.748),(-1.886,.771),
                 (-1.832,.769),(-1.801,.736),(-1.779,.599),(-1.786,.464),
                 (-1.809,.412),(-1.838,.377),(-1.875,.377),(-1.905,.412)]
        g.prism([(x,s*.342,z) for x,z in profile],(0,s*.064,0),iron)
        g.box((-1.721,s*.371,.469),(.262,.069,.082),dark)
        g.box((-1.727,s*.369,.690),(.197,.063,.048),rail)
        for x,z in [(-1.913,.514),(-1.913,.676)]:
            g.box((x,s*.374,z),(.028,.070,.042),rail)
        finish(g,side+'前杠 ｜ 弓形双管压板与防撞梁连接座',.0041)
        g=Mesh()
        for z in [.509,.673]:
            capscrew(g,(-1.927,s*.374,z),front_axis,.0145)
        for z in [.482,.623,.701]:
            capscrew(g,(-1.865,s*.408,z),(0,s,0),.009)
        for y in [.326,.423]:
            for z in [foot_z,top_z]:
                g.spin((xnose,s*y,z),(0,s,0),[(-.003,.036),(.003,.0365)],wheelmetal,20)
        finish(g,side+'护杠 ｜ 发黑内六角压紧螺栓与卡环')

        # Die-cast worklamp housings bolt to the triangular side gusset, fins run along the body.
        yc=s*.617
        zc=.590
        g=Mesh()
        g.loft([[(-1.837,s*.484,.480),(-1.837,s*.686,.479),(-1.837,s*.695,.498),(-1.837,s*.484,.503)],
                [(-1.697,s*.460,.388),(-1.697,s*.645,.410),(-1.697,s*.667,.496),(-1.697,s*.447,.529)]],rail)
        g.box((-1.735,yc,.591),(.112,.120,.124),dark)
        g.box((-1.787,yc,.506),(.104,.084,.047),iron)
        for j in range(6):
            g.box((-1.771+j*.017,yc,.592),(.007,.152,.138),iron)
        yz=cham_rect(yc-.085,zc-.077,yc+.085,zc+.077,.022)
        panel(g,yz,-1.837,.052,rail)
        panel(g,cham_rect(yc-.075,zc-.067,yc+.075,zc+.067,.015),-1.841,.006,seal)
        panel(g,cham_rect(yc-.067,zc-.059,yc+.067,zc+.059,.014),-1.844,.006,wheelmetal)
        finish(g,side+'辅助灯 ｜ 梯形支座、压铸壳与散热肋',.0021)
        g=Mesh()
        for i in [-1,1]:
            for j in [-1,1]:
                p=(-1.844,yc+i*.032,zc+j*.027)
                g.spin(p,front_axis,[(0,.026),(.003,.027),(.006,.024),(.006,.022),(.002,.018)],
                       bright,24,True,True)
                g.spin(p,front_axis,[(.001,.019),(.004,.021),(.007,.019),(.009,.013)],
                       white,24)
                capscrew(g,(-1.838,yc+i*.071,zc+j*.062),front_axis,.0041)
        g.sweep([(-1.714,yc,.575),(-1.685,yc,.559),(-1.671,s*.566,.528),
                 (-1.679,s*.444,.531)],.008,seal,.020)
        capscrew(g,(-1.785,yc+s*.045,.505),(0,s,0),.009)
        finish(g,side+'辅助灯 ｜ 四单元聚光杯与防水接头')
        # Bow shackles with transverse pin, asymmetric head and threaded nut.
        g=Mesh()
        g.prism([(-1.898,s*.442,.433),(-1.902,s*.442,.382),(-1.883,s*.442,.350),
                 (-1.844,s*.442,.349),(-1.818,s*.442,.389),(-1.812,s*.442,.435)],
                (0,s*.065,0),rail)
        g.box((-1.842,s*.447,.433),(.084,.129,.046),rail)
        finish(g,side+'前拖耳 ｜ 加强焊接座',.004)
        g=Mesh()
        y0=s*.473
        for j in [-1,1]:
            g.spin((-1.874,y0+j*.037,.388),(0,j,0),[(-.006,.020),(.011,.021),(.016,.019)],towpaint,20)
        g.spin((-1.874,y0,.388),(0,s,0),[(-.058,.012),(.054,.012),(.055,.016),(.063,.016)],steel,16)
        g.spin((-1.874,y0,.388),(0,-s,0),[(.053,.015),(.060,.015)],wheelmetal,6,False)
        g.sweep([(-1.875,y0-.041,.385),(-1.887,y0-.038,.350),(-1.893,y0-.043,.326),
                 (-1.894,y0-.028,.306),(-1.895,y0,.297),(-1.894,y0+.028,.306),
                 (-1.893,y0+.043,.326),(-1.887,y0+.038,.350),(-1.875,y0+.041,.385)],.011,towpaint,.036,16)
        finish(g,side+'前拖耳 ｜ 弓形卸扣、螺纹横销与止退螺母')

    g=Mesh()
    g.box((-1.719,0,.475),(.193,.758,.043),dark)
    g.box((-1.723,0,.675),(.158,.727,.035),dark)
    for s,side in sides:
        g.box((-1.765,s*.304,.585),(.089,.092,.151),rail)
        g.box((-1.756,s*.182,.565),(.151,.043,.147),iron)
    finish(g,'前绞盘 ｜ 缸座与承托横板',.005)
    g=Mesh()
    drum=(-1.774,0,.588)
    for s,side in sides:
        g.spin(drum,(0,s,0),[(.135,.053),(.141,.075),(.149,.078),(.162,.078),(.164,.062),
                            (.201,.060),(.219,.068),(.264,.068),(.270,.059),(.312,.058)],rail,32)
        for y0 in [.154,.223,.250]:
            g.spin(drum,(0,s,0),[(y0,.070),(y0+.007,.073)],iron,24)
    g.spin(drum,(0,1,0),[(-.147,.039),(.147,.039)],iron,32)
    points=[]
    for i in range(24*20+1):
        a=i*tau/20
        points.append((drum[0]-.042*cos(a),-.133+i*.266/(24*20),drum[2]+.042*sin(a)))
    g.tube(points,.0053,wheelmetal,10)
    finish(g,'前绞盘 ｜ 减速端盖、绳鼓与螺旋钢缆')
    # Fairlead with rounded corners and a rolled inside lip.
    g=Mesh()
    for xc,r in [(-1.841,.016),(-1.857,.012)]:
        pts=[(xc,0,.517),(xc,-.176,.517),(xc,-.206,.535),(xc,-.206,.631),
             (xc,-.178,.657),(xc,.178,.657),(xc,.206,.631),(xc,.206,.535),
             (xc,.176,.517),(xc,0,.517)]
        g.sweep(pts,r,rail,.037,16)
    for s,side in sides:
        g.spin((-1.835,s*.170,.587),(0,0,1),[(-.052,.013),(.052,.013)],steel,16)
        capscrew(g,(-1.858,s*.210,.582),front_axis,.012)
    g.rod((-1.842,-.159,.527),(-1.842,.159,.527),.010,bright,20)
    g.sweep([(-1.809,.068,.587),(-1.865,.068,.569),(-1.872,.068,.536)],.008,steel,.018,12)
    g.sweep([(-1.870,.061,.558),(-1.895,.046,.543),(-1.901,.050,.518),
             (-1.905,.087,.517),(-1.894,.087,.542),(-1.874,.078,.559)],.0065,red,.012,10)
    finish(g,'前绞盘 ｜ 导绳环、限位辊与连接环')
    g=Mesh()
    strap=[(-1.893,.520,.068),(-1.913,.506,.067),(-1.922,.477,.066),(-1.922,.442,.065),
           (-1.919,.375,.062),(-1.916,.337,.064)]
    g.loft([[(x-.002,y-.014,z),(x-.002,y+.014,z),(x+.002,y+.014,z),(x+.002,y-.014,z)]
            for x,z,y in strap],red)
    for side in [-1,1]:
        g.tube([(x-.002,y+side*.010,z) for x,z,y in strap],.00075,ruby,6)
    g.box((-.0-1.921,.064,.356),(.002,.027,.006),ruby)
    finish(g,'绞盘带 ｜ 红色双缝线牵引带')
    # Keep the intake behind the lower bumper shaded without obstructing the silver guard.
    g=Mesh()
    g.box((-1.813,0,.412),(.035,.697,.061),void)
    for i in range(31):
        y=-.315+i*.021
        g.box((-1.834,y,.412),(.009,.008,.050),rail)
    finish(g,'下进气窗 ｜ 细密竖向格栅',.001)

rebuild_nose_frame()
