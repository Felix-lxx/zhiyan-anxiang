"""参照局部照片补齐反光带、板缝、门扣、警示灯及翻边紧固点。"""
def fit_trim():
    patina=material('边角露底 ｜ 暖灰底漆','887968',.5,.42)
    nickel=material('五金 ｜ 黑铬螺钉','343131',.29,.75)
    oxide=material('边缘轻蚀','875638',.58,.38)
    def screw(g,p,axis,r):
        d=V(axis);p=V(p)
        g.spin(p,d,[(-.0016,r*1.20),(.0009,r*1.20),(.0016,r*1.05)],nickel,14)
        g.spin(p,d,[(.0015,r),(.0022,r),(.003,r*.89)],iron,12)
        g.spin(p,d,[(.003,r*.57),(.0032,r*.55)],void,6,False)
    rng=random.Random(1723)
    for s,sd in sides:
        normal=(0,s,0)
        # A triangular recessed intake, pressed alongside the access panel.
        cover=[(-.813,1.184),(-.799,1.205),(-.721,1.205),(-.708,1.190),(-.709,1.035),(-.728,1.043)]
        side_plate(sd+'侧面 ｜ 检修散热孔压边',cover,s,.834,.003,rail,bev=.001)
        side_plate(sd+'侧面 ｜ 三角风道',shrink(cover,.89),s,.837,.0015,void,bev=.0006)
        g=Mesh()
        for j in range(13):
            z=1.065+j*.010
            for k in range(9):
                x=-.722-.009*k-(j%2)*.004
                if x<-.723-(z-1.053)*.557:continue
                g.spin((x,s*.838,z),normal,[(0,.0021),(.001,.0022)],iron,6,False)
        for x,z in [(-.803,1.198),(-.723,1.193),(-.722,1.052)]:
            screw(g,(x,s*.838,z),normal,.0055)
        g.finish(sd+'侧面 ｜ 通风金属网及固定点',hull)
        g=Mesh()
        for pts in [[(-.447,1.255),(-.447,.698),(-.471,.683),(-.601,.683)],
                    [(.979,1.256),(.979,1.012)],
                    [(-.416,1.001),(-.388,.977),(.109,.977),(.167,1.012),(.964,1.012)],
                    [(.227,.993),(.094,.805),(.044,.651)],
                    [(-.590,.698),(-.028,.698)]]:
            g.sweep([(x,s*.8336,z) for x,z in pts],.00185,seal,.014,8)
        for x,z in [(-.766,1.218),(-.691,1.229),(-.601,1.229),(-.507,1.230),(-.433,1.231),(-.426,.891),(-.425,.705),(-.425,.641),(.222,1.006),(.636,1.003),(.954,1.004),(1.043,1.220),(1.477,1.230),(-1.432,1.034),(-1.112,1.043),(-1.005,1.066),(-.857,1.169),(-.861,1.010)]:
            screw(g,(x,s*.8335,z),normal,.0067)
        g.finish(sd+'侧面 ｜ 折线钣金分缝与沉头螺栓',hull)
        # Amber marker, black bezel and a central emitter behind the faceted cover.
        g=Mesh()
        g.box((-1.333,s*.863,1.037),(.070,.005,.017),amber)
        for i in range(7):
            g.box((-1.358+i*.008,s*.866,1.037),(.003,.0018,.012),warn)
        g.finish(sd+'侧面 ｜ 转向标志灯折光棱面',front,bev=.0007)
        # A bolted, folded support between the two rear wheels, sitting behind the wide arch.
        sec=[(.774,.906),(.805,.830),(.829,.799),(.949,.799),(.977,.837),(1.006,.906)]
        side_plate(sd+'后轮间防护座',sec,s,.833,.099,dark,bev=.004)
        side_plate(sd+'后轮间加强片',shrink(sec,.82),s,.932,.007,iron,bev=.002)
        g=Mesh()
        for x,z in [(.823,.878),(.955,.878),(.884,.818)]:screw(g,(x,s*.939,z),normal,.007)
        g.spin((.889,s*.939,.858),normal,[(0,.023),(.004,.023),(.007,.019)],rail,16)
        g.spin((.889,s*.946,.858),normal,[(0,.010),(.001,.009)],yellow,8,False)
        g.finish(sd+'双轮眉 ｜ 检修支点',hull)
        # The ridge is rubbed most near the step, the leading edge and exposed clamping screws.
        g=Mesh()
        for start,end in [(-1.342,-.935),(.29,1.523)]:
            for k in range(40):
                cx=rng.uniform(start,end)
                span=rng.uniform(.002,.023)
                z=.890 if start<0 else .909
                for j in range(rng.randint(1,5)):
                    a=cx+rng.uniform(-.004,span)
                    length=rng.uniform(.001,.009)
                    t=rng.uniform(.0,.9)
                    y=.917+.052*t
                    h=z+.080-.039*t+.00021
                    dh=rng.uniform(.0005,.0033)
                    # Triangular chips conform to the slope of the outer return.
                    g.prism([(a,s*y,h),(a+length,s*y,h),(a+length*.36,s*(y+dh),h-.75*dh)],(0,s*.00025,.00014),rng.choice([oxide,patina,patina,nickel]))
        g.finish(sd+'轮眉 ｜ 板边漆层细碎擦痕',hull)
        g=Mesh()
        for xx in (-1.50,-1.439,-1.135,-.823,-.732):
            yy=.405
            z=roof_z(xx)+.003
            screw(g,(xx,s*yy,z),(-.326,0,.945),.0065)
        for xx in [-.523,-.418,-.338,-.238,-.154,-.085,.011]:
            h=roof_z(xx)
            screw(g,(xx,s*.649,h+.0006),(0,0,1),.0066)
        g.finish(sd+'机盖 ｜ 导风槽及设备安装铆钉',hull)
        # Laser-etched mounting skid on rear quarter.
        g=Mesh()
        top=V((1.501,s*.566,roof_z(1.501)))
        g.spin(top,(.58,0,.815),[(-.014,.038),(.008,.039),(.019,.034),(.031,.032)],rail,8,False)
        g.spin(top,(.58,0,.815),[(.031,.021),(.034,.020)],iron,32)
        g.spin(top,(.58,0,.815),[(.034,.014),(.038,.013)],lenscore,24)
        if s==1:g.finish(sd+'后侧舱 ｜ 防水连接座',rear)
    # Small return flanges keep the side line of the red/white optic continuous.
    g=Mesh()
    for j in range(2):
        x=1.198+(j-.5)*.139
        g.rod((x,-.584,1.608),(x,.584,1.608),.0031,iron,8)
    for j in range(11):
        y=-.494+j*.099
        g.box((1.198,y,1.593),(.152,.002,.052),rail)
    for s,sd in sides:
        g.box((1.198,s*.593,1.583),(.139,.010,.049),signal)
    g.finish('顶灯 ｜ 反光隔仓及帽沿',equip,bev=.0005)
    # Small metal cheeks around the camera hinge block.
    g=Mesh()
    for s in [-1,1]:
        g.prism(flat_side(cham_rect(-.25,1.878,-.098,2.048,.017),s,.142),(0,s*.007,0),rail)
        g.box((-.177,s*.160,1.776),(.127,.019,.058),graph)
    g.finish('巡检头 ｜ 叉架内侧轴承盖',equip,pan,.002)
fit_trim()



def mesh_inlets():
    for s,sd in sides:
        g=Mesh()
        for side in (-1,1):
            for j in range(99):
                origin=-1.689+j*.011
                a=max(.0, -1.483-origin) if side==1 else max(.0,origin+.741)
                b=min(.151,-.741-origin) if side==1 else min(.151,origin+1.483)
                if b-a<.003:continue
                def along(t):
                    x=origin+side*t
                    z=roof_z(x)+.0193+side*.00075
                    return (x,s*(.446+t),z)
                g.rod(along(a),along(b),.00086,rail if side<0 else iron,6)
        g.finish(sd+'机盖百叶窗 ｜ 保护编织网',hull)
        g=Mesh()
        for j in range(13):
            x=-1.466+j*.054
            outer=[(x,s*.445),(x+.012,s*.445),(x+.036,s*.598),(x+.024,s*.598)]
            g.prism(roof_poly(outer,.0275),(0,0,.0027),rail)
        g.finish(sd+'机盖百叶窗 ｜ 防雨叶片压边',hull,bev=.00065)
mesh_inlets()
