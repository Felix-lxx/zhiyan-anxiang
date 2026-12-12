# Parametric UV maps in physical proportions. No external sources.
from pathlib import Path
exec(Path('materials.py').read_text('utf-8-sig').split('for src,name')[0])
rng=np.random.default_rng(5522)
def init(x,y):
    global W,H,u,v
    W=x; H=y
    v,u=np.mgrid[0:H,0:W].astype('f')
    v=1-v/(H-1);u=u/(W-1)
def g(q):return np.exp(-q*q)
def multi(w,h):
    return sum(noise(max(2,int(w*k)),max(2,int(h*k)))*r for k,r in [(1,.46),(3,.33),(7,.26),(16,.21),(33,.16)])
for j,(w,h,ww,hh) in enumerate([(.097,2.08,168,2310),(.095,2.08,168,2310),(.518,.128,928,210),(.48,.72,864,1160),(.48,.72,864,1160),(.082,2.16,160,2400),(.52,.081,880,152)]):
    init(ww,hh)
    x=u*w;z=v*h
    d=np.minimum.reduce([x,w-x,z,h-z])
    along=h>w
    wear=multi(ww/28,hh/28); tint=multi(ww/120,hh/120);stipple=noise(W,H)
    brush=noise(ww//2,hh//100) if along else noise(ww//130,hh//2)
    patina=multi(ww/62,hh/62)
    base=([206,187,147] if j!=4 else [205,188,152])
    kicks=np.exp(-z/.096)*(1 if h>1 else .35)
    rub=np.exp(-d/.0047)
    hand=g((z-.95)/.127)*(.75 if j==1 else .03)+(.29*g((x-.46)/.087) if j==2 else 0)
    streak=sat(.92*wear+brush*.43+patina*.5-.41)
    dust=sat(.14+wear*.23+tint*.24+stipple*.09+rub*.54+kicks*.54+hand*.49)
    lost=sat((rub*1.04+wear*.47+patina*.31+stipple*.14+kicks*.78+hand*.53+brush*.09-1.14)*4.5)
    abrasion=np.zeros_like(u)
    for i in range(int(270*w*h+25)):
        a=int(rng.integers(W));b=int(rng.integers(H));dr=rng.choice([-1,1])*rng.uniform(2,20)
        cv2.line(abrasion,(a,b),(a+int(dr*.28 if along else dr),b+int(dr if along else dr*.37)),rng.uniform(.14,.72),int(rng.integers(1,3)))
    lost=sat(lost+.76*abrasion*sat(.59+wear))
    lacquer=base+(3.9*brush+4*patina+stipple*2.1+4.2*tint-5*streak)[:,:,None]-dust[:,:,None]*[32,38,40]
    wood=[99,68,41]+(tint*16+brush*13+stipple*7)[:,:,None]
    name='foyer'+str(j)
    put(name,lacquer*(1-lost[:,:,None])+wood*lost[:,:,None])
    put(name+'_r',121+10*brush+13*patina-22*hand+51*lost+28*dust)
    normals(name,.14*brush+.062*stipple+.3*wear+.19*tint-lost*1.87,.55)
init(960,960)
# Orange peel rolled glass: scatter and transmission vary independently of the stipple.
bump=.5*noise(177)+.42*noise(320)+.34*noise(732)+.14*noise(67)
streak=multi(39,9)
dust=multi(14,14)
d=np.minimum.reduce([u,v,1-u,1-v])
grit=9*bump+5*streak+4*dust-26*np.exp(-d*38)
put('rolled',[147,153,140]+grit[:,:,None])
put('rolled_r',93+11*bump+13*streak+14*dust+20*np.exp(-d*42))
normals('rolled',cv2.GaussianBlur(bump,(3,3),.52),1.02)
init(768,768)
for j,base in enumerate([[127,53,49],[170,159,132],[61,73,91],[106,108,91]]):
    wft=np.sin(2*np.pi*212*v+noise(19)*.58);warp=np.sin(2*np.pi*235*u+noise(35)*.24)
    fade=multi(9,13)
    thin=noise(364,9)*2+noise(9,276)*2+noise(W)*3.2
    grain=fade*5+wft*4+warp*5+thin
    if j in [0,1]:
        grain+=-8*g(np.sin(13*np.pi*u)*8)-9*g(np.sin(13*np.pi*v)*8)
        grain+=7*g(np.sin(13*np.pi*u+.31)*8)+7*g(np.sin(13*np.pi*v-.31)*8)
        if j==1:grain+=-14*g(np.sin(6*np.pi*u)*3)-12*g(np.sin(6*np.pi*v)*3)
    put('workshirt'+str(j),base+grain[:,:,None])
    if j==0:normals('workshirt',.21*wft+.17*warp+thin*.042,.75)
