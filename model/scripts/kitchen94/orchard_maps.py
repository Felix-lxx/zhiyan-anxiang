"""Deterministic continuous cylindrical material fields for the kitchen's market produce."""
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
target=Path(__file__).resolve().parent / 'tex'
W,H=1024,768
X,Y=np.meshgrid((np.arange(W,dtype='f')+.5)/W,1-(np.arange(H,dtype='f')+.5)/H)
def sat(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)
def field(w,h=None,x=X,y=Y):
    if not h:h=max(3,round(w*.66))
    lattice=rng.standard_normal((h+4,w),dtype='f')
    return cv2.remap(lattice,(w*x).astype('f'),(h*y+2).astype('f'),cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)
def tint(weight,color):
    return np.float32(weight)[...,None]*np.float32(color)
def mix(a,b,t):
    return a+t[...,None]*(b-a)
def jpg(n,x):
    img=Image.fromarray(np.clip(x+.5,0,255).astype('uint8'))
    img.save(target/(n+'.jpg'),quality=96,subsampling=0)
def emit(k,diff,rough,h):
    label='orchard%d'%k
    rim=sat(np.minimum(Y,1-Y)*25)
    diff=mix(diff.mean(axis=1,keepdims=True),diff,.15+.85*rim)
    h=h*rim
    du=.5*(np.roll(h,1,axis=1)-np.roll(h,-1,axis=1))
    dv=np.gradient(h,axis=0)
    n=np.stack([du,dv,np.ones_like(dv)],axis=-1)
    n/=np.sqrt(1+du**2+dv**2)[...,None]
    jpg(label,diff);jpg(label+'_r',255*rough.clip(.14,.97));jpg(label+'n',127.5*(1+n))
    print(label,'sRGB',diff.mean((0,1)).round(2),'roughness',round(float(rough.mean()),3),'normal RMS',round(float(np.std(n[...,:2])),3),flush=True)
def eyes(count,rmin,rmax,ratio):
    # ellipsoidal cuticle breaks, with an uneven slender lip and dark hard centre
    d=np.full_like(X,9.)
    for _ in range(count):
        a=rng.integers(W)
        b=rng.integers(45,H-45)
        r=rng.uniform(rmin,rmax)
        s=rng.uniform(.44,ratio)
        ang=rng.uniform(0,6.28)
        ct,st=np.cos(ang),np.sin(ang)
        halo=int(r*2.8+2)
        yy,xx=np.mgrid[-halo:halo+1,-halo:halo+1]
        row,col=np.clip(b+yy,0,H-1),(a+xx)%W
        f=np.sqrt(((xx*ct+yy*st)/r)**2+((yy*ct-xx*st)/(r*s))**2)
        d[row,col]=np.minimum(d[row,col],f)
    return d
def pepper(k):
    mottled=field(6,4)*.63+field(12,9)*.31+field(31)*.225+field(87)*.11+field(189)*.07
    warp=X+.014*field(8,4)+.006*field(14,11)
    lines=field(53,8,warp)*.36+field(115,26,warp)*.17+field(246,97)*.115
    cells=field(337,291)*.69+field(592,418)*.43
    grain=field(W,H)
    light=sat(.457+.451*mottled+.19*lines+.22*(Y-.59))
    ripe=sat(.35*field(4,3)+.14*field(13,9)+.09*field(27,18)+.26*mottled+.077*lines+(1-Y)*.65-.31)
    diff=mix(np.float32([(83,111,30),(192,88,16),(22,50,16)][k]),np.float32([(162,169,57),(246,171,41),(68,98,27)][k]),light)
    diff=mix(diff,np.float32([(188,168,58),(182,38,12),(137,150,45)][k]),ripe*(.78 if k!=1 else .94))
    bot=np.exp(-(Y/.094)**2)
    top=sat((Y-.838)*5.6+.1*mottled+.073*lines)
    diff+=tint(top,[-27,-22,-12])+tint(bot,[-32,-21,-12])
    freckle=sat((cells+.083*grain-.946)*2.21)
    diff+=tint(lines*7+cells*2.9+grain*2.14+freckle*31,[1,.91,.44])
    d=eyes(39,1.5,6.3,.94)+cells*.091
    scar=sat((1.21-d)*2.57)
    lip=np.exp(-((d-.91)/.27)**2)
    hair=sat(1.6*field(330,37,X+.003*field(14,18))+.4*field(58)-2.92)*sat(.2+field(12,9))
    diff=mix(diff,np.float32([171,130,72]),.64*lip+.72*hair)
    diff=mix(diff,np.float32([73,46,18]),.83*sat((.93-d)*1.55))
    age=sat((lines*.67+field(18)*.31+mottled*.36-.36)*1.5)
    rough=.309+.034*mottled+.017*lines+.16*age+.043*freckle+.29*scar+.14*hair+.024*cells
    h=.74*mottled+.99*lines+.047*cells+.013*grain-.097*freckle-.72*scar+.31*lip+.18*hair
    emit(k,diff,rough,h)
