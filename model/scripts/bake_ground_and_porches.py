"""Weathered cement. Offline bake in metres, with dedicated drainage masks for each building."""
from pathlib import Path
import numpy as np, cv2 as cv, json, tempfile, math
from PIL import Image
cv.setNumThreads(3)
cache=Path(tempfile.gettempdir())/'zhiyan-aged-surfaces'
plan=json.loads((cache/'ground-plan.json').read_text('utf8'))['houses']
rng=np.random.default_rng(12893)
def clamp(a):return np.clip(a,0,1)
def img(key,a,q=93):
    Image.fromarray(np.clip(a,0,255).astype('uint8')).save(cache/(key+'.jpg'),quality=q,subsampling=0)
def blur(a,s):
    return cv.GaussianBlur(a,(0,0),s)
def noise(w,h,dx,dy=None):
    return cv.resize(rng.standard_normal((max(2,round(h/(dy or dx))),max(2,round(w/dx))),dtype='f'),(w,h),interpolation=cv.INTER_CUBIC)
def field(width,height,p):
    global x,y,w,h,coarse,medium,det,pits,grain,fuzz,texel
    texel=p;w=round(width*p);h=round(height*p)
    x=np.linspace(0,width,w,dtype='f')[None,:]
    y=np.linspace(height,0,h,dtype='f')[:,None]
    coarse=noise(w,h,.82*p);medium=noise(w,h,.17*p);det=noise(w,h,.034*p)
    fuzz=noise(w,h,.008*p)
    raw=np.asarray(Image.open(Path(__file__).parent/'textures'/'concrete-grain.jpg').convert('L'),dtype='f')
    raw=raw-blur(raw,7);raw/=max(1,raw.std())
    raw=cv.resize(raw,(round(p*3.8),round(p*3.8)),interpolation=cv.INTER_AREA)
    grain=cv.copyMakeBorder(raw,0,max(0,h-len(raw)),0,max(0,w-len(raw)),cv.BORDER_REFLECT)[:h,:w]
    grain=grain/max(.15,grain.std())
    grain=.82*grain+.45*rng.standard_normal((h,w),dtype='f')
    pits=clamp((.35*det+.31*fuzz-grain-1.91)*2.2)
def output(key,tone,dirt,rel,rough=203):
    r=tone+6+1.8*medium+1.8*dirt
    b=tone-10-1.1*medium-4.5*dirt
    img(key,np.dstack([r,tone,b]))
    img(key+'-r',rough+5*medium+6*grain+pits*14+dirt*11,86)
    a=rel+grain*.37-pits*1.8
    a=cv.GaussianBlur(a.astype('f'),(3,3),.5)
    X=cv.Sobel(a,-1,1,0)*.073;Y=cv.Sobel(a,-1,0,1)*.073
    mag=1/np.sqrt(1+X*X+Y*Y)
    img(key+'-n',np.dstack([127.5*(1-X*mag),127.5*(1+Y*mag),127.5*(1+mag)]),90)
    print('baked',key,w,h,flush=True)
def cracks(paths):
    paper=np.zeros((h,w),np.uint8)
    def fault(u,v,ang,ln,strength,branch):
        while ln>0:
            old=(round(u*texel),h-round(v*texel))
            step=rng.uniform(.012,.075)
            direction=ang+rng.normal(0,.41)
            u+=math.cos(direction)*step;v+=math.sin(direction)*step
            cv.line(paper,old,(round(u*texel),h-round(v*texel)),int(strength*min(1,ln/.13)*rng.uniform(167,255)),max(1,int(.0045*texel)),cv.LINE_AA)
            if branch and rng.random()<.11:fault(u,v,ang+rng.choice([-1,1])*.83,.32*ln,.71,False)
            ang+=rng.normal(0,.13);ln-=step
    for a in paths:fault(*a,1,True)
    z=paper.astype('f')/255
    return z,blur(z,.021*texel)
