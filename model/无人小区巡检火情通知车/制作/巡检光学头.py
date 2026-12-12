"""多目巡检云台、俯仰叉架、补光器。"""
def replace_camera():
    # Keep the original pan and tilt controls, renewing their mounted hardware.
    for o in list(equip.objects):
        if o.type=='MESH' and (o.parent in (pan,tilt) or o.name.startswith(('云台 ｜ 固定法兰','车顶 ｜ 双排工作灯'))):
            origins.pop(o,None)
            bpy.data.objects.remove(o,do_unlink=True)
    px=-.182
    centre=V((px,0,1.96))
    front_axis=V((-1,0,0))
    up=V((0,0,1))
    eyeglass=material('光阑 ｜ 黑色滤镜','080b0e',.19,.56,.22)
    blue=material('镜片 ｜ 多层绿膜','09262f',.13,.68,.30)
    purple=material('镜片 ｜ 多层紫膜','29102c',.14,.69,.29)
    dot=material('状态灯 ｜ 绿','407844',.23,.32,.31,.16)
    def screw(g,p,a,r):
        p=V(p);a=V(a)
        g.spin(p,a,[(-.001,r),(.001,r),(.0015,r*.88)],iron,12)
        g.spin(p,a,[(.0015,r*.54),(.0018,r*.54)],void,6,False)
    def ring(g,base,axis,r,w,h,mat):
        g.spin(base,axis,[(0,r-w),(0,r-.001),(.001,r),(h-.0005,r),(h,r-.0004),(h,r-w),(.001,r-w)],mat,40,True,True)
    def eye(g,point,r,coating):
        n=front_axis;p=V(point)
        ring(g,p,n,r,r*.21,.006,rail)
        ring(g,p+n*.005,n,r*.89,r*.105,.0038,void)
        ring(g,p+n*.005,n,r*.74,r*.064,.0032,iron)
        g.spin(p,n,[(0,.77*r),(.004,.73*r),(.006,.68*r),(.009,.59*r),(.010,.46*r)],coating,56)
        g.spin(p,n,[(.0082,r*.44),(.0095,r*.42),(.0105,r*.34),(.0109,r*.2)],eyeglass,48)
        for i in range(4):
            a=tau*(i+.5)/4
            g.spin(p+n*.006+V((0,.916*r*cos(a),.916*r*sin(a))),n,[(0,.0019),(.0006,.0019)],void,10)
    def casing(g,x,y,z,w,h,L,corner,mat):
        yz=cham_rect(y-w/2,z-h/2,y+w/2,z+h/2,corner)
        g.loft([[(x+t,yy,zz) for yy,zz in shrink(yz,sh)] for t,sh in [(0,.93),(.009,.998),(.017,1),(L-.024,1),(L-.005,.954),(L,.9)]],mat)
    def surround(g,x,outline,inner,t,m):
        end_ring(g,outline,inner,x,-t,m)
    def rainhood(g,x,y,z,w,h,corner):
        # Three-sided pressed sun hood with a return across the top and two folded cheeks.
        contour=[(-w/2,-.28*h),(-w/2,h/2-corner),(-w/2+corner,h/2),(w/2-corner,h/2),(w/2,h/2-corner),(w/2,-.28*h)]
        ribs=[]
        for dy,dz in contour:
            yy=y+dy
            zz=z+dz
            vy=.004*(1 if dy<0 else -1) if abs(dy)>w/2-.0001 else 0
            vz=-.004 if dz>h/2-.0001 else 0
            depth=.011+.041*max(0,(dz/h+.28)/.78)
            ribs.append([(x+.019,yy,zz),(x-depth,yy,zz),(x-depth,yy+vy,zz+vz),(x+.019,yy+vy,zz+vz)])
        g.loft(ribs,rail)
    g=Mesh()
    g.spin((px,0,1.465),up,[(0,.213),(.014,.216),(.022,.207),(.025,.187),(.081,.164),(.087,.160),(.093,.156)],graph,72)
    for j in range(10):
        a=(j+.5)*tau/10
        pt=V((px+.195*cos(a),.195*sin(a),1.487))
        g.bolt(pt,up,.009,iron)
        d=V((cos(a),sin(a),0))
        g.rod(pt-.017*d,pt-.041*d+.056*up,.004,iron,8)
    g.box((px-.183,0,1.515),(.022,.074,.030),dark)
    for y in [-.017,0,.017]:g.spin((px-.195,y,1.514),front_axis,[(0,.004),(.002,.004)],yellow,12)
    g.finish('云台 ｜ 分筋回转台及密封座',equip,bev=.001)
    g=Mesh()
    for h,r,m in [(1.556,.153,seal),(1.561,.155,iron),(1.568,.147,rail),(1.574,.149,steel),(1.579,.144,rail)]:
        g.spin((px,0,h),up,[(-.0005,r),(.0075,r)],m,56)
    g.spin((px,0,1.555),up,[(0,.139),(.027,.139)],rail,56)
    g.spin((px,0,1.58),up,[(0,.138),(.025,.143),(.064,.142),(.075,.136)],graph,56)
    g.loft([[(px+dx,yy,zz) for yy,zz in [(-.177,1.640),(-.101,1.619),(.101,1.619),(.177,1.640),(.177,1.803),(.137,1.793),(.075,1.757),(-.075,1.757),(-.137,1.793),(-.177,1.803)]] for dx in [-.103,.099]],deck)
    for s,sd in sides:
        panel=cham_rect(px-.113,1.648,px+.120,2.025,.024)
        g.prism(flat_side(panel,s,.148),(0,s*.049,0),deck)
        g.prism(flat_side(cham_rect(px-.103,1.663,px+.105,1.744,.009),s,.197),(0,s*.006,0),iron)
        g.prism(flat_side(cham_rect(px-.103,1.750,px+.105,1.928,.008),s,.197),(0,s*.005,0),deck)
        g.spin((px,s*.123,1.96),(0,s,0),[(0,.095),(.019,.105),(.027,.105),(.034,.096)],rail,48)
        g.spin((px,s*.198,1.96),(0,s,0),[(0,.072),(.007,.075),(.016,.075),(.021,.071),(.027,.054)],rail,48)
        for x in [px-.082,px+.082]:
            for z in (1.679,1.729,1.765,1.897):screw(g,(x,s*.203,z),(0,s,0),.0056)
        for z in [1.678,1.775,1.826,1.986]:
            screw(g,(px-.113,s*.171,z),front_axis,.0056)
        g.box((px-.104,s*.171,1.749),(.019,.048,.003),seal)
    g.prism([(px-.104,yy,zz) for yy,zz in [(-.132,1.682),(-.084,1.645),(.084,1.645),(.132,1.682),(.132,1.752),(.078,1.733),(-.078,1.733),(-.132,1.752)]],(-.005,0,0),iron)
    g.finish('云台 ｜ 分体铸铝侧梁与俯仰耳座',equip,pan,.0019)
    g=Mesh()
    x=px-.146;zc=1.986
    casing(g,x,0,zc,.264,.332,.284,.048,graph)
    casing(g,x+.019,0,zc,.267,.334,.009,.047,seal)
    casing(g,x+.224,0,zc,.266,.332,.006,.048,rail)
    g.box((px+.002,0,2.157),(.199,.194,.019),iron)
    g.box((px+.013,0,2.172),(.179,.184,.014),graph)
    for q in [-1,1]:
        g.box((px-.026,.088*q,2.145),(.173,.014,.049),graph)
        for zz in [1.891,2.092]:
            for xx in (px-.043,px+.064):screw(g,(xx,.132*q,zz),(0,q,0),.005)
    g.finish('主摄 ｜ 双通道密封机箱和顶盖',equip,tilt,.002)
    g=Mesh()
    front_yz=cham_rect(-.111,1.846,.111,2.126,.031)
    end_plate('主摄 ｜ 磨砂压板',front_yz,x,-.006,deck,equip,tilt,.002)
    surround(g,x-.002,shrink(front_yz,1.042),shrink(front_yz,.987),.010,rail)
    rainhood(g,x-.005,0,zc,.251,.315,.044)
    eye(g,(x-.006,0,2.052),.055,purple)
    slot=cham_rect(-.079,1.875,.079,1.965,.014)
    end_plate('热像通道 ｜ 下沉式深色矩形遮片',slot,x-.006,-.003,eyeglass,equip,tilt,.002)
    surround(g,x-.007,shrink(slot,1.045),shrink(slot,.976),.004,rail)
    eye(g,(x-.009,-.031,1.917),.036,purple)
    for dy in [-1,1]:
        for zz in (1.890,1.963,2.045,2.089):screw(g,(x-.007,.092*dy,zz),front_axis,.0055)
        screw(g,(x-.007,.069*dy,2.112),front_axis,.005)
        screw(g,(x-.007,.069*dy,1.86),front_axis,.005)
    g.finish('主摄 ｜ 同心镜圈、矩形热像窗与折边遮光罩',equip,tilt,.0007)
    for s,sd in sides:
        x=px-.133;y=s*.292;z=1.979
        g=Mesh()
        casing(g,x,y,z,.159,.207,.261,.025,graph)
        casing(g,x+.023,y,z,.161,.209,.005,.026,seal)
        casing(g,x+.215,y,z,.160,.208,.005,.025,rail)
        side_plate(sd+'广角头 ｜ 铝合金侧封板',cham_rect(x+.041,z-.069,x+.237,z+.069,.012),s,.371,.004,deck,equip,tilt,.0015)
        for xx in [x+.051,x+.134,x+.225]:
            for zz in (z-.060,z+.060):screw(g,(xx,s*.375,zz),(0,s,0),.004)
        mask=cham_rect(y-.069,z-.092,y+.069,z+.092,.020)
        end_plate(sd+'广角头 ｜ 前密封圈',mask,x,-.005,rail,equip,tilt,.002)
        surround(g,x-.002,shrink(mask,1.034),shrink(mask,.966),.005,dark)
        rainhood(g,x-.003,y,z,.152,.201,.025)
        if s==-1:
            eye(g,(x-.006,y,z+.027),.049,blue)
            g.spin((x-.006,y+.030,z-.047),front_axis,[(0,.017),(.003,.018),(.008,.016)],steel,24)
            g.spin((x-.014,y+.030,z-.047),front_axis,[(0,.011),(.002,.010)],dot,24)
            screw(g,(x-.005,y-.021,z-.049),front_axis,.009)
        else:
            eye(g,(x-.006,y,z+.040),.035,purple)
            eye(g,(x-.006,y,z-.039),.035,blue)
        for a in [-1,1]:
            for b in [-1,1]:screw(g,(x-.006,y+a*.049,z+b*.074),front_axis,.0041)
        g.finish(sd+'广角头 ｜ 镜筒、遮雨沿及压板螺钉',equip,tilt,.0007)
        g=Mesh()
        p=V((x+.260,y,z-.029))
        g.spin(p,(1,0,0),[(0,.014),(.018,.015)],iron,8,False)
        corrugated(g,[p+V((.016,0,0)),p+V((.155,0,-.006)),V((.072,s*.358,1.886)),V((.03,s*.238,1.688))],.009,seal,66)
        g.spin((.03,s*.238,1.467),up,[(0,.021),(.022,.020),(.027,.014)],iron,12)
        g.sweep([(.03,s*.238,1.689),(.008,s*.216,1.628),(.03,s*.238,1.482)],.008,seal,.045,12)
        g.finish(sd+'广角头 ｜ 波纹信号线与尾封',equip,pan)
    # Two rows of reflector cups and a folded mounting bracket on the windscreen slope.
    x=-.70;z=roof_z(x)+.084
    g=Mesh()
    g.box((x+.014,0,z-.050),(.108,.366,.008),rail)
    g.box((x+.011,0,z),(.074,.326,.075),rail)
    g.box((x-.028,0,z),(.007,.304,.057),void)
    for s in [-1,1]:
        g.prism(flat_side([(x-.046,z-.053),(x+.090,z-.053),(x+.053,z+.023),(x-.008,z+.027)],s,.166),(0,s*.006,0),iron)
        g.spin((x+.007,s*.162,z),(0,s,0),[(0,.022),(.015,.025),(.019,.022)],rail,24)
        g.spin((x+.007,s*.182,z),(0,s,0),[(0,.008),(.004,.007)],yellow,6,False)
        g.box((x+.014,s*.128,z-.067),(.077,.028,.032),iron)
    for j in range(16):
        for sign in [-1,1]:
            p=V((x-.032,(j-7.5)*.018, z+.0117*sign))
            ring(g,p,front_axis,.0088,.004,.005,steel)
            g.spin(p,front_axis,[(0,.005),(.004,.0045),(.005,.0031)],white,10)
    g.finish('横排补光灯 ｜ 双列反光杯与俯仰基座',equip,bev=.00065)
replace_camera()
