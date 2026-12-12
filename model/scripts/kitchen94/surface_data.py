# Manufacture unique non-repeating PBR data in metre coordinates.
import numpy as np, cv2, math, os, sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
os.chdir(Path(__file__).resolve().parent/'tex')
rng=np.random.default_rng(4689)
rand=rng.uniform
def sz(w,h):
    global W,H,u,v
    W=w;H=h
    u,v=np.meshgrid((np.arange(W,dtype='f')+.5)/W,(np.arange(H,dtype='f')+.5)/H)
def n(w,h=None):
    return cv2.resize(rng.standard_normal((h or w,w),dtype='f'),(W,H),interpolation=cv2.INTER_CUBIC)
def sat(x):return x.clip(0,1)
def jpg(nm,x):
    Image.fromarray(x.clip(0,255).astype('uint8')).save(nm+'.jpg',quality=95,subsampling=0)
def tone(a,c):
    return a[:,:,None]*np.array(c,dtype='f')
def norm(nm,height):
    dy,dx=np.gradient(height)
    d=np.dstack([-dx,dy,np.ones_like(dy)])
    jpg(nm+'n',127.5*(1+d/np.linalg.norm(d,axis=2,keepdims=True)))
def tiled():
    sz(4096,1994)
    x=u*3.39;z=(1-v)*1.65
    f=n(14,7)*.44+n(31,16)*.36+n(83,40)*.28+n(240,120)*.26+n(620,290)*.15+n(1750,832)*.13
    grain=n(W,H)
    base=n(620,320)*.23+grain*.19
    # a machine-laid grid with individual small offsets and worn grout
    p=x/.15;q=z/.15
    dx=abs(p-np.round(p))*.15;dz=abs(q-np.round(q))*.15
    gap=np.minimum(dx,dz)+.00018*f+.00018*base
    mortar=sat((.00245-gap)*1700)
    bevel=sat((.0042-gap)*431)
    edge=np.exp(-gap*124)
    ix=p.astype(int);iz=q.astype(int)
    tile=rand(-1,1,(12,24)).astype('f')[iz,ix]
    # localized ageing from hood, frying, boiling and pooled run-off
    def bulb(X,Z,A,B):
        return np.exp(-((x-X+.007*f)/A)**2-((z-Z+.009*f)/B)**2)
    fumes=bulb(1.689,1.32,.212,.405)*.75+bulb(1.296,1.194,.182,.311)*.43+bulb(1.57,1.505,.452,.235)*.37
    splash=bulb(1.58,1.06,.594,.33)+.3*bulb(2.05,1.25,.43,.25)+.3*bulb(.78,1.02,.37,.27)
    lip=np.exp(-abs(z-1.595)*46)*sat((.45-abs(x-1.5))*16)
    skirt=np.exp(-abs(z-.847)*27)*sat((1.25-abs(x-1.45))*8)
    wipe=np.sqrt((x-1.505)**2+((z-.79)*.94)**2)
    wiper=np.sin(wipe*860+n(38,19)*.65)*.018+.20*np.exp(-((wipe-.423)/.036)**2)+.12*np.exp(-((wipe-.246)/.03)**2)
    smear=n(184,14)*.069+n(317,21)*.042+n(430,160)*.062
    drips=np.zeros_like(x);dots=np.zeros_like(x)
    for j in range(137):
        X=rand(1.065,1.937) if j<94 else rand(.4,2.63)
        Z=rand(.97,1.606) if j%3 else (1.584 if j<94 else rand(.934,1.494))
        length=min(Z-.828,rand(.03,.263) if j%3==0 else rand(.01,.126))
        w=rand(.00052,.00215);st=rand(.13,.65)
        path=[]
        for k in range(21):
            t=k/20; zz=Z-length*t
            path.append((int((X+.0016*math.sin(t*5+X*9)+.001*math.sin(zz*32)+rand(-.00042,.00042))*W/3.39),int((1-zz/1.65)*H)))
        cv2.polylines(drips,[np.array(path,np.int32)],False,st,max(1,int(2050*w)))
        cv2.ellipse(drips,path[-1],(int(w*1380)+1,int(w*2650)+1),0,0,360,st*1.1,-1)
    for j in range(8900):
        X=rng.normal(1.642 if j%3 else 1.27,.334 if j%4 else .63)
        Z=rng.normal(1.12,.208)
        rr=1+min(8,int(rng.exponential(.97)))
        cv2.ellipse(dots,(int(X*W/3.39),int((1-Z/1.65)*H)),(max(1,int(.78*rr)),rr),rand(-47,47),0,360,rand(.14,.89),-1)
    drips=cv2.GaussianBlur(drips,(9,9),1.17)
    dots=cv2.GaussianBlur(dots,(5,5),.69)
    patina=sat(fumes*(.386+f*.223+smear+base*.14-wiper)+splash*(.127+f*.067)+lip*(.49+f*.33)+skirt*(.41+f*.28)+drips*(.46+.15*f)+dots*.71*(.26+.74*sat(splash))+edge*(.125+.175*f)+.046*f)
    carbon=.62*sat((fumes*(.63+f*.39+smear*.54)+lip*.3+ .26*dots+.28*drips-.45)*1.85)
    color=np.array([235,223,201],dtype='f')+tone(tile,[6,6,7])+tone(f*4+grain*1.8,[1,1,1])-tone(mortar*(.99+base*.41),[106,101,93])-tone(bevel,[11,11,12])
    color=color*(1-tone(patina,[.81,.928,.961]))+tone(patina*(1-patina),[87,19,-24])
    color=color*(1-tone(carbon,[.61,.515,.38]))+tone(carbon,[11,8,6])
    jpg('hob',color)
    jpg('hob_r',255*sat(.243+tile*.044+f*.031+.032*grain+.42*mortar+.21*patina+.12*carbon-.16*dots))
    norm('hob',-bevel*1.92-mortar*.42+base*.073+mortar*(grain*.21+base*.3)+drips*.82+dots*.69+.38*patina+.12*n(152,83))
