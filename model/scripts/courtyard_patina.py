"""Bake old asphalt, slab wear, labels and locally weathered building colour maps."""
from pathlib import Path
import sys
import random
import math
import numpy as np
import cv2
from PIL import Image,ImageDraw,ImageFont

p=Path(sys.argv[1]); tex=Path(__file__).parent/'textures'
rng=np.random.default_rng(8193); rr=random.Random(93173)
def read(f):return np.array(Image.open(f).convert('RGB'))
def save(n,a):Image.fromarray(np.uint8(np.clip(a,0,255))).save(p/n,quality=95)
def noise(w,h,cols,rows):
    return cv2.resize(rng.normal(0,1,(rows,cols)).astype('float32'),(w,h),interpolation=cv2.INTER_CUBIC)
def road():
    src=np.asarray(Image.open(tex/'road-wear-samples.png'))
    valid=src[:,:,3].copy()
    gray=cv2.cvtColor(src[:,:,:3],cv2.COLOR_RGB2GRAY).astype('float32')
    low=cv2.GaussianBlur(gray*valid,(0,0),14)/np.maximum(cv2.GaussianBlur(valid.astype('float32'),(0,0),14),.1)
    residual=gray-low
    norm=np.clip(77+1.25*residual+.48*(low-77),30,140)
    # Quilt measured pieces of road wearing course at their original metre scale.
    side=46
    validcentres=cv2.erode(valid,np.ones((side+2,side+2),np.uint8))
    coords=np.argwhere(validcentres>250);assert len(coords)>10
    n=1630; acc=np.zeros((n+side,n+side),'f'); wt=np.zeros_like(acc)
    edge=np.linspace(-1,1,side);weights=np.clip((1-np.maximum(np.abs(edge[:,None]),np.abs(edge[None,:])))*6,.025,1).astype('float32')
    for yy in range(0,n,34):
        for xx in range(0,n,34):
            y,x=coords[rr.randrange(len(coords))]
            patch=norm[y-side//2:y+side//2,x-side//2:x+side//2]
            patch=np.rot90(patch,rr.randrange(4))
            if rr.random()<.5:patch=patch[:,::-1]
            acc[yy:yy+side,xx:xx+side]+=patch*weights;wt[yy:yy+side,xx:xx+side]+=weights
    quilt=(acc/np.maximum(wt,.001))[:n,:n]
    # Re-register clear fragments of the actual junction surfaces. UVs only cover the actual road mesh.
    v,u=np.mgrid[:n,:n].astype('float32')
    wx=(u/(n-1)-.5)*88.8;wy=(.5-v/(n-1))*88.8
    ix=728.5-16.39*wy;iy=697.5-15.73*wx
    measured=cv2.remap(norm,ix,iy,cv2.INTER_LINEAR)
    alpha=cv2.remap(cv2.GaussianBlur(cv2.erode(valid,np.ones((5,5),np.uint8)),(0,0),2.1),ix,iy,cv2.INTER_LINEAR)/255.
    target=quilt*(1-alpha)+measured*alpha
    cracks=Image.new('L',(n,n),0);d=ImageDraw.Draw(cracks)
    for i in range(650):
        x=rr.randrange(n);y=rr.randrange(n);ang=rr.random()*6.283;pts=[(x,y)]
        for j in range(rr.randint(5,17)):
            ang+=rr.uniform(-.57,.57);v=rr.uniform(1.6,4.5);x+=math.cos(ang)*v;y+=math.sin(ang)*v;pts.append((x,y))
        d.line(pts,fill=rr.randint(8,24),width=1)
        if i%3==0:
            x,y=pts[len(pts)//2];d.line([(x,y),(x+3,y-3),(x+8,y-4),(x+10,y-8)],fill=16)
    target-=np.array(cracks)
    base=read(p/'base-roads.jpg').astype('float32')
    h,w=base.shape[:2]
    grain=base[:,:,1]-cv2.GaussianBlur(base[:,:,1],(0,0),3)
    target=cv2.resize(target,(w,h),interpolation=cv2.INTER_CUBIC)
    v=.40*base[:,:,1]+.60*target+.48*grain+2.4*noise(w,h,130,130)
    save('courtyard-road-aged.jpg',np.stack([v+3.2,v+.3,v-1.9],2))
    save('courtyard-road-rough.jpg',np.clip(202+grain*.5+(v-74)*.65,145,240))
def slabs():
    w,h=1800,1440
    x,y=np.meshgrid(np.arange(w)/w,np.arange(h)/h)
    large=noise(w,h,8,6); med=noise(w,h,42,32)
    n=noise(w,h,154,110)*2.1+med*3.1+large*5.8+rng.normal(0,2.5,(h,w))
    # Smooth erosion at the softer garden edge, dirty joins, and distinct replacement flags.
    grade=99+15*x-10*y+n
    for i in range(8):
        for j in range(6):
            ix=slice(i*w//8,(i+1)*w//8);jy=slice(j*h//6,(j+1)*h//6)
            grade[jy,ix]+=rr.uniform(-7,8)
    cracks=Image.new('L',(w,h),0);d=ImageDraw.Draw(cracks)
    for i in range(65):
        xx,yy=rr.randrange(w),rr.randrange(h);a=rr.random()*math.tau;pts=[]
        for j in range(rr.randrange(9,32)):
            pts.append((xx,yy));a+=rr.uniform(-.49,.49);xx+=math.cos(a)*rr.uniform(3,7);yy+=math.sin(a)*rr.uniform(3,7)
        d.line(pts,fill=rr.randint(11,31),width=rr.choice([1,2]))
    grade-=np.asarray(cracks)
    save('court-worn.jpg',np.stack([grade+4.4,grade+2,grade-1.5],2))
def structures():
    for f in p.glob('source-*.jpg'):
        name=f.name[7:]
        if name.startswith('soft-atlas'):continue
        a=read(f).astype('float32');h,w=a.shape[:2];x,y=np.meshgrid(np.arange(w)/w,np.arange(h)/h)
        low=noise(w,h,14,8);fine=noise(w,h,w//17,h//17)
        if name.startswith('roof'):
            edge=np.minimum.reduce([x,1-x,y,1-y]);damp=np.exp(-edge/.044)*np.clip(.67+.29*low+.11*fine,0,1.15)
            stain=3.9*low+1.65*fine-12*damp-5*np.maximum(low-.7,0)
            a=(a-136)*1.14+135+stain[:,:,None];a[:,:,2]-=2*damp
        else:
            toe=np.exp(-(1-y)/.10);runoff=np.maximum(noise(w,h,max(35,w//14),4)-.48,0)*np.exp(-((y-.20)/.36)**2)
            stain=-3.8*runoff+3.1*low+fine*1.2-10*toe
            a=(a-128)*1.10+127+stain[:,:,None]
        save('age-'+name,a)
def labels():
    for i,c in enumerate(['灰','绿','蓝','红']):
        im=Image.new('RGB',(430,134),(47,77,111));d=ImageDraw.Draw(im)
        d.rounded_rectangle((5,6,424,127),9,outline=(194,194,173),width=3)
        f=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',72)
        d.text((16,13),['安A·36826','安A·71905','安A·65137','安A·80663'][i],font=f,fill=(220,219,198),stroke_width=0)
        im.save(p/f'autoplate{i}.jpg',quality=96)
    for i,(name,co) in enumerate([('可回收物',(50,94,146)),('厨余垃圾',(71,116,76))]):
        im=Image.new('RGB',(224,224),co);d=ImageDraw.Draw(im);ink=(215,219,192)
        d.rounded_rectangle((6,6,218,218),10,outline=ink,width=3)
        # Printed disposal pictogram with three directional arrows around a central opening.
        for j in range(3):
            a=j*math.tau/3
            def T(x,y):return (112+x*math.cos(a)-y*math.sin(a),90+x*math.sin(a)+y*math.cos(a))
            d.polygon([T(x,y) for x,y in [(-25,-42),(13,-42),(13,-53),(39,-31),(13,-10),(13,-21),(-35,-21)]],fill=ink)
        d.text((27,153),name,font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',41),fill=ink)
        im.save(p/f'bin-print{i}.jpg',quality=95)
road();slabs();structures();labels()
