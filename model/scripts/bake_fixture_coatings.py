"""Tint weathered finishes and keep dust, coating loss and roughness in the same location."""
from pathlib import Path
import json,sys,math
import cv2,numpy as np
from PIL import Image
cache=Path(sys.argv[1]);items=json.loads((cache/'coatings.json').read_text('utf8'))
for idx,(name,base,kind) in enumerate(items):
    rng=np.random.default_rng(5211+idx*241)
    w,h=1024,640;Y,X=np.mgrid[:h,:w].astype('f');z=1-Y/(h-1);u=X/(w-1)
    def f(a,b):
        return cv2.resize(rng.normal(size=(b,a)).astype('f'),(w,h),interpolation=cv2.INTER_CUBIC)
    lo=f(15,10);m=f(69,42);g=f(350,237);speck=rng.normal(size=(h,w)).astype('f')
    base=np.asarray(base,dtype='f')
    if kind=='hydrant':
        flange=np.exp(-((z-.081)/.023)**2)+.83*np.exp(-((z-.833)/.020)**2)
        worn=.59*lo+.47*m+.38*g+.93*np.exp(-z/.16)+.75*flange
        chip=np.clip((worn-.84)*2.1,0,1);oxide=np.clip((worn-1.16)*2.5,0,1)
        dust=.30*np.exp(-z/.19)+.10*np.clip(.38+lo*.27,0,1)
        substrate=np.array([77,73,63]);rust=np.array([111,72,48]);rough=153+chip*57+g*6;shadow=-10*flange
    elif kind in ('seat','tire','plastic'):
        contact=np.clip(.52+.26*lo+.19*m,0,1)
        chip=.10*contact;oxide=np.zeros_like(lo)
        dust=(.11+.26*np.exp(-z/.28))*contact if kind!='seat' else .12*contact
        substrate=np.array([115,107,92]);rust=substrate
        rough=(199 if kind=='tire' else 165)+m*9+g*5-27*contact
        shadow=-4*m
    else:
        worn=.56*lo+.39*m+.36*g+.46*np.exp(-z/.32)
        if kind=='door':worn+=.35*np.exp(-z/.19)
        chip=np.clip((worn-.94)*1.75,0,1);oxide=np.clip((worn-1.45)*2.15,0,1)
        dust=(.07+.23*np.exp(-z/.27))*np.clip(.66+.25*lo+.19*m,0,1)
        substrate=np.array([116,113,101]);rust=np.array([110,79,53]);rough=160+chip*37+dust*64+g*5
        shadow=-5*np.exp(-z/.23)
    grain=3.1*lo+2.9*m+2.8*g+1.7*speck
    rgb=base[None,None,:]+(grain+shadow)[:,:,None]
    rgb+=(np.array([153,143,118])-rgb)*dust[:,:,None]
    rgb+=(substrate+(g*5)[:,:,None]-rgb)*chip[:,:,None]
    rgb+=(rust+(m*6+g*5)[:,:,None]-rgb)*oxide[:,:,None]
    def save(s,a):Image.fromarray(np.uint8(np.clip(a,0,255))).save(cache/(f'coat-{idx}'+s+'.jpg'),quality=93)
    save('',rgb);save('-r',rough)
    ht=.10*g+.043*speck-.39*chip+.17*oxide
    dx=cv2.Sobel(ht,cv2.CV_32F,1,0)*.24;dy=cv2.Sobel(ht,cv2.CV_32F,0,1)*.24;den=np.sqrt(1+dx*dx+dy*dy)
    save('-n',np.stack([(1-dx/den)*127.5,(1+dy/den)*127.5,(1+1/den)*127.5],2))
