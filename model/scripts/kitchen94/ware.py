# Right-hand run in wall coordinates. +x along the counter, -y toward room.
# Rebuild close-up props after layout so the random seed of the room stays fixed.
state=random.getstate()
random.seed(11428)
def clear_parts(*objs):
    doomed={x for x in objs}
    for a in objs:doomed.update(a.children_recursive)
    B.data.batch_remove(ids=list(doomed))
def pick(p,*names):
    return [a for a in p.children if a.name.startswith(tuple(names))]
clear_parts(*pick(right,'水壶','电饭锅','备用锅','积油','挂钩','调味罐','软线','插座','插头'),
            *pick(table,'瓷盘','砂糖橘','果蒂','搪瓷缸','印花暖水瓶','老茶罐','调味罐','钢杯'),
            *pick(back,'调味罐'),*pick(rack,'瓷盘'))
for a in list(pick(back,'盆')):
    if a.location.y<0:clear_parts(a)
layer('05b · 锅具与挂架 | Metalwork')
def surface(nm,file,metal=0,rough=.3,normal=1):
    m=mat(nm,'ffffff',rough,metal,file+'.jpg',nrm=file)
    nt=m.node_tree
    tex=nt.nodes.new('ShaderNodeTexImage');tex.location=(-630,-220)
    tex.image=D.images.load(str(base/'tex'/(file+'_r.jpg')),check_existing=True)
    tex.image.colorspace_settings.name='Non-Color'
    nt.links.new(tex.outputs[0],nt.nodes.get('Principled BSDF').inputs['Roughness'])
    next(a for a in nt.nodes if a.type=='NORMAL_MAP').inputs['Strength'].default_value=normal
    return m
surface('积油的釉砖','hob',0,.38,.89)
tile=D.objects['灶墙瓷砖']
tile.data.materials[0]=mats['积油的釉砖']
for l in tile.data.loops:
    co=tile.data.vertices[l.vertex_index].co
    tile.data.uv_layers.active.data[l.index].uv=(.5+co.x/3.39,.5+co.z/1.65)
for key,file,met in [('旧铝','alum',.82),('热斑','kettle',.91),('熟铁','wok',.69),('牡丹釉','enamel',.066),('花搪瓷','teacup',.04),('青花','blueware',0),('暖瓶漆','flask',.28)]:
    surface(key,file,met,normal=.66)
for a in [('铝边','d6cfc1',.244,.95),('锅底','584435',.44,.75),('磕碰','624433',.55,.51),('瓷白','e5dec6',.224),('象牙','d3c59e',.46),('烤黑','252422',.357,.27),('胶木','211b19',.33),('朱漆','92221a',.39),('木柄','845128',.41),('靛青','1e3762',.26),('醋色','27110a',.26),('茶水','461c0b',.185),('蒸馏','c3ac83',.192),('浅蓝','72959f',.26),('宝红','812114',.23),('锡箔','8c7862',.44,.54),('果梗','665525',.73),('果心','9a7436',.84),('老绿','324f30',.32),('红盖','b4271c',.36),('黄盖','d99d27',.4),('袋盖','daceb0',.4),('焦痕','3f3328',.58),('旧铁','554842',.446,.85),('刃口','d6d3c5',.202,.94)]:
    mat(*a)
