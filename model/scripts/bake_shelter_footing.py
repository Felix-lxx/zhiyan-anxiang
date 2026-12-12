"""Weather the island slab from the actual column and eave positions."""
from pathlib import Path
import sys
import cv2
import numpy as np
from PIL import Image
dst=Path(sys.argv[1])
src=dst if (dst/'island-floor.jpg').is_file() else dst.parent/'zhiyan-reference-detail'
rng=np.random.default_rng(4731)
color=np.asarray(Image.open(src/'island-floor.jpg')).astype('f')
h,w=color.shape[:2]
X=np.arange(w,dtype='f')[None,:]*18.5/w-9.25
Y=5.75-np.arange(h,dtype='f')[:,None]*11.5/h
def noise(nx,ny):
    return cv2.resize(rng.normal(size=(ny,nx)).astype('f'),(w,h),interpolation=cv2.INTER_CUBIC)
low=noise(18,12);med=noise(97,56);fine=noise(620,379)
deposit=np.zeros((h,w),'f')
scuff=np.zeros_like(deposit)
for sign in (-1,1):
    for xc in (-6.9,-3.45,0,3.45,6.9):
        for y in (-1.49,1.49):
            yc=2.95*sign+y
            stain=np.exp(-((X-xc+.053)/.27)**2-((Y-yc+.06)/.27)**2)
            deposit+=stain*np.clip(.71+.28*med+.26*fine,.05,1)
    for i in range(12):
        xc=-6+i*1.04+rng.uniform(-.2,.2)
        yc=sign*(2.95+rng.uniform(-.48,.48))
        scuff+=np.exp(-((X-xc)/.13)**2-((Y-yc)/rng.uniform(.22,.52))**2)*np.clip(.70+.32*med+.15*fine,0,1)
edges=np.exp(-((abs(Y)-4.72-.032*med)/.27)**2)*np.clip(.47+.25*low+.20*med,0,1)
loss=np.clip((.7*low+.55*med+.52*fine-1.02)*1.42,0,1)
# Joint-fed hairlines occur in only a handful of tiles.
cracks=np.zeros((h,w),np.uint8)
for i in range(24):
    x=float(rng.choice(np.arange(-8,9)*.88-.17));y=rng.uniform(-5.15,5.15)
    direction=rng.uniform(-3.14,3.14);p=[]
    for k in range(rng.integers(5,17)):
        p.append((int((x+9.25)*w/18.5),int((5.75-y)*h/11.5)))
        direction+=rng.normal(0,.34);x+=.052*np.cos(direction);y+=.052*np.sin(direction)
    cv2.polylines(cracks,[np.int32(p)],False,int(rng.integers(90,225)),1,cv2.LINE_AA)
wear=6*low+3*med+2*fine-15*edges-12*scuff-33*cracks.astype('f')/255
color+=wear[:,:,None]
color+=(np.array([116,111,99])+fine[:,:,None]*8-color)*(.34*loss)[:,:,None]
color-=deposit[:,:,None]*np.array([19,28,36])
def save(n,c):Image.fromarray(np.uint8(np.clip(c,0,255))).save(dst/(n+'.jpg'),quality=94,subsampling=0)
save('covered-floor',color)
rough=np.asarray(Image.open(src/'island-floor-r.jpg').convert('L')).astype('f')
save('covered-floor-r',rough+5*loss-17*scuff+9*edges)
normal=np.asarray(Image.open(src/'island-floor-n.jpg')).astype('f')
hh=.25*loss+.10*fine-.65*cracks.astype('f')/255
normal[:,:,0]-=13*cv2.Sobel(hh,-1,1,0)
normal[:,:,1]+=13*cv2.Sobel(hh,-1,0,1)
save('covered-floor-n',normal)
