"""方口扩音器，按正侧两面均有折边的短壳体和下沉安装座制作。"""
def rebuild_pa_horns():
    for obj in list(equip.objects):
        if obj.name[1:] in ('广播扬声器 ｜ U 型座','扩音器 ｜ 调仰转轴','扩音器 ｜ 折角号筒与中心声锥'):
            origins.pop(obj,None)
            bpy.data.objects.remove(obj,do_unlink=True)
    black=material('号筒消光内壁','161519',.58,.10)
    bowl=material('声锥 · 缎面银灰','84827e',.47,.52)
    x0=-.433
    pivot_x=x0+.157
    zc=1.67
    for s,sd in sides:
        y=s*.573
        name=sd+'广播号筒 ｜ '
        pivot=empty(sd+'扩音器 ｜ 调仰转轴',equip,(pivot_x,y,zc),root,.038)
        def section(x,w,h,r):
            return [(x0+x,yy,zz) for yy,zz in cham_rect(y-w/2,zc-h/2,y+w/2,zc+h/2,r)]
        # Sides form a short folded shell up to the driver seam. The throat narrows behind the inner plate.
        profiles=[(.179,.288,.175,.030,graph),(.117,.298,.192,.033,graph),
                  (.008,.331,.235,.034,graph),(.001,.333,.237,.034,iron),
                  (-.001,.331,.235,.034,iron),(-.001,.321,.225,.032,iron),
                  (.002,.319,.223,.031,black),(.112,.285,.178,.030,black),
                  (.155,.242,.145,.027,black),(.173,.221,.132,.025,void)]
        g=Mesh()
        rings=[g.verts(section(x,w,h,r)) for x,w,h,r,m in profiles]
        # Keep the rear cap behind the deepest part of the sound channel.
        g.face(rings[0],graph)
        for i in range(1,len(rings)):g.bridge(rings[i-1],rings[i],profiles[i][-1])
        g.face(rings[-1],black)
        g.finish(name+'折板声道与薄翻边',equip,pivot,.00085)
        # Small return at the back of the enclosure, with a continuous gasket.
        g=Mesh()
        g.loft([section(.178,.290,.179,.032),section(.187,.290,.178,.032),section(.220,.282,.171,.032),section(.228,.271,.158,.030)],graph)
        g.loft([section(.176,.294,.180,.032),section(.181,.293,.180,.032)],seal)
        g.finish(name+'驱动后壳与防水压边',equip,pivot,.0012)
        g=Mesh()
        p=V((x0+.1735,y,zc))
        g.spin(p,(-1,0,0),[(0,.058),(.005,.060),(.010,.058),(.012,.049),(.017,.048),(.021,.040),(.109,.037),(.111,.036),(.1115,.035)],black,56)
        g.spin(p,(-1,0,0),[(.111,.034),(.125,.036),(.130,.0355),(.1315,.034),(.1315,.0315),(.130,.030),(.126,.026),(.122,.022),(.118,.016),(.116,.009),(.115,.004),(.111,.004),(.111,.032)],bowl,56,True,True)
        g.spin(p,(-1,0,0),[(.115,.0048),(.117,.0048)],iron,16)
        g.spin(p,(-1,0,0),[(.117,.003),(.1174,.003)],void,6,False)
        g.finish(name+'黑色回声筒及内凹金属声锥',equip,pivot)
        g=Mesh()
        # Fabricated shelf spanning the break between the flat roof and the angled side.
        g.box((pivot_x,s*.576,1.486),(.181,.365,.008),rail)
        g.box((pivot_x,s*.526,1.475),(.165,.259,.013),dark)
        for dx in [-.069,.069]:
            a=pivot_x+dx
            yz=[(.643,1.482),(.748,1.482),(.706,1.427),(.672,1.469)]
            g.prism([(a,s*t,h) for t,h in yz],(.006,0,0),rail)
        pitch=.207/.163
        def shoulder(t):
            return 1.47-pitch*(t-.67)
        g.prism([(pivot_x+dx,s*t,shoulder(t)+.002) for dx,t in [(-.088,.683),(.088,.683),(.088,.748),(-.088,.748)]],(0,s*.004,.003),iron)
        g.box((pivot_x,s*.745,1.480),(.181,.006,.011),iron)
        for dx in (-.069,.069):
            for py in (.433,.647):g.bolt((pivot_x+dx,s*py,1.490),(0,0,1),.006,steel)
        g.finish(name+'跨车顶折线的双层角托',equip,bev=.0011)
        g=Mesh()
        g.box((pivot_x,y,1.502),(.062,.261,.026),dark)
        g.box((pivot_x,y,1.517),(.067,.289,.007),graph)
        for q in [-1,1]:
            axis=(0,q,0)
            profile=[(pivot_x-.032,1.517),(pivot_x+.032,1.517),(pivot_x+.032,zc+.038),(pivot_x+.025,zc+.043),(pivot_x-.031,zc+.043)]
            g.prism([(x,y+q*.153,z) for x,z in profile],(0,.007*q,0),graph)
            g.box((pivot_x,y+q*.148,1.519),(.064,.022,.008),graph)
            g.spin((pivot_x,y+q*.144,zc),axis,[(0,.029),(.006,.029),(.008,.024),(.018,.024)],rail,36)
            g.spin((pivot_x,y+q*.161,zc),axis,[(0,.023),(.003,.023),(.005,.020),(.009,.020)],iron,32)
            g.spin((pivot_x,y+q*.169,zc),axis,[(0,.014),(.006,.014),(.008,.012)],rail,8,False)
            g.spin((pivot_x,y+q*.177,zc),axis,[(0,.008),(.001,.007)],steel,16)
            g.spin((pivot_x,y+q*.178,zc),axis,[(0,.004),(.0005,.004)],void,6,False)
            g.bolt((pivot_x,y+q*.160,1.550),axis,.0047,iron)
            for zz in [-.064,.064]:
                g.bolt((x0+.047,y+q*.1595,zc+zz),axis,.0046,iron)
            g.bolt((pivot_x,y+q*.126,1.522),(0,0,1),.007,steel)
        g.finish(name+'短臂抱箍和俯仰锁紧螺钉',equip,bev=.00065)
        g=Mesh()
        g.spin((x0+.226,y,zc),(1,0,0),[(0,.043),(.007,.043),(.010,.033),(.013,.033)],iron,32)
        g.spin((x0+.239,y,zc),(1,0,0),[(0,.018),(.017,.018)],rail,6,False)
        foot=V((-.034,y,1.47))
        g.spin(foot,(0,0,1),[(0,.023),(.006,.023),(.009,.017),(.025,.016)],iron,12)
        g.sweep([(x0+.254,y,zc),(-.097,y,zc),(-.034,y,zc-.036),foot+V((0,0,.018))],.009,seal,.062)
        g.finish(name+'引线与车顶密封座',equip)
rebuild_pa_horns()
