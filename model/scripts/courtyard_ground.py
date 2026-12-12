"""Regrade the base material atlases to match the weathered courtyard in the provided views."""
from pathlib import Path
import sys
import cv2
import numpy as np
from PIL import Image

p=Path(sys.argv[1])
rng=np.random.default_rng(42059)
def read(path):return np.array(Image.open(path).convert('RGB'))
def write(name,a):Image.fromarray(np.uint8(np.clip(a,0,255))).save(p/name,quality=95)
source=read(Path(__file__).parent/'textures/courtyard-grass.png').astype('float32')
detail=source-cv2.GaussianBlur(source,(0,0),9)
base=read(p/'base-lawn.jpg')
h,w=base.shape[:2]
noise=cv2.resize(rng.normal(0,1,(39,39)).astype('float32'),(w,h),interpolation=cv2.INTER_CUBIC)
finer=cv2.resize(rng.normal(0,1,(147,147)).astype('float32'),(w,h),interpolation=cv2.INTER_CUBIC)
for i in range(0,h,180):
    x,y=np.meshgrid(np.arange(w,dtype='float32'),np.arange(i,min(h,i+180),dtype='float32'))
    a=noise[i:i+180];b=finer[i:i+180]
    def samp(u,v):
        return cv2.remap(detail,u.astype('float32'),v.astype('float32'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
    texture=samp(.26*x+.16*y+4*a,.27*y-.14*x+4*b)*.8+samp(.41*y-.09*x,.30*x+.12*y)*.46
    worn=np.clip((.74*a+.43*b-.37)*1.4,0,1)
    sub=base[i:i+180].astype('float32')
    sub[:,:,0]=sub[:,:,0]*.90+3+9*worn
    sub[:,:,1]=sub[:,:,1]*.89+2+2*worn
    sub[:,:,2]=sub[:,:,2]*.71+2-1*worn
    base[i:i+180]=np.uint8(np.clip(sub+texture*1.04+(a*4+b*4.5)[:,:,None],0,255))
write('meadow.jpg',base)
del base
base=read(p/'base-walk.jpg')
color=rng.normal(0,7,(123,123)).astype('float32')
for i in range(0,h,180):
    x,y=np.meshgrid(np.arange(w,dtype='float32'),np.arange(i,min(h,i+180),dtype='float32'))
    # Individual larger replacement flags, rough grout, and mismatched blocks in the existing sidewalk.
    sx=x/w*88.8/.85;sy=y/h*88.8/.85
    cx,cy=sx.astype(int),sy.astype(int)
    gap=np.minimum.reduce([sx-cx,1+cx-sx,sy-cy,1+cy-sy])
    seam=np.clip((.026-gap)*37,0,1)
    gain=(color[cy,cx]+5*noise[i:i+180]+3*finer[i:i+180]-27*seam)
    sub=base[i:i+180].astype('float32')*np.array([.80,.81,.82])+gain[:,:,None]
    base[i:i+180]=np.clip(sub,0,255)
write('footways.jpg',base)
