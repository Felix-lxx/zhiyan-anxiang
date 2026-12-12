# Hand-placed climbing stems; leaf coordinates are in the space of each node.
# Growing tip at t=1 and a chordate sinus where t=0.
random.seed(207)
mat('脉背','8d9e47',.61);mat('嫩芽','a3ab42',.47)
mat('枯梗','996539',.59);mat('叶鞘','7f8935',.52)
def blade(root,node,basepoint,vec,norm0,shape,material,rotation,curl,lean,young=False):
    t0=V(basepoint);direction=V(vec);size=direction.length
    f=direction.normalized();e=f.cross(V(norm0)).normalized();b=e.cross(f).normalized()
    # scalloped, asymmetrical basal lobes and a curved drip tip
    broad=shape*size
    lobe=r(.103,.215);edgephase=r(.1,tau);slip=r(-.111,.099)
    rip=r(.014,.049);fold=r(.086,.232) if not young else .532
    bias=r(-.15,.14);hook=r(.048,.181)
    rows=looppts([(.007,0,0),(.292,-lobe*.63,.028),(.65,-lobe,.073),(.893,-lobe*.59,.138),(.996,.06,.225),(.973,.259,.347),(.823,.466,.482),(.575,.648,.646),(.343,.788,.795),(.132,.898,.918),(.009,1,1)],4)
    def at(i,s):
        w,z,t=rows[i]
        half=math.copysign(1.,s)
        a=rotation*(t-.28)+.14*sin(4*t+edgephase)
        side=e*cos(a)+b*sin(a)
        face=b*cos(a)-e*sin(a)
        q=abs(s)
        shape=w*broad*(1+slip*s+.019*sin(t*22+half*2+edgephase)*q**3)
        x=s*shape+broad*bias*sin(pi*t)+broad*lean*t**4
        y=(t+(z-t)*q**1.45+q*s*slip*.274*w)*size
        vein=.0085*cos(41*t+3.7*q-7.3*q*q)*w*(1-q*.75)
        freeEdge=q**2.5*(rip*sin(18*t+edgephase+s*.71)+.047*sin(10*t+half*edgephase))
        roll=w*(.041*math.exp(-q*29)-fold*q**1.22+freeEdge+vein)
        h=size*(curl*sin(pi*t)-hook*t**6)+broad*roll
        return t0+f*y+side*x+face*h+V((0,0,size*(.141*sin(pi*t)-.108*t**3)))
    vs=[];uv=[]
    for i in range(41):
        w,zz,t=rows[i]
        for j in range(19):
            s=(j-9)/9
            vs.append(at(i,s));uv.append((j/18,.006+.988*t))
    objleaf=mesh('心叶 · '+str(material),root,vs,grid(19,41),'绿萝叶'+str(material),uv=uv,sm=True,thin=True)
    line(root,'叶中脉',[at(i,0) for i in range(35)],[size*(.0055-.000151*i) for i in range(35)],'脉背' if material in [1,3,4] else '新藤',6)
    for s in [-1,1]:
        for j0 in [11,15,19,23,27]:
            pts=[at(j0+round((k/7)**1.16*6),s*k*.109) for k in range(8)]
            line(root,'细脉',pts,[.000271-.00003*k for k in range(8)],'新藤',5)
    v=t0-V(node)
    tubing(root,'叶柄',[node,V(node)+.42*v+V((0,0,.008)),t0-f*.009+V((0,0,-.002)),at(0,0)],.0017 if not young else .0011,'新藤',8)
    line(root,'鞘', [V(node),V(node)+v*.28+V((0,0,.005))],[.00258,.00128],'叶鞘',7)
    return objleaf
for i in range(33):
    a=i*2.3991+1.01;rr=r(.047,.174)
    start=V((cos(a),sin(a),0))*r(.017,.089)+V((0,0,.151))
    t0=V((rr*cos(a),rr*sin(a),r(.182,.35)+.047*cos(i)))
    # leave the lowest tier resting naturally on the lip
    t0.z=max(t0.z,.188)
    blade(plant,start,t0,(cos(a)*r(.091,.164),sin(a)*r(.104,.162),r(-.105,.118)),(r(-.67,.46),r(-.89,.19),r(.57,1)),r(.319,.488),random.choice([0,1,2,2,3,5]),r(-.77,.82),r(.044,.143),r(-.21,.22))
