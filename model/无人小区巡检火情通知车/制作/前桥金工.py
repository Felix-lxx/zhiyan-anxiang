"""轮端附件、摆臂压边、前梁护底及易触磨部位。"""
def subframe_trim():
    patina=material('前桥 ｜ 边部轻氧化','7b543c',.57,.31)
    patina2=material('前桥 ｜ 漆层破口','585148',.6,.45)
    scuffed=material('拉丝与擦伤处','99958a',.48,.64)
    rr=random.Random(122)
    for o in list(chassis.objects):
        if o.name.startswith(('前下护板','滑板沉座')) or '绞盘架外侧折板' in o.name:
            for v in o.data.vertices:
                p=v.co+origins[o]
                v.co.z+=.082*min(1,max(0,(-p.x-1.359)/.38))*min(1,max(0,(.65-p.z)/.19))
            o.data.update()
    for s,sd in sides:
        # 前摆臂的折边、衬套垫圈、分模筋与细小泥点。
        g=Mesh()
        for off,z0,z1,middle,width in [(.209,.307,.257,.124,.071),(.157,.512,.480,.110,.050)]:
            pt=V((AX[0]-off-.042,s*.300,z0))
            g.spin(pt,(-1,0,0),[(0,.036),(.005,.037),(.007,.032),(.007,.023),(.001,.022)],steel,32,True,True)
            g.spin(pt,(-1,0,0),[(.005,.020),(.009,.021),(.011,.020)],wheelmetal,24)
            g.spin(pt,(-1,0,0),[(.011,.013),(.017,.013),(.019,.011)],steel,6,False)
            g.spin(pt,(-1,0,0),[(.019,.007),(.0195,.0065)],void,6,False)
            path=[(.307,off,z0,width),(.483,middle,z0+(z1-z0)*.40,width*.88),(.609,.041,z0+(z1-z0)*.73,width*.68)]
            for dz in [-.017,.017]:
                g.sweep([(AX[0]-sx-w/2+.0008,s*y,z+dz) for y,sx,z,w in path],.0031,iron,.018,10)
            for idx in [0,1]:
                def point(t):
                    a,b=path[idx:idx+2]
                    y,sx,z,w=[u+(v-u)*t for u,v in zip(a,b)]
                    return V((AX[0]-sx-w/2,s*y,z))
                u=(point(1)-point(0)).normalized()
                normal=V((-abs(u.y),s*u.x,0)).normalized()
                for t in [.20,.78]:
                    g.spin(point(t),normal,[(-.002,.0065),(.0007,.0065),(.0015,.005)],iron,12)
                    g.spin(point(t),normal,[(.0013,.0033),(.0017,.0032)],rail,6,False)
                for j in range(37):
                    p=point(rr.uniform(.07,.97))+V((0,0,rr.uniform(-.016,.016)))
                    size=rr.uniform(.00038,.0020)*rr.choice([.8,1.,1.65])
                    g.spin(p,normal,[(-.0006,size),(.0004,size*.8)],rr.choice([patina,patina2,dust]),6,False)
        g.finish(sd+'前悬 ｜ 翻边压筋、防松垫圈及衬套端塞',chassis)
        # 紧固半轴防尘套的不锈钢箍。
        g=Mesh()
        for y,r in [(.236,.051),(.338,.032),(.582,.032),(.686,.051)]:
            g.spin((AX[0],s*y,R),(0,s,0),[(-.003,r),(-.002,r+.0029),(.003,r+.0029),(.004,r)],steel,32,True,True)
            g.box((AX[0]-r-.001,s*y,R+.005),(.004,.009,.008),iron)
        g.finish(sd+'前桥 ｜ 防尘套束箍',chassis)
        g=Mesh()
        g.loft([[(-1.736,s*y,z) for y,z in [(.475,.426),(.543,.438),(.572,.532),(.567,.573),(.497,.571)]],
                [(-1.672,s*y,z) for y,z in [(.370,.368),(.482,.390),(.579,.545),(.556,.643),(.355,.638)]],
                [(-1.611,s*y,z) for y,z in [(.335,.342),(.420,.345),(.512,.518),(.515,.637),(.337,.644)]]],rail)
        g.finish(sd+'辅助灯座 ｜ 下缘导泥斜板',front,bev=.0038)
    # 冲压护板的五条加强筋，各自带圆角端帽与压印脊。
    g=Mesh()
    for yy in [-.222,-.111,0,.111,.222]:
        g.loft([[ (x+u,yy+v,z+u*.96) for u,v in [(-.003,-.007),(.003,-.007),(.003,.007),(-.003,.007)]]
                for x,z in [(-1.790,.403),(-1.683,.284)]],wheelmetal)
    g.finish('前护底 ｜ 冲压筋保护缘',chassis,bev=.0007)
    for s,sd in sides:
        g=Mesh()
        for t in (.32,.44,.56):
            u=.42
            p=V((-1.823,s*.584,.549+.128*t)).lerp(V((-1.745,s*(.623+.047*t),.518+.198*t)),u)
            g.spin(p,(-.52,s*.85,-.14),[(-.006,.0044),(.001,.0044),(.002,.0036)],iron,10)
        g.finish(sd+'前围 ｜ 护板内六角与侧封条',front)
    # Subtle wear at exposed upper and lower hoop contact surfaces.
    g=Mesh()
    for z,r in [(.763,.0265),(.550,.0265)]:
        for j in range(187):
            y=rr.uniform(-.291,.291)
            a=rr.uniform(-1.28,.63)
            h=rr.uniform(.00035,.0025);w=rr.uniform(.0004,.0035)
            def pipe(angle,dy):
                return (-1.886-r*cos(angle),y+dy,z+.81*r*sin(angle))
            p=pipe(a,0)
            g.prism([p,pipe(a-.026,w),pipe(a+h/r,w*.61),pipe(a+h*.72/r,-w*.23)],
                    (-.00042*cos(a),0,.00042*sin(a)),rr.choice([patina,scuffed,patina2]))
    g.finish('前架 ｜ 管面局部擦碰露底',front)
subframe_trim()