if 'wall' in sys.argv:tiled()

# Period enamel is painted under the glaze, continuous at the seam
def bloom(d,x,y,s,blue=False):
    def shape(x0,y0,rad,h,a,col,kind=0):
        path=[]
        for t in np.arange(0,math.tau,.23):
            dx=rad*math.cos(t)
            dy=h*math.sin(t)*(1+.3*math.cos(t))*(.48+.52*abs(math.sin(t)) if kind==1 else 1)
            path.append((x0+dx*math.cos(a)-dy*math.sin(a),y0+dx*math.sin(a)+dy*math.cos(a)))
        d.polygon(path,col)
    for ang in (-2.68,-2.18,2.47,2.98,.64,1.09,-.79):
        x0=x+1.48*s*math.cos(ang);y0=y+1.21*s*math.sin(ang)
        for l in (-1,0,1):
            a=ang+.48*l
            xx=x0+.53*s*math.cos(a);yy=y0+.44*s*math.sin(a)
            shape(xx,yy,.83*s,.29*s,a,('#597478' if l else '#85946c') if not blue else '#66869e',1)
            d.line((x,y,xx+.55*s*math.cos(a),yy+.55*s*math.sin(a)),fill='#b0b294',width=max(1,int(s*.043)))
    for a,b,k in [(0,0,1),(-2.08,-.79,.51),(1.8,-1.16,.45)]:
        xx,yy=x+a*s,y+b*s
        for i,l in enumerate([9,8,7,6]):
            for j in range(l):
                an=math.tau*j/l+i*.81
                r=(.79-.189*i)*s*k
                px=xx+r*math.cos(an);py=yy+r*math.sin(an)
                shape(px,py,s*k*.49,s*k*.374,an,'#f6dfc2')
                shape(px,py,s*k*.455,s*k*.349,an,['#d98675','#c14e4b','#ac3333','#892127'][i] if not blue else ['#acc4c4','#8da6bb','#507499','#2c4a6f'][i])
                shape(px+.046*s*k,py,.34*s*k,.178*s*k,an-.42,['#f5ad84','#ef906d','#d56750','#b54334'][i] if not blue else '#98b6c1')
        for j in range(14):
            rr=s*k*.21*rand(.2,1);t=rand(0,6.283)
            shape(xx+rr*math.cos(t),yy+rr*math.sin(t),s*.052*k,s*.04*k,t,'#e9ba68' if not blue else '#4b698f')
