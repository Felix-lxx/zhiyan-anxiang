"""沿前盖各工位断面成形的导风罩、嵌入式金属网及压紧锁扣。"""
def fit_intake():
    for obj in list(hull.objects):
        if obj.name.startswith(('机盖前缘 ｜ 冲压进风口','前机盖 ｜ 周向密封条','前机盖 ｜ 中央可拆板')) or '机盖快拆扣' in obj.name:
            origins.pop(obj,None)
            bpy.data.objects.remove(obj,do_unlink=True)

    def deck_point(x,y,h=0):
        return V((x,y,roof_z(x)+.021+h))

    def deck_normal(x):
        slope=(roof_z(x+.001)-roof_z(x-.001))/.002
        return V((-slope,0,1)).normalized()

    def folded_plate(name,x0,x1,w,h,t,mat):
        xs=[x0,x0+.025]+[a[0] for a in stations if x0+.025<a[0]<x1-.025]+[x1-.025,x1]
        sections=[]
        for x in xs:
            width=w-.025 if x in (x0,x1) else w
            sections.append([deck_point(x,y,level) for y,level in [(-width,h),(width,h),(width,h+t),(-width,h+t)]])
        g=Mesh()
        g.loft(sections,mat)
        g.finish(name,hull,bev=.0014)

    folded_plate('前机盖 ｜ 周向密封条',-1.650,-.687,.398,-.0215,.010,seal)
    folded_plate('前机盖 ｜ 中央可拆板',-1.642,-.697,.391,-.012,.012,deck)
    # Each section returns down the inner wall. The open mouth includes a narrow mounting flange.
    duct=Mesh()
    hood=[]
    for x,foot,lip,h,rake in [(-1.496,.216,.181,.067,.037),(-1.466,.213,.179,.061,.026),
                              (-1.402,.204,.172,.045,.014),(-1.316,.188,.162,.021,.005),
                              (-1.251,.174,.152,.008,0)]:
        bottom=deck_point(x,0).z
        top=deck_point(x+rake,0,h).z
        section=[(x,-foot-.012,bottom-.001),(x,-foot,bottom-.001),
                 (x+rake,-lip,top-.004),(x+rake,-lip+.006,top),(x+rake,lip-.006,top),
                 (x+rake,lip,top-.004),(x,foot,bottom-.001),(x,foot+.012,bottom-.001),
                 (x,foot+.012,bottom+.003),(x,foot+.003,bottom+.003),
                 (x+rake,lip+.004,top-.001),(x+rake,lip-.005,top+.004),
                 (x+rake,-lip+.005,top+.004),(x+rake,-lip-.004,top-.001),
                 (x,-foot-.003,bottom+.003),(x,-foot-.012,bottom+.003)]
        hood.append(section)
    duct.loft(hood,deck,[deck,graph,graph,graph,graph,graph,deck,deck,deck,deck,deck,deck,deck,deck,deck,deck])
    duct.finish('机盖导风罩 ｜ 内翻边与两侧压脚',hull,bev=.00065)
    # Set the expanded metal face inside the hood. Clipped diagonal runs follow the trapezoidal opening.
    grille_x=-1.427
    z0=deck_point(grille_x,0,-.001).z
    z1=z0+.052
    grille=Mesh()
    grille.prism([(grille_x+.005,y,z) for y,z in [(-.199,z0),(.199,z0),(.173,z1),(-.173,z1)]],(.005,0,0),void)
    grille.rod((grille_x,-.195,z0+.003),(grille_x,.195,z0+.003),.003,rail,10)
    grille.rod((grille_x,-.175,z1-.002),(grille_x,.175,z1-.002),.0025,rail,10)
    for sign in (-1,1):
        for j in range(-19,20):
            start=j*.013
            # y=start+sign*1.12*h, |y|<=.197-.46*h
            lo,hi=0,.052
            for side in (-1,1):
                slope=side*sign*1.12+.46
                boundary=(.197-side*start)/slope
                if slope>0:hi=min(hi,boundary)
                else:lo=max(lo,boundary)
            if hi-lo<.002:continue
            a,b=[(grille_x+sign*.00073,start+sign*1.12*h,z0+h) for h in (lo,hi)]
            grille.rod(a,b,.00091,rail if sign==-1 else iron,6)
    grille.finish('进风口 ｜ 内凹菱形不锈钢网与消光背衬',hull)
    # Low-profile over-centre latches on the four reinforced pads.
    for sign,side in sides:
        for x,label in [(-1.561,'前'),(-.948,'后')]:
            y=sign*.342
            n=deck_normal(x)
            axis=V((0,1,0))
            along=axis.cross(n)
            def at(u,v,h):
                return deck_point(x,y)+along*u+axis*v+n*h
            pad=Mesh()
            for length,width,r,level,thickness,mat in [(.113,.056,.011,-.0015,.006,seal),(.103,.049,.009,.004,.005,iron)]:
                pad.prism([at(u,v,level) for u,v in cham_rect(-length/2,-width/2,length/2,width/2,r)],n*thickness,mat)
            for j in (-1,1):
                pad.bolt(at(j*.041,0,.009),n,.0055,steel)
                pad.prism([at(u,j*.019,h) for u,h in [(-.033,.007),(.022,.007),(.030,.015),(.023,.022),(-.024,.024),(-.034,.017)]],axis*j*.005,rail)
            pad.rod(at(.023,-.028,.016),at(.023,.028,.016),.0045,steel,12)
            pad.finish(side+label+'机盖锁 ｜ 橡胶垫与压座',hull,bev=.00045)
            latch=Mesh()
            latch.prism([at(u,-.014,h) for u,h in [(-.030,.013),(.017,.013),(.026,.017),(.025,.024),(.009,.029),(-.023,.027),(-.032,.023)]],axis*.028,rail)
            latch.sweep([at(.023,-.017,.016),at(.006,-.018,.029),at(-.035,-.017,.026),
                         at(-.041,-.015,.017),at(-.041,.015,.017),at(-.035,.017,.026),
                         at(.006,.018,.029),at(.023,.017,.016)],.0027,steel,.008,10)
            latch.finish(side+label+'机盖锁 ｜ 折叠扣环与锁舌',hull,bev=.0004,origin=at(.023,0,.016))
    hardware=Mesh()
    for sign,side in sides:
        for x in (-1.461,-1.296,-1.134,-.817,-.742):
            hardware.bolt(deck_point(x,sign*.371),deck_normal(x),.0056,iron)
        for x,y in [(-1.475,.217),(-1.361,.204),(-1.281,.186)]:
            hardware.bolt(deck_point(x,sign*y,.003),deck_normal(x),.004,steel)
    centre=deck_point(-1.594,0)
    n=deck_normal(-1.594)
    hardware.spin(centre,n,[(-.001,.035),(.001,.036),(.003,.032)],iron,32)
    hardware.spin(centre,n,[(.003,.026),(.005,.025)],rail,32)
    hardware.spin(centre,n,[(.005,.020),(.006,.018)],steel,24)
    hardware.rod(centre+n*.006+V((0,-.010,0)),centre+n*.006+V((0,.010,0)),.0017,void,8)
    hardware.finish('机盖 ｜ 周边沉头螺钉与中心锁芯',hull)
fit_intake()