def trail(j,nodes,settings):
    g=group('垂藤 '+str(j),plant)
    nodes=list(map(V,nodes));pts=looppts(nodes,7)
    line(g,'茎蔓',pts,[.00305-.0021*i/len(pts) for i in range(len(pts))],'老藤',10)
    for ix,(dx,dy,dz,sz,w,normal,matidx) in enumerate(settings):
        i=ix+1;node=nodes[i];k=sz/.15
        ball(g,'茎节',node,(.00328,.00398,.0041),'老藤',10)
        if ix%3!=2:
            off=V((r(-.006,.011),r(.002,.009),-.004))
            line(g,'气根',[node,node+off,node+off*1.18+V((.001,.001,-r(.004,.017)))],[.00168,.00112,.00033],'枯梗',7)
        petiole=V((dx,dy,.46))*k*r(.037,.066)
        pt=node+petiole
        d=V((dx,dy,dz)).normalized()*sz
        if pt.y>-.216 and pt.x<.434 and pt.z<.094:d.x=max(d.x,.373-pt.x)
        blade(g,node,pt,d,normal,w,matidx,r(-.88,.79),r(.056,.134),r(-.126,.208),ix==len(settings)-1)
A=(-.98,-.61,.443);E=(-.48,-.94,.58);F=(-.63,-.17,.83);G=(.255,-.93,.41);K=(-.96,.36,.62)
trail(1,[(.006,-.036,.146),(.097,-.118,.219),(.185,-.201,.247),(.254,-.283,.171),(.284,-.28,.104),(.278,-.254,.001),(.216,-.268,-.077),(.194,-.251,-.185),(.226,-.246,-.282),(.209,-.23,-.358),(.208,-.234,-.474),(.24,-.225,-.541)],[
    (-.74,-.446,-.08,.163,.41,A,3),(.121,-.898,-.48,.178,.462,F,0),(-.793,-.38,-.52,.17,.42,A,1),(.802,-.31,-.56,.146,.442,E,2),
    (-.51,-.28,-.77,.151,.398,A,5),(.65,-.4,-.51,.13,.415,E,3),(-.289,-.43,-.92,.125,.397,A,2),(.8,-.311,-.84,.122,.44,A,1),(-.41,-.386,-.872,.098,.402,F,5),(.34,-.26,-.92,.079,.36,E,4)])
trail(2,[(0,0,.146),(.139,-.016,.231),(.248,-.085,.242),(.354,-.137,.183),(.446,-.176,.112),(.485,-.227,.062),(.479,-.235,-.051),(.427,-.226,-.143),(.442,-.209,-.245),(.493,-.208,-.359),(.488,-.216,-.464),(.49,-.185,-.571),(.522,-.177,-.673)],[
    (.452,-.523,.43,.18,.418,F,0),(.801,.012,.31,.163,.451,F,3),(.154,-.83,.03,.166,.41,A,5),(.786,-.122,-.17,.184,.411,E,3),(-.577,-.43,-.43,.141,.403,A,0),
    (.639,-.15,-.715,.159,.447,K,1),(-.45,-.417,-.567,.149,.405,E,0),(.75,-.23,-.662,.124,.402,A,5),(-.435,-.383,-.616,.117,.415,A,3),(.48,-.29,-.578,.106,.404,F,1),(-.002,-.408,-.891,.084,.402,E,4)])
trail(3,[(0,.018,.145),(.102,.063,.22),(.235,.061,.197),(.339,.043,.179),(.379,.002,.073),(.406,-.024,-.024),(.361,-.015,-.152),(.354,.013,-.244),(.39,.01,-.31)],[
    (.23,.55,.15,.152,.467,A,2),(.75,.51,-.16,.157,.413,E,5),(.66,-.32,.16,.176,.44,A,1),(.54,.23,-.72,.151,.403,E,0),(.46,-.512,-.72,.15,.47,A,3),(.34,.415,-.8,.139,.38,E,1),(.27,-.31,-.77,.107,.425,A,4)])
# a new runner, smaller translucent leaves at the end
trail(4,[(.021,-.014,.153),(.078,-.154,.211),(.17,-.232,.254),(.255,-.325,.237),(.363,-.39,.158),(.449,-.408,.106),(.502,-.403,.018)],[
    (-.29,-.54,-.551,.14,.443,A,2),(.42,-.653,.455,.152,.489,F,0),(-.28,-.68,-.52,.147,.447,A,3),(.264,-.628,-.38,.112,.464,F,1),(.65,-.443,-.127,.095,.384,E,4)])
random.setstate(state)