def ware():
    sz(2048,512)
    for nm,col in [('enamel','#e8dfbe'),('teacup','#f2ebd4'),('blueware','#ebe7d6'),('flask','#9e2415')]:
        im=Image.new('RGB',(W,H),col);d=ImageDraw.Draw(im)
        if nm=='enamel':
            for t in [0.61,0.39,.145,.855]:bloom(d,W*t,297,60)
        elif nm=='teacup':
            for t in [.5,.187,.84]:bloom(d,W*t,278,90)
        elif nm=='flask':
            for t in [.5,.18,.826]:
                for j in range(3):bloom(d,W*t+64*math.sin(3*j+1),133+j*130,44+j*5)
            for j in [37,42,463,470]:d.line((0,j,W,j),fill='#ce974a',width=4)
        else:
            for j in range(10):bloom(d,(j+.5)*W/10,231,31,True)
            for j in [14,38,421,430]:d.line((0,j,W,j),fill='#365278',width=6)
        f=n(33,8)*.48+n(63,18)*.37+n(201,49)*.32+n(660,133)*.25+n(W,H)*.21
        wear=sat(1.1*np.exp(-v*20)+1.24*np.exp(-(1-v)*18)+f*.47+sat(n(335,12)-.55)*.13-.52)
        chip=sat((19*wear+6*f+3*n(W,H)-21)*.79)
        c=np.float32(im)+tone(f*4+n(W,H)*2.6,[1,.97,.82])
        c=c*(1-tone(wear,[.205,.268,.329]))*(1-tone(chip,[.79,.88,.92]))+tone(chip,[24,14,7])
        jpg(nm,c);jpg(nm+'_r',255*sat(.251+.052*f+.26*wear+.12*chip))
        norm(nm,-.86*chip+.043*f)
    sz(1536,512)
    for nm,base in [('alum',[194,190,178]),('kettle',[177,173,162]),('wok',[56,51,45])]:
        f=n(19,6)*.47+n(52,18)*.31+n(147,52)*.26+n(297,99)*.25+n(W,H)*.25
        lines=n(9,500)*.28+n(110,417)*.17+n(W,H)*.19
        scratches=np.zeros_like(u)
        for j in range(1080):
            xx=int(rand(0,W));yy=int(rand(0,H))
            cv2.line(scratches,(xx,yy),(xx+int(rng.normal(4,27)),yy+int(rng.normal(0,9))),rand(-1,1),1)
        chips=sat((f+n(W,H)*.45-1.15)*1.65)
        tarn=sat(f*.4+np.exp(-np.minimum(v,1-v)*14)*.76+.16*n(138,6)-.21)
        heat=sat((v-.59)*2.33+f*.13+lines*.07)
        color=np.float32(base)+tone(lines*17+f*9+scratches*29,[1,1,1])
        color=color*(1-tone(tarn,[.23,.31,.38])-tone(chips,[.41,.52,.56])-tone(heat,[.28,.34,.4]))
        jpg(nm,color);jpg(nm+'_r',255*sat((.29 if nm!='wok' else .39)+f*.058+lines*.057+scratches*.12+tarn*.12+chips*.15))
        norm(nm,lines*.127+scratches*.186+chips*.15)
    sz(768,384)
    pits=np.zeros_like(u)
    for i in range(11500):
        cv2.circle(pits,(int(rand(0,W)),int(rand(0,H))),1 if i%6 else 2,rand(.34,1),-1)
    pits=cv2.GaussianBlur(pits,(7,7),1.07)
    f=n(24,11)*.37+n(79,42)*.28+n(W,H)*.32
    for i,p in enumerate([[231,120,22],[215,94,21],[241,149,35]]):
        c=np.float32(p)+tone(f,[13,19,13])-tone(pits,[43,31,5])-tone(sat((v-.85)*4+n(12,5)*.10),[23,9,2])
        c-=tone(sat(f+n(7,4)*.16-1.12),[130,93,4])
        jpg('peel'+str(i),c)
    norm('peel',-.97*pits+.073*f)
    sz(1024,512)
    f=n(W,H)*.38+n(221,128)*.26+n(12,7)*.29
    jpg('glass_r',255*sat(.174+f*.066+.24*sat(n(86,8)*.45+f*.31-.4)+.21*sat(f-.68)))
    norm('glass',n(32,16)*.32+f*.037)
    jpg('grain',np.float32([221,202,162])+tone(n(W,H)*22+f*12,[1,1,1]))
if 'ware' in sys.argv:ware()

