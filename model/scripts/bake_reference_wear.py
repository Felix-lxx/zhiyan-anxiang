"""Recover painted/oxidised regions from the supplied references without projecting their lighting or silhouettes."""
from PIL import Image
from pathlib import Path
import sys,cv2,numpy as np
dst=Path(sys.argv[1]);src=Path(__file__).parent/'textures';rng=np.random.default_rng(279)
rng=np.random.default_rng(279)
def write(n,img):Image.fromarray(np.uint8(np.clip(img,0,255))).save(dst/(n+'.jpg'),quality=96,subsampling=0)
def normal(n,height,amount):
    dx=cv2.Sobel(height.astype('f'),-1,1,0)*amount;dy=cv2.Sobel(height.astype('f'),-1,0,1)*amount
    den=np.sqrt(1+dx*dx+dy*dy);write(n+'-n',np.stack([127.5*(1-dx/den),127.5*(1+dy/den),127.5*(1+1/den)],2))
def remap(img,x,y):return cv2.remap(img,x.astype('f'),y.astype('f'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101).astype('f')
hydr=np.asarray(Image.open(src/'室外消防栓_用户材质参考.png').convert('RGB')).copy()
# Remove chains/central nut from bare paint samples. Their physical geometry is modelled separately.
mask=np.zeros(hydr.shape[:2],np.uint8);cv2.fillPoly(mask,[np.int32([(184,392),(225,395),(241,477),(225,493),(203,439)])],255)
hydr=cv2.inpaint(hydr,mask,5,cv2.INPAINT_TELEA)
def iron(n,m):
    m=m.astype('f');r,g,b=[m[:,:,j] for j in range(3)]
    lum=.32*r+.51*g+.17*b
    # In this photograph the red coat and orange/brown oxide separate in chroma even on the shadow side.
    saturation=(r-g)/(r+g+1);blue=(g-b)/(g+b+1)
    paint=np.clip((saturation-.174)*11 + (.126-blue)*2.9,0,1)
    high=lum-cv2.GaussianBlur(lum,(0,0),8)
    grain=rng.normal(0,2.6,r.shape).astype('f')
    substrate=np.array([116,85,65])+(np.clip((lum-105)*.23,-18,21)+high*.74+grain)[:,:,None]
    color=substrate+(np.array([152,79,61])+(high*.62+grain+np.clip((lum-107)*.18,-16,22))[:,:,None]-substrate)*paint[:,:,None]
    selvage=cv2.morphologyEx((paint>.47).astype('f'),cv2.MORPH_GRADIENT,np.ones((5,5),np.uint8))
    color+=selvage[:,:,None]*np.array([13,10,6])
    write(n,color);write(n+'-r',211-45*paint+grain*2+.22*high)
    normal(n,.80*paint+.027*high+grain*(.083-.053*paint)+.36*selvage,.55)
h,w=2048,2048
v,u=np.mgrid[:h,:w].astype('f');v=(1-v/(h-1))*.94;theta=(u/(w-1))*2*np.pi
z=np.array([0,.063,.083,.092,.185,.197,.214,.244,.305,.555,.615,.685,.753,.779,.80,.82,.855,.889,.908,.94])
yy=np.array([851,845,818,808,735,722,701,675,624,411,345,282,190,157,145,132,106,79,67,38])
radii=np.array([111,111,105,72,73,108,111,88,78,77,77,77,76,106,111,111,89,56,38,29])
sy=np.interp(v,z,yy).astype('f');rx=np.interp(v,z,radii).astype('f')
sx=226+rx*np.cos(theta)*.927
# Behind the central outlet use a sample from the same barrel, while all caps get their own projection.
hidden=(sy>191)&(sy<405);sy=np.where(hidden,460+((sy-191)*.96),sy)
other=np.sin(theta)>0
sx=np.where(other,226+rx*np.sin(theta*1.67+.87)*.88,sx)
sy+=np.where(other,5*np.sin(theta*4),0)
iron('cast-red',remap(hydr,sx,sy))
mask[:]=0
cv2.circle(mask,(226,326),31,255,-1)
cv2.rectangle(mask,(213,351),(236,394),255,-1)
cap=cv2.inpaint(hydr,mask,8,cv2.INPAINT_TELEA)
v,u=np.mgrid[:1024,:1024].astype('f')/1023
a=226+(u-.5)*124;b=323+(v-.5)*122
sample=remap(cap,a,b)
# Missing cap pixels correspond to hardware. Reconstruct from unshadowed iron on the upright.
pool=remap(hydr,151+u*141,511+v*159)
weight=np.clip((38-np.hypot(a-226,b-326))/9,0,1)
sample+=(pool-sample)*weight[:,:,None]
iron('cast-cap',sample)
iron('cast-neck',pool)