def cylinderUV(ob,N,prof):
    # keep seam at the back / preserve continuous normals
    d=ob.data;uv=d.uv_layers.active or d.uv_layers.new(name='UVMap')
    mn=min(k[1] for k in prof);mx=max(k[1] for k in prof)
    for f in d.polygons:
        start=f.vertices[0]%N
        for k in f.loop_indices:
            i=d.loops[k].vertex_index
            u=(i%N)/N
            if start==N-1 and i%N==0:u=1.
            uv.data[k].uv=(u-.25,(prof[i//N][1]-mn)/(mx-mn))
    return ob
def spin(g,n,prof,m,N=72,c=O,rot=O):
    return cylinderUV(lat(g,n,c,prof,m,N,rot),N,prof)
def collar(g,z,R,th,m):
    return ring(g,(0,0,z),R,th,m,N=64)
def looppts(ctrl,steps=5):
    pts=[];vs=list(map(V,ctrl))
    for i in range(len(vs)-1):
        a,b,c,d=vs[max(0,i-1)],vs[i],vs[i+1],vs[min(len(vs)-1,i+2)]
        for j in range(steps):
            t=j/steps;pts.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3))
    return pts+[vs[-1]]
def tubing(p,n,ctrl,rad,m,N=14):
    return line(p,n,looppts(ctrl),rad,m,N)
def scuff(g,radius,z,amt,run=.4,vertical=.0024,m='磕碰'):
    for i in range(amt):
        a=r(-pi,pi);w=r(.0011,.0039)
        ball(g,'露底',(radius*sin(a),-radius*cos(a),z+r(-vertical,vertical)),(w,.00034,r(.0005,.0016)),m,10,(0,r(-run,run),a))
def cap(g,R,z,style='黑胶'):
    t=group('压制锅盖',g,(0,0,z))
    h=min(.038,.26*R)
    spin(t,'旋压盖',[(R*k,h*v) for k,v in [(.898,-.14),(.922,-.105),(.924,.0),(.988,.018),(1,.062),(.991,.112),(.929,.135),(.917,.188),(.899,.314),(.857,.472),(.79,.62),(.712,.731),(.55,.82),(.54,.88),(.508,.908),(.39,.915),(.316,.974),(.105,1.003)]],'旧铝')
    collar(t,h*.082,.988*R,.00189,'铝边')
    collar(t,h*.13,.925*R,.00096,'锅底')
    collar(t,h*.900,.523*R,.0011,'铝边')
    cy(t,'垫片',(0,0,h+.00072),.023,.0033,'旧铁',40,b=.0009)
    spin(t,'酚醛盖钮',[(.018,.0),(.02,.003),(.017,.005),(.011,.008),(.012,.016),(.021,.021),(.022,.025),(.019,.029),(.014,.03)],style,48,(0,0,h+.002))
    collar(t,h+.028,.021,.00063,'旧铁')
    return t
def handles(g,rad,h):
    for s in [-1,1]:
        x=rad*s
        box(g,'耳托',(x,0,h),(.009,.057,.018),'锅底',.003)
        tubing(g,'卷耳',[(x,.021,h),((rad+.023)*s,.028,h+.006),((rad+.039)*s,.02,h+.011),((rad+.039)*s,-.02,h+.011),((rad+.022)*s,-.028,h+.006),(x,-.021,h)],.0041,'铝边')
        for y in [-.02,.02]:cy(g,'锅钉',((rad+.004)*s,y,h),.004,.006,'锡箔',16,(0,Q,0))
# Turned steel, real rims and handles
kettle=group('水壶',right,(2.065,-.355,.831),.117)
spin(kettle,'壶身',[(.054,0),(.084,0),(.095,.002),(.096,.005),(.096,.009),(.094,.012),(.093,.087),(.092,.101),(.089,.113),(.084,.122),(.077,.13),(.069,.135),(.061,.138),(.058,.141),(.058,.145),(.055,.146)],'热斑',96)
for z,rr,a,m in [(.003,.094,.0025,'锅底'),(.007,.096,.0014,'铝边'),(.013,.093,.00081,'锡箔'),(.14,.058,.0016,'铝边')]:collar(kettle,z,rr,a,m)
cap(kettle,.062,.146)
for s in [-1,1]:
    box(kettle,'铆接耳座',(.081*s,0,.126),(.006,.023,.049),'钢',.002,(0,-s*.47,0))
    tubing(kettle,'弹性钢桥',[(.074*s,0,.137),(.076*s,0,.153),(.081*s,0,.174),(.079*s,0,.193),(.069*s,0,.216)],.0048,'铝边')
    for y in [-.01,.01]:
        cy(kettle,'轴钉',(.076*s,y,.146),.006,.008,'锡箔',24,(Q,0,0))
        cy(kettle,'钉轴',(.076*s,1.35*y,.146),.0022,.002,'钢',16,(Q,0,0))
tubing(kettle,'胶木提梁',[(-.069,0,.215),(-.063,0,.226),(-.036,0,.249),(-.008,0,.253),(.023,0,.251),(.055,0,.237),(.069,0,.215)],.011,'胶木',20)
line(kettle,'锥壶嘴',[(-.077,0,.071),(-.088,0,.071),(-.097,0,.073),(-.108,0,.08),(-.116,0,.091),(-.122,0,.104),(-.131,0,.127),(-.139,0,.142),(-.15,0,.154),(-.154,0,.157)],[.031,.03,.028,.025,.022,.018,.014,.013,.014,.015],'钢',32)
ring(kettle,(-.091,0,.073),.029,.0022,'锅底',(0,-1.412,0),N=48)
ring(kettle,(-.154,0,.157),.015,.0016,'铝边',(0,-.93,0),N=48)
cy(kettle,'壶嘴内壁',(-.1549,0,.1578),.013,.001,'烤黑',32,(0,-.93,0))
scuff(kettle,.094,.012,18,.23,.002)
rc=group('电饭锅',right,(2.356,-.278,.831),-.258)
for xx in [-.074,.074]:
    for yy in [-.071,.071]:
        cy(rc,'胶脚',(xx,yy,.013),.013,.026,'胶木',20,b=.003)
spin(rc,'底圈',[(.098,.013),(.116,.017),(.118,.024),(.118,.027)],'旧铁')
spin(rc,'珐琅牡丹锅体',[(.111,.022),(.12,.024),(.127,.027),(.134,.033),(.138,.043),(.14,.063),(.14,.164),(.139,.177),(.136,.184),(.149,.188),(.147,.194)],'牡丹釉',112)
for z,rr,a,m in [(.026,.122,.0018,'锡箔'),(.034,.134,.001,'磕碰'),(.181,.14,.0025,'锅底'),(.185,.147,.0031,'铝边'),(.191,.148,.003,'瓷白'),(.195,.14,.002,'旧铁')]:collar(rc,z,rr,a,m)
for s in [-1,1]:
    box(rc,'隔热座',(.14*s,0,.153),(.014,.058,.037),'烤黑',.005)
    box(rc,'锅把',(.159*s,0,.161),(.046,.061,.016),'胶木',.005)
    box(rc,'把手压痕',(.166*s,0,.169),(.018,.048,.0016),'烤黑',.0007)
    cy(rc,'把螺钉',(.164*s,0,.17),.004,.002,'旧铁',16)
box(rc,'开关外框',(0,-.14,.093),(.058,.02,.093),'象牙',.005)
box(rc,'镶条',(0,-.1504,.093),(.049,.002,.079),'锡箔',.001)
box(rc,'铭牌',(0,-.152,.107),(.044,.003,.042),'瓷白',.002)
box(rc,'按板凹槽',(0,-.153,.071),(.036,.004,.022),'烤黑',.002)
box(rc,'按板',(0,-.16,.072),(.029,.014,.009),'象牙',.002,(.14,0,0))
box(rc,'煮饭指示灯',(0,-.154,.097),(.016,.003,.006),'宝红')
for i in range(4):box(rc,'标尺',((i-1.5)*.005,-.154,.117),(.002,.001,.003),'旧铁',.00023)
cap(rc,.139,.196,'胶木')
scuff(rc,.14,.172,13);scuff(rc,.14,.062,11,.69,.01)
tubing(right,'软线',[(2.39,-.146,.879),(2.426,-.094,.837),(2.351,-.051,.836),(2.246,-.067,.849),(2.23,-.052,.936),(2.214,-.078,1.02)],.004,'电线')
box(right,'插座',(2.214,-.043,1.045),(.084,.03,.085),'漆2')
box(right,'插头',(2.214,-.067,1.042),(.031,.034,.044),'电线')
pot=group('备用锅',right,(.938,-.351,.831),-.23)
spin(pot,'煲身',[(.058,0),(.077,0),(.084,.002),(.092,.01),(.099,.021),(.103,.041),(.108,.084),(.11,.093),(.114,.095),(.114,.098),(.109,.098),(.104,.089),(.099,.037),(.093,.016),(.072,.006)],'旧铝')
collar(pot,.096,.113,.002,'铝边');collar(pot,.009,.09,.0016,'锅底')
handles(pot,.107,.074);cap(pot,.118,.099)
scuff(pot,.107,.082,10)
wbody=pick(wok,'熟铁锅身')[0]
wbody.data.materials[0]=mats['熟铁']
cylinderUV(wbody,88,[(0,v.co.z) for v in list(wbody.data.vertices)[::88]])


# A bent rail, S hooks and five distinct heads. Check hook clearances in local X.
rail=group('挂钩',right,(2.32,-.101,1.553))
rod(rail,(-.376,0,0),(.376,0,0),.008,'锌','圆形挂杆',24)
for s in [-1,1]:
    x=.36*s
    box(rail,'挂杆背板',(x,.0685,0),(.044,.009,.069),'旧铁',.003)
    rod(rail,(x,.064,0),(x,0,0),.009,'钢')
    for z in (-.022,.022):cy(rail,'十字螺丝',(x,.062,z),.0046,.004,'锡箔',16,(Q,0,0))
    cy(rail,'堵头',(.376*s,0,0),.011,.011,'古铜',16,(0,Q,0))
hung=[]
for j,(x,dy,theta,slant,h,rad,m,name) in enumerate([
   (-.329,-.002,.076,.014,.34,.055,'朱漆','漏勺'),(-.143,.006,.098,-.016,.276,.043,'木柄','锅铲'),
   (.022,-.005,-.21,-.007,.321,.046,'胶木','汤勺'),(.171,.002,-.46,.013,.252,.038,'黄铜','小汤匙'),(.328,.001,.143,.023,.305,.042,'红木','宽铲')]):
    # A separate true S-bend over the rail. Tool eye lies within the lower crook.
    hz=.019+.002*cos(2.11*j);radius=.0162
    curve=[(x,.01091,-.009)]+[(x,.01091*cos(i*pi/24),.01091*sin(i*pi/24)) for i in range(25)]
    curve+=[(x,-.01091-radius+radius*cos(i*pi/32),-hz-radius*sin(i*pi/32)) for i in range(33)]+[(x,-.01091-2*radius,-hz+.004)]
    line(rail,'钢挂钩',curve,.00268,'旧铁',16)
    g=group(name,rail,(x,-.01091-radius,-hz-radius+.00522-.013),theta)
    g.rotation_euler.y=slant;hung.append(g)
    ring(g,O,.013,.0024,'锌',(Q,0,0),1,32)
    spin(g,'压铸手柄',[(.007,-.159),(.01,-.156),(.011,-.148),(.0096,-.094),(.0109,-.04),(.012,-.026),(.011,-.017),(.007,-.012)],m,28)
    for z in (-.153,-.02):cy(g,'箍圈',(0,0,z),.0115,.009,'铝边',24,b=.001)
    for z in (-.145,-.138,-.033,-.039):collar(g,z,.0107,.00053,'旧铁')
    hh=h-rad*.78
    stemend=-h+rad+.023 if j in (0,2,3) else -h+.051
    rod(g,(0,0,-.155),(0,.002,stemend),.0048,'钢','勺颈',20)
    if j in (0,2,3):
        depth=[.018,0,.036,.022,0][j]
        prof=[(.006 if not j else .0019,0)]+[(rad*i/24,depth*(1-sqrt(max(0,1-(i/24)**2*.985)))) for i in range(4 if not j else 2,25)]
        prof+=[(rad-.0014,prof[-1][1]+.00075)]+[(rr-.0012,zz+.00128) for rr,zz in reversed(prof[:-1])]
        hd=group('勺头',g,(0,.008,-h));hd.rotation_euler=(1.38,0,0)
        cc=spin(hd,'冲压勺面',prof,'钢',72)
        collar(hd,max(q[1] for q in prof),rad-.0005,.00117,'铝边')
        tubing(g,'勺背柄',[(0,.002,stemend+.002),(0,.008,-h+rad+.012),(0,.014,-h+rad*.938),(0,.015,-h+rad*.71),(0,.010,-h+rad*.48)],.00412,'钢')
        for flag in (-1,1):
            cy(g,'接柄铆点',(.003*flag,.0134,-h+.569*rad),.00191,.0033,'锡箔',12,(Q,0,0))
        if not j:
            # cylindrical punch tool with 37 separate solids, removed after evaluation
            vs=[];fs=[];N=16
            for row,num in enumerate([1,6,12,18]):
                for i in range(num):
                    a=tau*(i+.17*row)/num
                    xx=.01335*row*cos(a);yy=.01335*row*sin(a);nn=len(vs)
                    vs.extend((xx+.00328*cos(tau*l/N),yy+.00328*sin(tau*l/N),z) for z in (-.04,.04) for l in range(N))
                    fs.extend(tuple(v+nn for v in f) for f in grid(N,2,True))
                    fs.extend([tuple(range(nn+N-1,nn-1,-1)),tuple(range(nn+N,nn+2*N))])
            tool=mesh('_press',hd,vs,fs,'钢')
            mod=cc.modifiers.new('漏孔 × 37','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=tool
            B.context.view_layer.update()
            d2=D.meshes.new_from_object(cc.evaluated_get(B.context.evaluated_depsgraph_get()))
            assert len(d2.vertices)>3000
            cc.modifiers.clear();cc.data=d2;clear_parts(tool)
            sh=cc.modifiers.new('孔口折光','BEVEL');sh.width=.00018;sh.segments=2;sh.limit_method='ANGLE';sh.angle_limit=1.12
    else:
        # flared pressed turner, upturned sides and a thinned cutting edge
        vs=[];fs=[];w=rad
        for dz,l,bend in [(.069,.004,.001),(.049,.008,.003),(.038,.019,.005),(.03,.036,.01),(.022,w,.014),(-.016,w+.001,.011),(-.035,w,.005),(-.043,w-.006,.0004)]:
            for ii in range(21):
                t=(ii-10)/10
                vs.append((l*t,.002-bend*t**4+(.002-.038*dz)-max(0,-dz)*.43,-h+dz+.002*t*t))
        fs=grid(21,8)
        hd=mesh('铲面',g,vs,[tuple(reversed(f)) for f in fs],'钢',sm=True)
        so=hd.modifiers.new('冲压厚度','SOLIDIFY');so.thickness=.0018
        sh=hd.modifiers.new('圆边','BEVEL');sh.width=.00061;sh.segments=2
        line(g,'薄刃',vs[-21:],.00093,'刃口',8)
        for z in [.042,.053]:cy(g,'铲钉',(0,-.0014,-h+z),.00267,.005,'古铜',14,(Q,0,0))
    for zz in (-.034,-.128,-.148):scuff(g,.0109,zz,2,.43,.001,'旧铁')

# Porcelain and aluminium basins
layer('05c · 青花餐具 | Porcelain')
g=group('铝盆',back,(.174,-.34,.835))
spin(g,'旋压洗菜盆',[(.064,0),(.096,0),(.106,.003),(.115,.009),(.121,.017),(.129,.033),(.15,.102),(.155,.112),(.162,.114),(.163,.118),(.152,.119),(.149,.116),(.145,.106),(.125,.036),(.115,.015),(.097,.005),(.05,.004)],'旧铝',96)
for z,rr in [(.117,.162),(.108,.153),(.009,.114)]:collar(g,z,rr,.00193,'铝边')
def dish(p,c,rad,h,tilt=O,isplate=False,rim='靛青'):
    g=group('釉盘' if isplate else '米饭碗',p,c);g.rotation_euler=tilt
    if not isplate:
        pr=[(.36,0),(.42,0),(.444,.08),(.494,.13),(.62,.22),(.74,.34),(.83,.46),(.913,.632),(.978,.855),(1,.963),(.997,1),(.966,1),(.931,.81),(.854,.622),(.78,.5),(.66,.36),(.53,.256),(.392,.203),(.23,.163)]
    else:
        pr=[(.464,0),(.515,0),(.525,.16),(.567,.21),(.663,.274),(.89,.676),(.992,.846),(1,.928),(.993,1),(.96,1),(.92,.954),(.82,.77),(.728,.576),(.617,.441),(.528,.39),(.15,.389)]
    shape=spin(g,'青花胎',[(rad*u,h*v) for u,v in pr],'瓷白' if isplate else '青花',72)
    if isplate:
        shape.data.materials.append(mats['青花'])
        for f in shape.data.polygons:
            if f.index//72 in (10,11,12):f.material_index=1
    collar(g,h*.985,rad*.992,.00145,rim)
    collar(g,h*(.849 if not isplate else .923),rad*(.978 if not isplate else .907),.00067,rim)
    if not isplate:collar(g,h*.094,rad*.451,.00077,'靛青')
    return g
rice=dish(back,(1.297,-.433,.831),.084,.067)
# Plates rest in the upper wire tray. Slight lean and staggered radii.
plates=[]
for j,R0 in enumerate([.088,.096,.094,.1,.093,.1,.098,.094]):
    tilt=-1.365+.022*sin(j*.83)
    h=.024
    # lowest point z = .114 on the wire rack
    plates.append(dish(rack,(-.14+j*.043,.001+.002*sin(j*3.7),.114+R0*abs(sin(tilt))-.92*h*cos(tilt)),R0,h,(.018*sin(j),tilt,.019*cos(j*2)),True))
# small dish stack in lower rack
for j in range(3):dish(rack,(.077,.002,.006+j*.014),.088,.023,(0,0,j*.278),True)
dish(rack,(-.102,.004,.006),.065,.056)
layer('06b · 玻璃瓶与旧纸标 | Pantry')
for i,key in enumerate(['陈醋','酱油','菜油','黄酒','辣椒酱','味精','胡椒粉','洗洁精','茉莉花茶']):
    mat('纸标'+str(i),'be995e',.63,0,'wrap%d.jpg'%i)
mat('白晶','d2c4a6',.78,0,'grain.jpg')
for n,c in [('酱汁','2c1107'),('菜油','d89714'),('酒液','823216'),('醋液','351b0a'),('辣酱','611d10'),('水迹液','c69a43')]:
    m=mat(n,c,.14)
    pr=m.node_tree.nodes.get('Principled BSDF')
    pr.inputs['IOR'].default_value=1.37
    pr.inputs['Transmission Weight'].default_value=.25
for key,col,alpha in [('绿玻璃','546442',.47),('褐玻璃','8a4215',.43),('青玻璃','95b9a4',.225),('白玻璃','ded8b8',.18),('黄玻璃','c4892a',.26)]:
    m=mat(key,col,.19,0,nrm='glass',alpha=alpha)
    nt=m.node_tree;pr=nt.nodes.get('Principled BSDF')
    im=nt.nodes.new('ShaderNodeTexImage');im.location=(-620,-220);im.image=D.images.load(str(base/'tex'/'glass_r.jpg'),check_existing=True)
    im.image.colorspace_settings.name='Non-Color';nt.links.new(im.outputs[0],pr.inputs['Roughness'])
    pr.inputs['Transmission Weight'].default_value=.46
    pr.inputs['Coat Weight'].default_value=.35
    pr.inputs['IOR'].default_value=1.51
def paper(g,z,rr,h,k,span,phi=0):
    vs=[];uv=[];N=65
    for j in range(5):
        for i in range(N):
            t=i/(N-1);a=(t-.5)*span+phi
            edge=abs(2*t-1)**30
            R0=rr+.00037+.000162*sin(37*a)+.0002*cos(a*15+j*1.3)+edge*.00098
            vs.append((R0*sin(a),-R0*cos(a),z+h*(j*.25-.5)+.0013*sin(2*a)+r(-.00037,.00037)))
            uv.append((t,.25*j))
    return mesh('旧纸标',g,vs,grid(N,5),'纸标'+str(k),sm=True,uv=uv,thin=True)
def screw(g,rr,z,h,m,rib=52):
    spin(g,'旋盖',[(.94*rr,z),(rr,z+.001),(rr,z+h-.0016),(.931*rr,z+h),(.87*rr,z+h),(.853*rr,z+h-.0006),(.25*rr,z+h-.0006)],m,64)
    collar(g,z+.0013,rr,.00074,m)
    collar(g,z+h-.00077,.949*rr,.00056,m)
    for i in range(rib):
        a=tau*i/rib
        cy(g,'滚花筋',(.994*rr*cos(a),.994*rr*sin(a),z+h*.507),.000446,h-.004,m,6)
def bottle(p,loc,phi,k,h,rr,glass,fill,level,capmat,style):
    g=group(['陈醋','生抽','菜籽油','黄酒','辣酱','味精','胡椒','洗洁精','茶叶'][k]+'瓶',p,loc,phi)
    variety=[
    [(.75,0),(.921,.013),(.99,.041),(1,.105),(1,.553),(.96,.601),(.84,.657),(.62,.724),(.39,.801),(.38,.9),(.437,.91),(.439,.95)],
    [(.759,0),(.891,.007),(.968,.019),(.99,.058),(1,.538),(.97,.571),(.90,.598),(.67,.644),(.535,.7),(.458,.764),(.416,.89),(.479,.913),(.47,.958)],
    [(.787,0),(.935,.012),(.998,.038),(1,.462),(.99,.507),(.913,.543),(.913,.576),(.996,.61),(1,.707),(.94,.754),(.788,.801),(.49,.843),(.426,.88),(.43,.931)],
    [(.776,0),(.956,.01),(1,.039),(1,.435),(.98,.492),(.82,.559),(.56,.612),(.421,.658),(.358,.742),(.339,.88),(.38,.926),(.364,.96)],
    [(.797,0),(.93,.011),(.997,.052),(1,.739),(.967,.802),(.904,.843),(.866,.882),(.88,.95)],
    [(.76,0),(.947,.021),(1,.067),(1,.704),(.935,.75),(.708,.791),(.356,.809),(.34,.941)]
    ][style]
    lip=variety[-1][0]*rr;th=.0012 if style==2 else .002
    ext=[(rr*f,h*z) for f,z in variety]
    inside=[(max(.004,x-th),z) for x,z in ext[::-1] if z>.008]+[(.76*rr,.006)]
    sh=spin(g,'瓶胚',ext+inside,glass,64)
    collar(g,.004,rr*.91,.0013,glass)
    collar(g,h*.91,lip,.00132,glass)
    if fill:
        zmax=level*h
        q=[(rr*.676,.00645)]+[(x-th-.00037,z) for x,z in ext if .0081<z<zmax-.002]
        for a,b in zip(ext,ext[1:]):
            if a[1]<=zmax<=b[1]:rmax=a[0]+(b[0]-a[0])*(zmax-a[1])/(b[1]-a[1])-th-.00052
        q.extend([(rmax,zmax),(rmax*.953,zmax-.0015),(rmax*.46,zmax-.002)])
        spin(g,'内容物',q,fill,64)
        collar(g,zmax-.00043,rmax*.974,.00063,fill)
    caprad=lip+.0016
    zh=.017 if style in [0,1,2,3,5] else .015
    screw(g,caprad,h-zh,zh,capmat,54 if style!=4 else 72)
    collar(g,h-zh-.0018,lip+.00036,.00155,capmat)
    if style in [0,1,2,3]:
        cy(g,'防拆圈',(0,0,h-zh-.006),lip+.00094,.0064,'黄盖' if style==2 else capmat,40,b=.00037)
        for a in (0,pi):tubing(g,'瓶模线',[(.999*x*sin(a+.92),-.999*x*cos(a+.92),z) for x,z in ext[4:-1]],.00039,glass,6)
        for z in [.038,.056,.073,.093]:collar(g,h*z,rr*(.977 if z<.05 else .991),.00072,glass)
    if style==2:
        for z in [.074,.124,.174,.224,.274,.324,.374,.425,.478,.625,.687]:collar(g,h*z,rr*.996,.00142,glass)
        for i in range(13):
            a=tau*i/13
            box(g,'油瓶压筋',(rr*.995*sin(a),-rr*.995*cos(a),.668*h),(.009,.0014,.015),glass,.00068,(0,0,a))
    if k>=0:
        center,span,high=[(.317,3.98,.351),(.303,4.49,.335),(.325,3.715,.223),(.268,3.74,.293),(.426,3.27,.398),(.422,2.85,.444),(.451,3.34,.437),(.403,2.79,.405),(.47,3.69,.45)][k]
        paper(g,h*center,rr+.00063,h*high,k,span)
    return g
bottles=[]
for j,(x,y,phi,h,rr,glass,fill,lvl,lidcol,style) in enumerate([
    (.424,-.176,.53,.235,.041,'绿玻璃','醋液',.593,'老绿',0),
    (.545,-.208,.742,.263,.044,'褐玻璃','酱汁',.668,'红盖',1),
    (.673,-.137,.249,.231,.043,'黄玻璃','菜油',.761,'红盖',2),
    (.804,-.173,.934,.294,.038,'褐玻璃','酒液',.427,'黄盖',3),
    (.551,-.335,.975,.119,.045,'青玻璃','辣酱',.695,'黄铜',4),
    (.711,-.373,.26,.157,.043,'白玻璃','白晶',.502,'红盖',4),
    (.313,-.136,.814,.128,.037,'青玻璃','白晶',.58,'老绿',4)]):
    bottles.append(bottle(right,(x,y,.831),phi,j,h,rr,glass,fill,lvl,lidcol,style))
bottle(back,(.064,-.136,.831),.17,7,.175,.041,'黄盖',None,0,'红盖',5)

layer('06c · 桌上物件 | Tea and fruit')
# Shallow fruit plate, asymmetrical fruit with a real dimple, dry sepals and peel pores
fruitplate=dish(table,(.112,-.032,.7565),.143,.034,O,True,'宝红')
for i in range(3):mat('果皮'+str(i),'ca6112',.415,0,'peel%d.jpg'%i,nrm='peel')
def citrus(c,rx,rz,ang,key):
    g=group('蜜柑',table,c,ang)
    N=52;pr=[];vs=[];uv=[]
    for j in range(1,34):
        la=j*pi/34
        t=cos(la)
        for i in range(N):
            a=i*tau/N
            rad=rx*sin(la)*(1+.017*sin(a*4+ang)+.022*cos(a*3+la)+.014*cos(9*a)*t**4)
            z=-rz*t*(1-.138*exp(-22*(1-t*t))-.014*sin(8*a)*t**4)
            vs.append((rad*cos(a),rad*sin(a)*.987,z))
    h=mesh('果肉',g,vs,grid(N,33,True)+[tuple(range(N-1,-1,-1)),tuple(range(len(vs)-N,len(vs)))],'果皮'+str(key),sm=True)
    cylinderUV(h,N,[(0,v[2]) for v in vs[::N]])
    for k in range(6):
        a=k*pi/3
        ball(g,'干萼',(.004*cos(a),.004*sin(a),rz*.944),(.0045,.00166,.00076),'果梗' if k%2 else '果心',10,(0,-.228,a))
    cy(g,'蒂',(0,0,rz*.969),.0023,.005,'果梗',12,b=.0004)
    g.rotation_euler.x=r(-.102,.135);g.rotation_euler.y=r(-.13,.175)
    return g
citrus((.112,-.032,.804),.0415,.0358,-.29,0)
for j,a in enumerate([.12,1.34,2.49,3.864,5.039]):
    rr=[.0833,.082,.085,.084,.086][j];rz=[.0337,.033,.031,.036,.0311][j]
    citrus((.112+rr*cos(a),-.032+rr*sin(a),.7739+.946*rz),[.04,.039,.037,.041,.037][j],rz,a+.125,[1,2,0,2,0][j])
citrus((.152,-.002,.8582),.0385,.033,.42,0)
tea=group('搪瓷缸',table,(.016,-.361,.7565),.548)
spin(tea,'牡丹搪瓷杯',[(.04,0),(.049,0),(.053,.002),(.055,.008),(.055,.102),(.056,.108),(.055,.111),(.052,.111),(.051,.01),(.048,.005)],'花搪瓷',84)
collar(tea,.109,.055,.0021,'靛青');collar(tea,.006,.054,.00145,'靛青')
spin(tea,'杯盖',[(.05,.107),(.051,.111),(.057,.112),(.058,.114),(.057,.115),(.052,.116),(.049,.119),(.022,.121),(.011,.121)],'瓷白')
collar(tea,.114,.057,.00139,'靛青')
spin(tea,'盖钮',[(.012,.121),(.012,.123),(.007,.126),(.011,.131),(.011,.135),(.007,.137)],'瓷白',40)
tubing(tea,'杯耳',[(.052,0,.094),(.076,0,.096),(.093,0,.082),(.094,0,.058),(.082,0,.036),(.055,0,.024)],.00445,'瓷白',16)
for z in [.024,.094]:ball(tea,'焊足',(.055,0,z),(.004,.008,.007),'瓷白',14)
scuff(tea,.055,.104,7);scuff(tea,.055,.012,11)
flask=group('印花暖水瓶',table,(-.213,-.133,.7565),.712)
spin(flask,'彩漆瓶壳',[(.071,0),(.079,.005),(.081,.016),(.081,.279),(.078,.29),(.07,.296),(.05,.298)],'暖瓶漆',96)
for z,rad,th,m in [(.006,.079,.0035,'旧铁'),(.018,.081,.0015,'黄铜'),(.285,.08,.0022,'黄铜'),(.294,.069,.004,'烤黑'),(.302,.059,.003,'铝边')]:collar(flask,z,rad,th,m)
spin(flask,'瓶口',[(.063,.291),(.067,.296),(.065,.303),(.053,.305),(.048,.316),(.039,.318)],'旧铝')
spin(flask,'保温杯盖',[(.047,.312),(.048,.316),(.044,.32),(.041,.363),(.039,.367),(.035,.368)],'热斑')
collar(flask,.318,.046,.0017,'铝边')
tubing(flask,'胶柄',[(.077,0,.268),(.112,0,.262),(.119,0,.246),(.116,0,.132),(.108,0,.12),(.078,0,.112)],.008,'褐')
for s in [-1,1]:cy(flask,'把手铆钉',(s*.082,0,.237),.009,.008,'钢',24,(0,Q,0))
arc(flask,(0,0,.237),.086,-.114,'锌',.0025)
scuff(flask,.081,.026,17,.63,.019,'锡箔')
tin=group('老茶罐',table,(-.192,.069,.757),.61)
spin(tin,'茶罐',[(.059,0),(.064,.003),(.065,.008),(.065,.184),(.063,.192)],'金')
paper(tin,.096,.065,.167,8,5.37)
cy(tin,'茶盖',(0,0,.194),.067,.015,'黄铜',48,b=.0012)
collar(tin,.189,.067,.0014,'锡箔')
spin(tin,'罐钮',[(.008,.2),(.008,.205),(.014,.21),(.013,.215),(.009,.216)],'古铜',28)
bottle(table,(-.101,.201,.7565),.66,4,.142,.044,'白玻璃','辣酱',.411,'黄铜',4)
bottle(table,(-.171,.297,.7565),.1,6,.116,.039,'青玻璃','白晶',.405,'红盖',4)
spin(table,'钢杯',[(.032,0),(.036,.002),(.04,.088),(.039,.091),(.037,.091),(.033,.005)],'旧铝',56,(-.145,-.354,.757))
random.setstate(state)