def potato():
    patch=field(7,5)*.49+field(19)*.42+field(49)*.32+field(96)*.27+field(331)*.22+field(W,H)*.13
    grain=field(327)*.53+field(612,456)*.36+field(W,H)*.38
    mud=sat(.18+patch*.61+field(10,8)*.44+grain*.14+(abs(Y-.5)*.65))
    d=eyes(32,6,17,.93)+field(64)*.062+grain*.073
    socket=.73*sat(2-d)+.27*sat((1.2-d)*3)
    lip=np.exp(-((d-.844)/.196)**2)
    sprout=sat((.658-d+.03*grain)*3)
    spots=eyes(580,1.3,4.3,.87)+grain*.14
    pits=sat((1.27-spots)*2)
    diff=np.float32([186,139,76])+tint(patch*15+grain*10,[1,.9,.66])
    diff-=tint(mud*.65+.37*socket+.66*sprout+.83*pits,[109,90,45])
    diff+=tint(lip,[57,39,16])+tint(sat((.24-d)*4.2),[68,49,18])
    h=patch*.365+grain*.098+mud*.178-socket*2.43+lip*.77-.51*pits-.83*sprout
    emit(3,diff,.694+.056*patch+.089*mud+.06*grain,h)
def skin(k):
    # Sweep the dry skin's fibres from root plate to paper neck
    warp=X+.01*field(7,5)+.004*field(28,8)+.008*np.sin(2*np.pi*Y+X*6.2831853)
    fibre=field(226,14,warp)*.52+field(510,63,warp)*.26+field(101,17,warp)*.31
    strand=sat(fibre*1.722-.36)
    grain=field(390)*.36+field(W,H)*.23
    broad=field(24,7,warp)*.45+field(11,5)*.43+field(49,16,warp)*.21+fibre*.29
    end=sat((abs(Y-.5)-.25)*4.27+.16*broad)
    if k==4:
        pigment=sat((.36+field(28,6,warp)*.38+fibre*.42+broad*.35-Y*.44)*1.18)
        diff=np.float32([227,213,184])+tint(10*grain+10*fibre-6*broad,[1,.98,.81])-tint(pigment,[62,96,59])-tint(end,[41,48,54])
        emit(4,diff,.633+fibre*.075+end*.078+.034*grain,.263*fibre+.173*strand+.27*broad+.051*grain)
    else:
        cork=sat(.28+.386*fibre+.371*broad+sat((Y-.8)*5)+.19*grain)
        diff=mix(np.float32([73,97,28]),np.float32([146,127,68]),cork)+tint(grain*21+fibre*23-16*broad,[1,.93,.69])
        emit(5,diff,.562+.19*cork+.061*grain,.329*fibre+.363*strand+.603*broad+.086*grain)
if __name__=='__main__':
    for i in range(6):
        rng=np.random.default_rng(4475+i)
        if i<3:pepper(i)
        elif i==3:potato()
        else:skin(i)
