layer('01b · 老钢窗 | Sashes')
random.seed(91822)
mat('锈咬钢','5c5143',.54,.513,'rust.jpg',(.264,.41),'rust')
mat('钢灰漆','827968',.52,.273,'rust.jpg',(.55,.33),'rust')
mat('黑腻子','443e33',.72)
mat('失光钢','50483d',.477,.64)
mat('铆焊','42382b',.46,.71)
mat('油泥','a19379',.76)
mat('氧化点','8a542a',.69,.31)
mat('窗台灰','c4b59b',.74,0,'db19.jpg',rect=(787,140,1150,371))
mat('白日','ffffff',1,0,'outside.jpg',emit=2.68)
nt=mats['白日'].node_tree
p=nt.nodes.get('Principled BSDF')
im=next(a for a in nt.nodes if a.type=='TEX_IMAGE')
nt.links.new(im.outputs[0],p.inputs['Emission Color'])
nt.links.remove(p.inputs['Base Color'].links[0])
p.inputs['Base Color'].default_value=(.015,.015,.015,1)
p.inputs['Specular IOR Level'].default_value=0
mat('老玻璃','c8d0c7',.19,0,nrm='window',alpha=.133)
nt=mats['老玻璃'].node_tree
im=nt.nodes.new('ShaderNodeTexImage');im.location=(-700,-155);im.image=D.images.load(str(base/'tex'/'window_r.jpg'),check_existing=True);im.image.colorspace_settings.name='Non-Color'
p=nt.nodes.get('Principled BSDF')
p.inputs['Roughness'].default_value=.43
p.inputs['Transmission Weight'].default_value=.60
p.inputs['IOR'].default_value=1.504
p.inputs['Coat Weight'].default_value=.048
win=group('三开钢窗',back)
for o in back.children:
    if o.type=='MESH' and o.name.startswith(('窗框','窗楣')) and o.location.x>-.305:
        o.data.materials[0]=mats['锈咬钢']
day=card(win,'窗外白光',(.5175,.198,1.955),1.37,1.411,'白日')
day.visible_shadow=False
box(win,'石质窗台',(.5175,-.017,1.297),(1.314,.20,.034),'窗台灰',.004)
box(win,'下口粉线',(.5175,-.064,1.273),(1.327,.068,.019),'漆2',.002)
def frame(g,x1,x2,b,t,y,d,w,m):
    for z in (b+.5*w,t-.5*w):
        box(g,'横框',((x1+x2)*.5,y,z),(x2-x1,d,w),m,.0012)
    for x in (x1+.5*w,x2-.5*w):
        box(g,'竖框',(x,y,(b+t)/2),(w,d,t-b-2*w+.0001),m,.001)
box(win,'分档',(.5175,.018,2.178),(1.165,.062,.034),'锈咬钢')
for x in (.314,.742):
    box(win,'中梃',(x,.019,1.955),(.021,.064,1.229),'钢灰漆')
    box(win,'钢窗扣边',(x,-.017,1.955),(.014,.012,1.231),'锈咬钢')
for j,(l,rt) in enumerate([(-.066,.3),(.329,.728),(.756,1.10)]):
    for k,(lo,hi) in enumerate([(1.333,2.16),(2.194,2.57)]):
        g=group('上亮子' if k else '平开窗',win)
        y=.033+(.007 if j==1 else 0)
        frame(g,l,rt,lo,hi,y,.037,.009,'钢灰漆')
        frame(g,l+.012,rt-.012,lo+.012,hi-.012,y-.009,.017,.004,'黑腻子')
        frame(g,l+.017,rt-.017,lo+.017,hi-.017,y-.002,.008,.002,'油泥')
        vs=[(a,y+.004,b) for a,b in [(l+.017,lo+.017),(rt-.017,lo+.017),(rt-.017,hi-.017),(l+.017,hi-.017)]]
        glass=mesh('旧浮法玻璃',g,vs,[(0,1,2,3)],'老玻璃',uv=[((x+.105)/1.245,(z-1.30)/1.31) for x,y,z in vs],thin=True)
        glass.visible_shadow=False
        for q in range(10 if k else 22):
            x=r(l+.009,rt-.009)
            ball(g,'窗槽浮锈',(x,y-.019,lo+r(.003,.012)),(r(.0018,.007),.00069,r(.0008,.0024)),random.choice(['铆焊','氧化点','油泥']),10)
    if j!=1:
        side=1 if j==0 else -1
        xx=rt-.007 if j==0 else l+.007
        box(g,'插销板',(xx,-.002,1.713),(.019,.027,.105),'古铜',.003)
        for z in (1.676,1.75):
            cy(g,'一字螺帽',(xx,-.016,z),.004,.003,'锡箔',20,(Q,0,0))
            box(g,'槽',(xx,-.0179,z),(.006,.0004,.00092),'阴影',0,(0,.36,0))
        cy(g,'窗栓轴',(xx,-.031,1.713),.012,.049,'古铜',24,(Q,0,0))
        tubing(g,'扳手弯柄',[(xx,-.056,1.713),(xx-.014*side,-.072,1.699),(xx-.02*side,-.075,1.674),(xx-.049*side,-.082,1.619)],.0066,'锈咬钢')
        ball(g,'锁舌底',(xx-.049*side,-.082,1.619),(.008,.008,.011),'古铜',16)
        for z in [1.455,2.029]:
            x=l+.002 if j==0 else rt-.002
            cy(g,'合页筒',(x,-.002,z),.0082,.094,'锈咬钢',20)
            for q in [-.043,-.015,.043]:ring(g,(x,-.002,z+q),.0083,.0014,'旧铁')