def prints():
    sz(1024,480)
    for i,(title,sub,ink,paper,logo) in enumerate([
        ('陈醋','传统酿造','#223f38','#dcc892','双鱼'),
        ('酱油','特级黄豆','#82251b','#e1b469','丰收'),
        ('菜籽油','压榨纯香','#b23719','#edce73','红花'),
        ('黄酒','糯米酿制','#712019','#e4c694','古桥'),
        ('辣椒酱','香辣可口','#8c1910','#c99b60','湘味'),
        ('味精','晶体纯鲜','#255572','#e7dab4','梅花'),
        ('胡椒粉','研磨细粉','#854c1b','#e1c783','双塔'),
        ('洗洁精','清新柠檬','#286977','#fcdf66','百花'),
        ('茉莉花茶','特级花茶','#9f3a1a','#c5a056','春风')]):
        im=Image.new('RGB',(W,H),paper)
        d=ImageDraw.Draw(im)
        def txt(x,y,t,size,c,face='simkai.ttf',s=0):
            d.text((x,y),t,font=ImageFont.truetype('C:/Windows/Fonts/'+face,size),anchor='mm',fill=c,stroke_width=s)
        d.rectangle((6,10,W-6,H-10),ink)
        d.rectangle((11,16,W-11,H-16),paper,outline='#b79350',width=6)
        d.rectangle((27,30,W-27,H-30),outline=ink,width=4)
        for a in range(0,2):
            x0=46+a*694
            d.rectangle((x0,53,x0+233,420),outline=ink,width=3)
            txt(x0+116,86,(title+'说明') if a==0 else '产品合格',32,ink,'simhei.ttf')
            for k,line in enumerate((['存放于阴凉干燥处','使用后旋紧瓶盖','生产日期见瓶盖','请妥善保管','南巷食品厂'] if not a else ['精选原料加工','品质检验合格','出厂编号  0306','生产批号  9404','中国制造'])):
                txt(x0+116,146+38*k,line,25,ink,'simsun.ttc')
            for k in range(3):d.line((x0+19,351+17*k,x0+208,351+17*k),ink,width=2)
        if i%2:
            d.rounded_rectangle((296,14,728,464),77,ink,outline=paper,width=6)
            d.rounded_rectangle((312,29,712,445),74,outline=paper,width=2)
        else:
            d.ellipse((265,5,759,475),fill=paper,outline=ink,width=6)
            d.ellipse((278,15,746,465),outline=ink,width=3)
        fg=paper if i%2 else ink
        d.ellipse((437,24,587,124),fill='#a93420',outline='#f4d58d',width=4)
        txt(512,72,logo,48,'#f8dda6',s=1)
        txt(512,163,sub,40,fg,'simsun.ttc',1)
        txt(512,263,title,321//len(title),fg,'simkai.ttf' if i!=5 else 'SIMLI.TTF',2)
        txt(512,380,'南巷食品厂' if i!=7 else '日用化工厂',35,fg,'simsun.ttc',1)
        for k in range(12):
            t=k*.524
            for x0 in (357,668):
                cx=x0+31*math.cos(t);cy=100+27*math.sin(t)
                d.ellipse((cx-5,cy-5,cx+5,cy+5),fg)
        f=n(22,11)*.4+n(63,31)*.36+n(170,85)*.29+n(W,H)*.35
        fray=sat((f*.9+np.exp(-np.minimum.reduce([u,v,1-u,1-v])*27)*1.19-.99)*1.86)
        dis=sat(n(11,5)*.35+f*.31+fray*.22)
        c=np.float32(im)*(1-tone(dis,[.27,.32,.36])-tone(fray,[.86,.86,.86]))+tone(fray,[150,121,83])+tone(f*11,[1,1,.8])
        jpg('wrap%d'%i,c)
if 'print' in sys.argv:prints()


def detail():
    sz(1024,1024)
    f=.37*n(6)+.3*n(18)+.26*n(41)+.19*n(81)+.15*n(185)+.1*n(479)+.087*n(W)
    light=1-.107*v+.008*f
    for i,(l,y,h,w) in enumerate([(.023,.024,.27,.297),(.342,.024,.27,.319),(.683,.024,.27,.293),(.023,.334,.64,.297),(.342,.334,.64,.319),(.683,.334,.64,.293)]):
        pass
    # blank outdoor light. The falloff belongs to the recessed glazing.
    edge=np.minimum.reduce([u,1-u,v,1-v,abs(u-.325),abs(u-.68),abs(v-.306)])
    grime=sat(np.exp(-edge*37)*(.58+f*.62+.09*n(187,14))+.07*f+.05*n(338,9))
    jpg('outside',np.float32([225,237,248])*light[:,:,None]+tone(v,[19,9,-5])-tone(grime,[37,35,31]))
    jpg('window_r',np.maximum(12,40+176*grime+f*17))
    norm('window',n(19)*.74+.093*f+.06*grime*n(512))
    f=.45*n(9)+.35*n(32)+.25*n(112)+.16*n(512)+.1*n(1024)
    rust=sat((f+.24*n(32,244)-.35)*2.3)
    jpg('rust',np.float32([90,80,64])+tone(f,[19,16,12])+tone(rust,[42,5,-12])-tone(sat(n(350)*.66+f-1),[52,50,46]))
    norm('rust',rust*.63+.25*f)
    sz(384,640)
    for j,col in enumerate([[65,92,30],[103,122,36],[47,78,21],[102,128,39],[124,139,44],[82,110,40]]):
        t=1-v;x=np.abs(u*2-1)
        vein=np.exp(-((x/(.018-.013*t))**2))
        f=.48*n(6,9)+.41*n(11,24)+.29*n(47,60)+.147*n(89,114)+.096*n(246,378)
        arc=(t-.35*x**1.4+.018*np.sin(x*8+v*8))*(6+j*.28)+.153*np.sign(u-.5)
        branch=np.exp(-((np.sin(arc*np.pi)/.066)**2))*(1-x)*sat(t*5)
        ff=n(12,6)*.19+f*.42+.36*n(38,24)+.18*n(142,181)
        streak=ff+np.sin(arc*np.pi*2)*.055
        marbling=sat((streak-.386-.125*(j%3))*1.92)
        yellow=sat((f+.12*n(66)-.82+.18*x)*1.6)
        c=np.float32(col)+tone(marbling,[77,58,28])+tone(yellow,[39,14,2])+tone(vein+branch*.74,[57,55,26])+tone(f*11+np.sin(arc*np.pi*2)*2.8+n(W,H)*2.1-x*7,[1,.91,.42])
        jpg('vine'+str(j),c)
        if j==0:norm('vine',vein*.58+branch*.26+f*.12+.024*n(W,H))
if 'detail' in sys.argv:detail()


# Additional material data for the hand-built set. All maps originate in physical surface coordinates.
def livedin():
    import calendar
    sz(1096,1096)
    im=Image.new('RGB',(W,H),'#b52d1b');d=ImageDraw.Draw(im)
    for x0 in (39,1057):
        for y0 in (39,1057):
            for k in range(9):
                rr=rand(12,55);x0a=x0+rand(-49,49);y0a=y0+rand(-49,49)
                d.ellipse((x0a-rr,y0a-rr,x0a+rr,y0a+rr),outline='#d89133',width=3)
    for i in range(520):
        x0=rand(0,W);y0=rand(0,H);rr=rand(.45,3.9)
        d.ellipse((x0-rr,y0-rr,x0+rr,y0+rr),fill='#e1a343')
    for j in range(4):
        a=j*math.pi/2
        for i in range(13):
            xx=548+math.cos(a)*rand(371,464)-math.sin(a)*rand(-83,83);yy=548+math.sin(a)*rand(371,464)+math.cos(a)*rand(-90,90)
            bloom(d,xx,yy,rand(3,11))
    d.text((549,538),'福',font=ImageFont.truetype('C:/Windows/Fonts/simkai.ttf',730),fill='#201507',anchor='mm',stroke_width=15)
    f=n(15)*.4+n(121)*.3+n(410)*.31+n(1024)*.23
    wipe=sat((abs(u-.5)+abs(v-.5)-.395)*6+.43*f)+.1*f
    jpg('redpaper',np.float32(im)+tone(f*14,[1,.82,.7])+tone(wipe,[28,24,19]))
    sz(1000,910)
    im=Image.new('RGB',(W,H),'#dfd0ab');d=ImageDraw.Draw(im)
    def pr(x0,y0,txt,size,col,face='simhei.ttf'):
        d.text((x0,y0),txt,font=ImageFont.truetype('C:/Windows/Fonts/'+face,size),fill=col,anchor='mm')
    red='#992319';ink='#383429'
    pr(495,125,'1994',195,red,'timesbd.ttf');pr(160,164,'六月',72,red,'simkai.ttf');pr(834,164,'甲戌年',54,ink,'simsun.ttc')
    for j,k in enumerate('日一二三四五六'):pr(95+135*j,280,k,43,red if j in [0,6] else ink,'simsun.ttc')
    for i,row in enumerate(calendar.Calendar(firstweekday=6).monthdayscalendar(1994,6)):
        for j,k in enumerate(row):
            if k:pr(95+135*j,388+105*i,str(k),62,red if j in [0,6] else ink,'timesbd.ttf')
    for j in (240,313,851,857):d.line((35,j,W-35,j),red,width=3)
    d.ellipse((625,452,777,535),outline='#984821',width=4)
    jpg('june',np.float32(im)+tone(4*n(W,H)+4*n(39)+5*n(8)+2*n(100,2),[1,1,1])-tone(np.exp(-np.minimum.reduce([u,v,1-u,1-v])*29),[25,31,36]))
    # cloth, woven in two independent stripe patterns with dirty hems
    for j in range(2):
        sz(640,1200)
        weave=4*np.sin(u*W*1.68)+5*np.cos(v*H*1.9)+n(W,H)*6
        seam=np.minimum.reduce([u,1-u,v,1-v]); edge=sat(.6*n(9,17)+.22*n(51,89)+.65*np.exp(-seam*12)+.5*np.exp(-abs(v-.897)*21))
        stripe=(np.abs(np.sin((u+.02*j)*math.pi*(4+j)))<.154)*.39
        stripe+=(np.abs(np.sin(v*math.pi*(11 if j else 4)))<.157)*(.35 if j else .73)
        stripe+=(np.abs(v-.934)<.013)*.44+(np.abs(v-.883)<.006)*.41+(np.abs(u-.093)<.027)*.28
        jpg('dishrag'+str(j),np.float32([223,208,187])+tone(weave+6*n(111,197),[1,1,1])-tone(stripe,[42,118,95])-tone(edge,[46,53,60]))
        norm('dishrag'+str(j),weave*.013+.056*n(38,61))
    sz(2072,3208)
    x=3.12*u-1.44;y=v*4.83
    f=n(14,22)*.31+n(33,49)*.35+n(131,195)*.28+n(351,532)*.22+n(W,H)*.17
    dx=np.abs(x/.30-np.round(x/.30))*.3;dy=np.abs(y/.30-np.round(y/.30))*.3
    tile=rand(-1,1,(18,13)).astype('f')[np.floor(y/.30).astype(int),np.floor(x/.30).astype(int)+5]
    dist=np.minimum(dx,dy)+f*.00066
    line=sat((.00255-dist)*854);edge=np.exp(-abs(dist)*141)
    e=np.minimum.reduce([abs(1.155-x)+np.maximum(y-2.55,0),abs(.562-y)+np.maximum(-.689-x,0),abs(x+1.44),abs(1.68-x),abs(y-4.83)])
    feet=np.exp(-e*7.25);rs=abs(np.sqrt((x-.525)**2+(y-.78)**2)-.284)
    scuff=sat(f*.43+feet*(.32+f*.23)+.092*np.exp(-rs*44)+edge*.14-.183)
    t=sat(.04+scuff*.49+feet*.28+.43*line+.16*edge+.047*f)
    c=np.float32([185,157,133])+tone(tile,[12,11,11])+tone(f*10+n(450,800)*2.6,[1,1,1])-tone(t,[135,122,108])
    jpg('kitchenfloor',c);jpg('kitchenfloor_r',255*sat(.296+.033*tile+.051*f+.135*feet+.28*line-.048*scuff))
    norm('kitchenfloor',-.88*line-.86*edge+.088*f+.058*n(765,1360))
    sz(768,1024)
    for j in range(6):
        f=.41*n(8)+.35*n(25)+.28*n(74)+.24*n(269)+.22*n(W,H)
        side=np.minimum(u,1-u);edge=np.minimum.reduce([side,v,1-v]);skirt=np.exp(-abs(1-v)*11)
        hand=np.exp(-((u-.87)/.096)**2-((v-.213)/.119)**2)
        wear=sat(.43*f+.42*skirt+.28*hand+.39*np.exp(-edge*19)+.13*n(74,7)-.179)
        chip=sat((.523*f+.15*n(360)+.37*wear+.14*skirt+.4*np.exp(-edge*126)-.995)*5)
        col=np.float32([214,196,163])+tone(f*8+n(7)*3+n(W,H)*2,[1,1,1])-tone(.45*wear+.66*chip+.14*skirt,[135,143,122]);jpg('distress'+str(j),col)
        if j==0:norm('distress',.102*f-.747*chip)
    sz(640,640)
    for j,basecol in enumerate(([112,125,50],[183,139,54],[58,89,30],[177,162,84])):
        s=.52*n(22)+.34*n(89)+.37*n(640)+.37*n(10,4)
        jpg('produce'+str(j),np.float32(basecol)+tone(s*16,[1,.95,.52])-tone(sat(s-.84),[87,76,34]))
    norm('produce',s*.159)
if 'livedin' in sys.argv:livedin()
