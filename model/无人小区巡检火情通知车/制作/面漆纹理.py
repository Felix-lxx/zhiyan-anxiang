"""FP-U06 钣金涂装，面漆色、粗糙度金属度、微表面法线。以米制贴合外壳。"""
import math
from pathlib import Path
import cv2
import numpy as np

dest=Path(__file__).resolve().parents[1]/'贴图'
def store_map(stem,array):
    data=np.clip(np.rint(array),0,255).astype('uint8')
    cv2.imencode('.png',cv2.cvtColor(data,cv2.COLOR_RGB2BGR),[cv2.IMWRITE_PNG_COMPRESSION,4])[1].tofile(str(dest/(stem+'.png')))

def create(stem,seed,colour,roughness,metallic,w,h,width,height,side):
    rng=np.random.default_rng(seed)
    def random_field(step,aspect=1):
        ix=max(2,round(width/step))
        iy=max(2,round(height/(step*aspect)))
        return cv2.resize(rng.standard_normal((iy,ix),dtype='f'),(w,h),interpolation=cv2.INTER_CUBIC)
    micro=rng.standard_normal((h,w),dtype='f')
    peel=random_field(.0027)
    drift=random_field(.068)
    scumble=random_field(.008)
    water=random_field(.0026,17.)
    z=1.60-(np.arange(h,dtype='f')[:,None]+.5)*height/h
    sill=np.clip((.98-z)/.56,0,1) if side else .13
    dust=np.clip(.048+.036*drift+.023*scumble+.023*micro,0,.23)*sill
    colourmap=np.asarray(colour,dtype='f')+(micro*.86+peel*.36+drift*.8+scumble*.35)[:,:,None]
    colourmap+=(np.array((115.,97.,78.),dtype='f')-colourmap)*dust[:,:,None]
    rough=roughness+drift*.005+scumble*.006+micro*.010+peel*.008+water*.004+dust*.43
    metal=np.full((h,w),metallic,dtype='f')-dust*.11
    # Use the lower sill mask to vary chip density. On the hood leave only minute drying tracks.
    chips=np.zeros_like(rough);silt=np.zeros_like(rough)
    for k in range(int(width*height*650)):
        x,y=rng.integers([0,0],[w,h])
        if side and rng.random()>.10+.82*sill[y,0]:continue
        size=float(min(2.4,.38+rng.exponential(.41)))
        cv2.circle(silt,(x,y),max(1,round(size)),float(rng.uniform(.15,.6)),-1)
    def scrape(x,y,length,dy,amount):
        for step in range(length):
            if rng.random()<.25:continue
            px=x+step;py=y+int(dy*step+rng.normal(0,.38))
            if 0<=px<w and 0<=py<h:
                chips[py,px]=rng.uniform(.31,.94)*amount
    for k in range(int(width*height*24)):
        x,y=rng.integers([0,0],[w,h])
        if side and y<h*.34:continue
        scrape(x,y,int(rng.uniform(2,13)),rng.uniform(-.31,.2),.77)
    # Thin water tracks affect roughness more strongly than pigment.
    runs=np.clip((water+.22*scumble-1.45)*.08,0,.1)
    rough+=runs*.34
    colourmap*=1-runs[:,:,None]*.2
    colourmap+=(np.array((140,120,98),dtype='f')-colourmap)*silt[:,:,None]
    colourmap+=(np.array((132,128,123),dtype='f')-colourmap)*chips[:,:,None]
    rough+=silt*.26+chips*.071
    metal+=chips*.44
    # Slow variation in a pressed sheet breaks up the long reflection of a studio strip.
    broad=random_field(.19)
    shoulder=random_field(.033)
    ht=broad*.079+shoulder*.008+peel*.0068+micro*.0028-chips*.088+silt*.057
    dy,dx=np.gradient(ht,height*1000/h,width*1000/w)
    normal=np.stack((-dx,dy,np.ones_like(dx)),axis=2)
    normal/=np.linalg.norm(normal,axis=2,keepdims=True)
    store_map(stem+'_底色',colourmap)
    store_map(stem+'_粗糙度金属度',np.stack((np.ones_like(rough),rough,metal),axis=2)*255)
    store_map(stem+'_法线',127.5*(1+normal))
    print(stem,flush=True)

create('翼板消防红',1703,(143,10,23),.276,.19,2048,1280,2.048,1.28,True)
create('石墨舱板',1713,(51,50,52),.377,.31,2048,1280,2.048,1.28,True)
create('机盖灰漆',1733,(59,59,61),.361,.41,1536,1536,1.037,1.037,False)
