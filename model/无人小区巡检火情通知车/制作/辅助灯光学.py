"""四眼辅助灯、翼板示廓灯。压边与透光面按装配顺序分别建网。"""

def auxiliary_optics():
    black_chrome=material('灯具 · 黑铬压边','373d3d',.235,.78,.14)
    recess=material('灯具 · 光室消光壁','161e1f',.39,.21)
    polished=material('灯具 · 高反射镀铝层','909996',.13,.96,.21)
    edge=material('灯具 · 聚碳酸酯抛光缘','839194',.125,.69,.41)
    chip=material('辅助灯 · 高亮芯片','fffcf1',.16,.10,.18,19.7)
    diffuser=material('辅助灯 · 混光透镜','dad6c9',.135,.21,.62,1.28)
    facets=[material('辅助灯 · 反射扇区 '+str(i+1),rgb,.15,.86,.25,em)
            for i,(rgb,em) in enumerate([('918f85',.21),('dad6cb',.62),('727678',.09)])]
    marker_lining=material('侧标灯 · 金属化橙色光室','b04908',.158,.73,.41,.19)
    marker_foil=material('侧标灯 · 琥珀反射棱镜','f68b0c',.185,.43,.47,.75)
    marker_chip=material('侧标灯 · 橙光灯芯','ff9b19',.21,.19,.35,6.9)
    marker_rim=material('侧标灯 · 茶色密封唇','763511',.168,.26,.62,.095)

    def shield(name,h,opacity):
        mat=material(name,h,.088,.23,.55)
        mat.diffuse_color=(*color(h),opacity)
        bs=mat.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Alpha'].default_value=opacity
        bs.inputs['Coat Roughness'].default_value=.105
        mat.surface_render_method='BLENDED'
        mat.use_backface_culling=True
        return mat

    clear=shield('辅助灯 · 抗冲击透明面罩','595b61',.055)
    amber_glass=shield('示廓灯 · 琥珀色凸罩','ff9409',.205)

    def emit(g,label,bevel=0):
        obj=g.finish(label,front,bev=bevel)
        if bevel:
            mod=obj.modifiers.get('加工圆角')
            mod.segments=2
            for _ in range(7):
                if smallest_triangle(obj)>1.e-12:
                    break
                mod.width*=.53
        return obj

    # Local dimensions are half-extents. Keep four equal corner arcs for rounded rims.
    def contour(origin,u,v,axis,w,h,r,depth):
        centre=origin+axis*depth
        out=[]
        for corner,(x,y) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]):
            for j in range(6):
                a=pi/2*(corner+j/5)
                out.append(centre+u*(x*(w-r)+r*cos(a))+v*(y*(h-r)+r*sin(a)))
        return out

    def band(g,base,profile,mats):
        loops=[g.verts(contour(*base,*dims)) for dims in profile]
        for j,path in enumerate(loops):
            g.bridge(path,loops[(j+1)%len(loops)],mats[j])

    def socket(g,p,axis,r):
        g.spin(p,axis,[(-.001,r*1.39),(.0003,r*1.38),(.0007,r*1.13)],recess,16)
        g.spin(p,axis,[(.0005,r),(.0011,r),(.0016,r*.84)],edge,16)
        g.spin(p,axis,[(.00152,r*.56),(.00165,r*.50)],recess,6,False,phase=pi/6)

    for sign,side in sides:
        # Retain the existing lamp carrier, cooling fins, cable and lower lock screw.
        old=bpy.data.objects[side+'辅助灯 ｜ 四单元聚光杯与防水接头']
        bm=bmesh.new()
        bm.from_mesh(old.data)
        front_elements=[v for v in bm.verts if (v.co+origins[old]).x < -1.826]
        bmesh.ops.delete(bm,geom=front_elements,context='VERTS')
        bm.to_mesh(old.data)
        bm.free()
        old.data.update()
        old.name=side+'辅助灯 ｜ 线束及固定螺钉'
        base=V((-1.844,sign*.617,.590))
        xaxis=V((-1,0,0))
        across=V((0,1,0))
        up=V((0,0,1))
        front_plane=base,across,up,xaxis
        trim=Mesh()
        # Three steps separate the powder-coated housing, rolled retaining ring and gasket.
        band(trim,front_plane,[
            (.078,.070,.015,-.0072),(.078,.070,.015,.007),(.0765,.0685,.014,.013),
            (.074,.066,.013,.0155),(.066,.058,.011,.0155),(.064,.056,.010,.0137),
            (.064,.056,.010,-.003),(.067,.059,.012,-.0055)
        ],[black_chrome,rail,black_chrome,black_chrome,edge,recess,recess,seal])
        band(trim,front_plane,[
            (.0641,.0561,.010,.011),(.0641,.0561,.010,.0137),
            (.0629,.0549,.009,.014),(.0615,.0536,.008,.0134),(.0615,.0536,.008,.011)
        ],[seal,seal,recess,seal,seal])
        trim.prism(contour(*front_plane,.063,.055,.009,-.001),xaxis*.0018,recess)
        for i in [-1,1]:
            for j in [-1,1]:
                socket(trim,base+across*i*.070+up*j*.0612+xaxis*.0156,xaxis,.0035)
        emit(trim,side+'辅助灯 ｜ 圆角压条、防水胶圈和内六角锁紧件')
        lamp=Mesh()
        for i in [-1,1]:
            for j in [-1,1]:
                p=base+across*(i*.0292)+up*(j*.026)
                lamp.spin(p,xaxis,[(0,.0228),(.001,.0256),(.0087,.0256),(.0113,.0248),
                                   (.0116,.0232),(.009,.0224)],black_chrome,32,True,True)
                lamp.spin(p,xaxis,[(.009,.0223),(.0115,.0232),(.0118,.0225),
                                   (.0112,.0219),(.0099,.0216)],polished,32,True,True)
                # A faceted paraboloid catches the rectangular softboxes in discontinuous highlights.
                rings=[]
                for depth,radius in [(.0004,.0110),(.0013,.0155),(.0046,.0197),(.0107,.0222),
                                     (.0097,.0229),(.0037,.0203),(.0007,.0159),(.0001,.0110)]:
                    rings.append(lamp.verts([p+xaxis*depth+radius*(across*cos(k*tau/24)+up*sin(k*tau/24))
                                             for k in range(24)]))
                for m,path in enumerate(rings):
                    next_path=rings[(m+1)%len(rings)]
                    for k in range(24):
                        h=(k+1)%24
                        mat=facets[(k%2+(k//4+m)%3)%3] if m<3 else polished
                        lamp.face([path[k],path[h],next_path[h],next_path[k]],mat)
                lamp.spin(p,xaxis,[(.0006,.0132),(.0027,.0150),(.0048,.0147),
                                   (.0076,.0124),(.0087,.0088)],diffuser,32)
                lamp.spin(p,xaxis,[(.0061,.0125),(.0075,.0123),(.0095,.0097),
                                   (.0102,.0055),(.0104,.0021)],chip,32)
        emit(lamp,side+'辅助灯 ｜ 四组分面反射杯、混光透镜与灯芯')
        cover=Mesh()
        cover.loft([contour(*front_plane,*dims) for dims in [
            (.0617,.0538,.008,.012),(.0619,.054,.008,.0133),(.0609,.053,.008,.0146),
            (.056,.048,.007,.0151),(.043,.036,.006,.0158)]],clear)
        emit(cover,side+'辅助灯 ｜ 整体微凸聚碳酸酯保护窗')

        marker=bpy.data.objects[side+'翼板琥珀侧标灯']
        origins.pop(marker,None)
        data=marker.data
        bpy.data.objects.remove(marker,do_unlink=True)
        if not data.users:bpy.data.meshes.remove(data)
        spot=V((-1.333,sign*.833,1.036))
        outward=V((0,sign,0))
        horizontal=V((1,0,0))
        plane=spot,horizontal,up,outward
        surround=Mesh()
        surround.loft([contour(*plane,*d) for d in [
            (.0575,.0232,.009,-.0015),(.0575,.0232,.009,.004),(.055,.0215,.009,.006)]],seal)
        band(surround,plane,[
            (.055,.0216,.009,.0048),(.055,.0216,.009,.011),(.0526,.0197,.008,.014),
            (.0486,.0169,.007,.014),(.047,.0157,.006,.0129),(.047,.0157,.006,.005)
        ],[rail,black_chrome,black_chrome,edge,marker_rim,recess])
        band(surround,plane,[
            (.0472,.0159,.006,.010),(.0472,.0159,.006,.0154),(.0457,.0147,.005,.0171),
            (.0441,.0132,.005,.0163),(.0441,.0132,.005,.010)
        ],[marker_rim,marker_foil,marker_rim,marker_foil,marker_lining])
        emit(surround,side+'翼板示廓灯 ｜ 胶垫、嵌装边框与琥珀唇边')
        core=Mesh()
        core.loft([contour(*plane,*d) for d in [
            (.0469,.0154,.006,.0051),(.0469,.0154,.006,.009),(.0445,.0134,.005,.0106)]],marker_lining)
        for j in range(-10,11):
            x=j*.0041
            h=.0106 if abs(j)>8 else .0125
            wedge=[spot+horizontal*(x+dx)+outward*dy-up*h
                   for dx,dy in [(-.00199,.0103),(0,.0127),(.00199,.0103)]]
            core.prism(wedge,up*(2*h),marker_foil if j%3 else marker_lining)
        for j in range(-2,3):
            pt=spot+horizontal*(j*.0137)
            core.spin(pt,outward,[(.0115,.0053),(.0131,.0056),(.0152,.0048),
                                  (.0152,.0034),(.013,.0033)],marker_foil,16,True,True)
            core.spin(pt,outward,[(.0125,.0038),(.0148,.0035),(.016,.0025)],marker_chip,16)
        for z in [-.0083,.0083]:
            core.rod(spot-horizontal*.039+outward*.013+up*z,
                     spot+horizontal*.039+outward*.013+up*z,.00072,marker_foil,8)
        emit(core,side+'翼板示廓灯 ｜ 五点光源与竖向折射棱镜')
        cover=Mesh()
        cover.loft([contour(*plane,*d) for d in [
            (.0443,.0134,.005,.0161),(.0445,.0135,.005,.0171),(.0432,.0126,.005,.0187),
            (.038,.0104,.004,.020),(.026,.0069,.003,.0208)]],amber_glass)
        emit(cover,side+'翼板示廓灯 ｜ 琥珀色弧形透光罩')

auxiliary_optics()
