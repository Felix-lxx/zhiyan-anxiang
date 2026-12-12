"""Bake the shared covered/unsheltered circulation slab in the island's metre coordinates."""
from pathlib import Path
from tempfile import gettempdir
import cv2
import numpy as np
from PIL import Image
rng=np.random.default_rng(212)
cache=Path(gettempdir())/'zhiyan-reference-detail'
w,h=3072,1920
X=np.arange(w,dtype='f')[None,:]*18.5/w-9.25
Y=5.75-np.arange(h,dtype='f')[:,None]*11.5/h
def field(nx,ny):
    return cv2.resize(rng.normal(size=(ny,nx)).astype('f'),(w,h),interpolation=cv2.INTER_CUBIC)
lo=field(18,13);mid=field(76,48);fine=field(353,218)
src=np.array(Image.open(Path(__file__).parent/'textures'/'concrete-grain.jpg').convert('L')).astype('f')
def detail(scale,flip):
    yy,xx=np.broadcast_arrays(Y,X)
    grain=cv2.remap(src,(xx*scale+yy*29).astype('f'),(yy*scale-xx*22+flip).astype('f'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
    return grain-np.median(grain[::8,::8])
grain=detail(201,41)*.66+detail(77,14)*.22
u=(X+.17)/.88;v=(Y-.23)/.87
joint=np.minimum(np.minimum(u%1,1-u%1)*.88,np.minimum(v%1,1-v%1)*.87)
mortar=np.clip((.008+.0024*fine-joint)/.006,0,1)
tone=rng.normal(0,4.7,(34,38)).astype('f')[(np.floor(v).astype(int)+17)%34,(np.floor(u).astype(int)+19)%38]
eave=np.exp(-((np.abs(Y)-4.79)/.22)**2)*np.clip(.80+.29*mid,.1,1.4)
sheltered=np.exp(-((np.abs(Y)-2.95)/1.60)**4)
tracking=np.exp(-(Y/.61)**2)*np.clip(.65+.26*lo,.15,1.1)
dirt=.55*lo+.33*mid+.17*fine
rust=np.zeros((h,w),'f');stands=np.zeros_like(rust)
for s in (-1,1):
    for x in (-6.90,-3.45,0,3.45,6.9):
        for y in (s*2.95-1.49,s*2.95+1.49):
            dx=X-x;dy=Y-y
            rust+=np.exp(-((dx+.028)/.11)**2-((dy+.12*s)/.20)**2)*np.clip(.88+fine*.22,0,1.1)
    for j in range(13):
        x=(j-6)+rng.uniform(-.13,.13)
        y=s*(2.95+rng.uniform(-.32,.30))
        stands+=np.exp(-((X-x)/.055)**2-((Y-y)/.21)**2)
base=139+tone+grain*.58+lo*5+mid*3.1+fine*1.5-mortar*24-eave*(9+mid*2)+2.5*tracking-4*sheltered-13*stands-7*np.maximum(0,dirt-.48)
rgb=np.stack([base+6,base+2,base-5],2)
rgb+=rust[:,:,None]*np.array([-16,-28,-34])
def save(file,arr):Image.fromarray(np.uint8(np.clip(arr,0,255))).save(cache/file,quality=96,subsampling=0)
save('island-floor.jpg',rgb)
save('island-floor-r.jpg',208+fine*4+tone*.3+rust*12-14*tracking-13*stands)
height=grain*.025+fine*.080-mortar*.94-stands*.09
dx=cv2.Sobel(height,cv2.CV_32F,1,0)*.22
dy=cv2.Sobel(height,cv2.CV_32F,0,1)*.22
mag=np.sqrt(1+dx*dx+dy*dy)
save('island-floor-n.jpg',np.stack([(1-dx/mag)*127.5,(1+dy/mag)*127.5,(1+1/mag)*127.5],2))