def base():return 5.4*coarse+4.6*medium+3.5*det+3.4*fuzz+6*grain-15*pits
def apron(key,info):
    (l,b,_),(r,t,_)=info['extents'];a,d=info['wall'][0]
    field(r-l,t-b,min(146,int(4160/(r-l))))
    X=x+l;Y=y+b
    wall=np.maximum(abs(X)+a,abs(Y)+d)
    edge=np.minimum(np.minimum(X-l,r-X),np.minimum(Y-b,t-Y))
    dust=clamp(1-wall/.43+.26*medium+.16*det+.09*fuzz)
    rim=clamp(1-edge/.105+.16*medium+.08*det)
    wet=0;traffic=0
    for u in info['pipes']:
        wet=wet+np.exp(-((X-u)**2/.133+(Y-d+.32)**2/.71))
    for u in info['doors']:
        traffic=traffic+np.exp(-((X-u)**2/.55+(Y-info['step'])**2/.71))
        wet=wet+.51*np.exp(-((abs(X-u)-1.42)**2/.14+(Y-info['step'])**2/.15))
    dirt=clamp(.9*dust+wet*(.62+.21*det+.19*medium)+.69*rim+.26*clamp(-coarse-.6)-traffic*.44)
    nex=int(round((r-l)/1.68));ney=int(round((t-b)/1.31))
    sx=(r-l)/nex;sy=(t-b)/ney
    # Unstaggered saw-cuts in poured cement, irregularly worn edges.
    Jx=x+.0027*det+.0016*fuzz+.0015*grain
    Jy=y+.0022*fuzz+.0034*medium
    joint=np.minimum(abs((Jx+.5*sx)%sx-.5*sx),abs((Jy+.5*sy)%sy-.5*sy))
    bed=clamp(1-joint/.012)
    stain=np.exp(-joint/.052)*clamp(.45+.18*medium+.2*det)
    dye=cv.resize(rng.normal(0,4.4,(ney,nex)).astype('f'),(w,h),interpolation=cv.INTER_NEAREST)
    paths=[]
    for j in range(nex*2):
        u=int(rng.uniform(1,nex))*sx;v=rng.choice([0,sy,t-b,t-b-sy])
        paths.append((u,v,rng.uniform(.4,2.72)*(1 if v<(t-b)/2 else -1),rng.uniform(.3,1.5)))
    for j in range(ney):
        u=rng.choice([0,r-l]);paths.append((u,j*sy,rng.uniform(-.88,.88)+(math.pi if u else 0),rng.uniform(.35,1.0)))
    split,soak=cracks(paths)
    erosion=clamp(1.15*det+.8*fuzz+medium*.6+.14*grain+1.3*dirt-2.26)
    wicking=clamp(1-wall/.78+.17*medium+.08*fuzz)*clamp(.61+.22*det+.15*medium)
    tone=131+base()+dye-35*dirt-42*bed-20*stain-48*split-28*soak-18*erosion+6*traffic-27*wicking
    output('court-apron-'+key,tone,dirt,-6.1*bed-3.8*split-1.3*erosion+.23*det,202-traffic*16)
def vertical(key,width,height,p,mode):
    field(width,height,p)
    z=y/height
    long=noise(w,h,.105*p,.89*p)
    streak=noise(w,h,.019*p,.48*p)
    damp=clamp(.58+.24*long+.15*streak+.11*medium+.11*det)
    drip=np.exp(-z[::-1,:]*(1.24 if mode==1 else 3.3))*damp
    soil=clamp(1-z*(5.6 if mode==0 else 2.7)+.14*medium+.12*det+.09*fuzz)
    dirt=clamp(drip+.89*soil+.13*clamp(-medium))
    if mode==1:dirt=clamp(1.25*drip+.36*soil)
    if mode==2:dirt=clamp(1.08*soil+.33*drip)
    raw=medium*.55+.77*det+.39*fuzz+.14*grain+1.4*dirt+.22*long
    chip=clamp((raw-2.17)*4.5)
    lip=clamp((raw-2.0)*6)-chip
    splits,shadow=cracks([(rng.uniform(.1,width),rng.choice([0,height]),rng.uniform(-2.3,2.3),rng.uniform(.05,.55)) for i in range(20)])
    line=clamp(streak+.52*long+.4*det-1)*np.exp(-z[::-1,:]*(2.34 if mode==1 else 8.1))
    tone=[134,129,128][mode]+base()-48*dirt+streak*drip*11-24*chip+12*lip-41*splits-24*shadow-24*line
    output(key,tone,dirt,-2.3*chip+.6*lip-3.5*splits+.22*det)
def terrace():
    field(6.4,3.4,426)
    foot=np.exp(-((x-3.2)**2)/.72)
    pad=np.minimum(np.minimum(x,6.4-x),np.minimum(y,3.4-y))
    sweep=clamp(1-pad/.35+.2*medium+.11*det)
    dirt=clamp(.72*sweep+.21*coarse+.24*medium+.11*det+.12*clamp(-fuzz)-foot*.42)
    pore=clamp(det+fuzz*.65+grain*.27+1.2*dirt-1.9)
    splits,shadow=cracks([(rng.uniform(.4,6.1),rng.uniform(.1,3.4),rng.uniform(0,6.28),rng.uniform(.16,.91)) for i in range(16)])
    tone=117+base()-38*dirt-19*pore+10*foot-45*splits-38*shadow
    output('court-landing',tone,dirt,-2*pore-2.9*splits+.13*medium,208-22*foot)
if __name__=='__main__':
    for key,info in plan.items():apron(key,info)
    vertical('court-column',5.8,3.1,401,0)
    vertical('court-fascia',8.2,.41,455,1)
    vertical('court-curb',7.45,.31,405,2)
    terrace()