# bar lattice with forged scrolls, weld beads and anchoring fasteners
gr=group('老式窗花',win)
xp=[-.06+j*.0962 for j in range(13)]
for z in [1.348,1.558,1.852,2.168,2.564]:
    box(gr,'窗栏横钢',(.517,-.044,z),(1.188,.012,.011 if z in [1.558,1.852] else .015),'锈咬钢')
    for s in (-1,1):
        x=.517+.593*s
        box(gr,'扁钢耳',(x,-.021,z),(.016,.063,.027),'失光钢')
        cy(gr,'固定钉',(x,-.054,z),.005,.006,'锡箔',20,(Q,0,0))
for j,x in enumerate(xp):
    line(gr,'铁栏立筋',[(x,-.055,1.348),(x+.0016*sin(j),-.0554,1.85),(x-.00083,-.055,2.167),(x,-.055,2.564)],.0052,'锈咬钢',14)
    for z in (1.348,1.558,1.852,2.168,2.564):
        ball(gr,'焊瘤',(x,-.052,z),(.0068,.0063,.0071),'铆焊',10)
for j,z0,z1 in [(0,1.867,2.145),(2,1.867,2.145),(5,1.867,2.145),(8,1.867,2.145),(10,1.867,2.145),(6,1.366,1.547)]:
    a=xp[j];b=xp[j+2];mid=(a+b)/2
    for s in [-1,1]:
        y=-.064+.004*s
        x1=a if s>0 else b;x2=b if s>0 else a
        pts=[(x1+.010*s,y,z0+.019),(x1+.021*s,y,z0+.01),(x1+.016*s,y,z0+.002),(x1+.005*s,y,z0+.002),(x1,y,z0+.01),(x1+.004*s,y,z0+.026),
             (mid,y,(z0+z1)*.5),(x2-.005*s,y,z1-.026),(x2,y,z1-.011),(x2-.006*s,y,z1-.002),(x2-.016*s,y,z1-.002),(x2-.022*s,y,z1-.012),(x2-.012*s,y,z1-.018)]
        tubing(gr,'卷花扁铁',pts,.0041,'失光钢',10)
    cy(gr,'花心铆钉',(mid,-.065,(z0+z1)/2),.0087,.021,'锈咬钢',16,(Q,0,0))
for j in range(85):
    x=r(-.048,1.084)
    ball(win,'槽边积灰',(x,r(-.076,-.004),1.314),(r(.001,.0055),r(.0008,.0027),.00054),random.choice(['油泥','氧化点','缝']),8)

# Epipremnum: alternating petioles, a bent midrib with heart-shaped basal lobes
layer('07d · 绿萝 | Golden pothos')
clear_parts(plant)
plant=group('绿萝',hutch,(.303,-.229,1.77))
mat('土陶','79462b',.61,0,'reed.jpg',(.41,.36),'lime')
mat('陶绿','36452c',.25,.1)
mat('老藤','58602d',.57)
mat('新藤','87913c',.44)
mat('嫩脉','9ea753',.52)
mat('叶痕','725938',.6)
for i in range(6):
    m=mat('绿萝叶'+str(i),'476322',.38 if i%2 else .45,0,'vine%d.jpg'%i,nrm='vine')
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Specular IOR Level'].default_value=.297
    p.inputs['Subsurface Weight'].default_value=.049;p.inputs['Subsurface Scale'].default_value=.003
    p.inputs['Sheen Weight'].default_value=.112
    nt=m.node_tree;tr=nt.nodes.new('ShaderNodeBsdfTranslucent');mix=nt.nodes.new('ShaderNodeMixShader')
    tr.location=(92,-246);mix.location=(384,146);mix.inputs[0].default_value=.23
    nt.links.new(p.inputs[0].links[0].from_socket,tr.inputs[0])
    nt.links.new(p.outputs[0],mix.inputs[1]);nt.links.new(tr.outputs[0],mix.inputs[2])
    outmat=nt.nodes.get('Material Output');outmat.location=(655,136)
    nt.links.new(mix.outputs[0],outmat.inputs[0])
spin(plant,'盆托',[(.098,0),(.112,.003),(.126,.017),(.124,.021),(.118,.021),(.115,.011),(.089,.008)],'土陶')
spin(plant,'花盆',[(.077,.008),(.092,.019),(.124,.141),(.135,.147),(.136,.172),(.128,.176),(.124,.17),(.117,.15),(.087,.061)],'陶绿')
collar(plant,.144,.129,.0035,'黄铜');collar(plant,.173,.133,.0035,'陶绿')
cy(plant,'土',(0,0,.14),.115,.022,'褐')
for j in range(36):
    a=j*2.4;rr=r(.01,.099)
    ball(plant,'盆土',(rr*cos(a),rr*sin(a),.151),(r(.005,.013),.011,.005),random.choice(['褐','焦痕','叶痕']),10)
