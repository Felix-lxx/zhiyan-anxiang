"""Antialiased, metre-scaled fine aggregate and broken hairline traces over the site wear maps."""
from pathlib import Path
import json,tempfile,math,cv2 as cv,numpy as np
from PIL import Image
cache=Path(tempfile.gettempdir())/'zhiyan-aged-surfaces'
plan=json.loads((cache/'ground-plan.json').read_text('utf8'))
cv.setNumThreads(3)
rng=np.random.default_rng(45871)
def clip(a):return np.clip(a,0,1)
def grain(name):
    g=np.array(Image.open(Path(__file__).parent/'textures'/(name+'.jpg')).convert('L'),dtype='f')
    g-=cv.GaussianBlur(g,(0,0),3.4);return np.clip(g/g.std(),-2.7,3.2)
def surface(key):
    street=key=='street'
    w=8192 if street else 7168
    ppm=w/88.8
    old=np.array(Image.open(cache/('cx-'+key+'.jpg')))
    mask=np.zeros((w,w),np.uint8)
    def xy(x,y):return (round((44.4+x)*ppm),round((44.4-y)*ppm))
    for f in plan[key]:cv.fillPoly(mask,[np.int32([xy(*p) for p in f])],255)
    halo=cv.dilate(mask,np.ones((39,39),np.uint8))
    fine=grain('tar-aggregate' if street else 'concrete-grain')
    cr=np.zeros_like(mask)
    def breakline(x,y,start,length,weight,branch=1):
        pts=[(int(x),int(y))]
        a=start
        for j in range(int(length/.047)):
            a+=rng.normal(0,.43)+.24*(start-a)
            r=ppm*rng.uniform(.02,.076)
            x+=math.cos(a)*r;y+=math.sin(a)*r
            if x<=0 or y<=0 or x>=w-1 or y>=w-1 or not mask[round(y),round(x)]:break
            pts.append((round(x),round(y)))
            if branch and j>3 and rng.random()<.072:
                breakline(x,y,a+rng.choice([-1,1])*.91,rng.uniform(.18,.52),weight*.78,0)
        if len(pts)>2:cv.polylines(cr,[np.int32(pts)],False,int(weight),1,cv.LINE_AA)
    Y,X=np.where(mask[::7,::7])
    for i in rng.choice(len(X),size=250 if street else 283,replace=False):
        x=X[i]*7;y=Y[i]*7
        breakline(x,y,rng.uniform(0,6.28),rng.uniform(.49,2.05 if street else .77),rng.integers(130,235))
    new=np.zeros((w,w,3),np.uint8)
    for row in range(0,w,256):
        i=np.s_[row:row+256,:]
        yy,xx=np.mgrid[row:row+256,0:w].astype('f')
        j=rng.normal(0,.29,size=xx.shape).astype('f')
        warp=cv.resize(rng.standard_normal((32,w//8),dtype='f'),(w,256),interpolation=cv.INTER_CUBIC)
        raw=cv.remap(old,(xx+.5+warp*.37+j)*len(old)/w-.5,(yy+.5+.25*warp-j)*len(old)/w-.5,cv.INTER_CUBIC,borderMode=cv.BORDER_REFLECT_101).astype('f')
        lum=raw[:,:,1]
        hi=lum-cv.GaussianBlur(lum,(0,0),2.54)
        g=fine[np.int32(yy*1.39)%1280,np.int32(xx*1.39)%1280]
        grainy=clip(.37*warp+.24*j+.21*g-.18)
        c=cr[i].astype('f')/255
        shade=(5.6 if street else 4.9)*g+9*j+hi*.19+4.7*grainy
        shade-=54*c+22*cv.GaussianBlur(c,(0,0),2.2)
        if not street:shade-=4*clip(-hi*.13+g*.53-.82)
        rgb=raw+shade[:,:,None]
        rgb[:,:,0]+=.85*g;rgb[:,:,2]-=2*g
        new[i]=np.where((halo[i]>0)[:,:,None],np.clip(rgb,9,244),[72,68,63])
    Image.fromarray(new).save(cache/('cx-finished-'+key+'.jpg'),quality=93,subsampling=0)
    print(key,'done',flush=True)
if __name__=='__main__':
    surface('walk')
    surface('street')
