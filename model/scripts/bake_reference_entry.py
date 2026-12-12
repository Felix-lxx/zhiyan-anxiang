"""Rectify the unobstructed door reference and extract paint and oxide independently of cast shadows."""
from PIL import Image
from pathlib import Path
import sys,numpy as np,cv2
dst=Path(sys.argv[1]);source=Path(__file__).parent/'textures'
im=np.asarray(Image.open(source/'单元门_无字幕用户材质参考.png').convert('RGB')).copy()
im=cv2.resize(im,(450,638),interpolation=cv2.INTER_AREA)
mask=np.zeros(im.shape[:2],np.uint8)
cv2.fillPoly(mask,[np.int32([(203,350),(222,320),(240,316),(244,331),(242,400),(222,410),(202,405)])],255)
cv2.circle(mask,(235,305),8,255,-1)
cv2.fillPoly(mask,[np.int32([(252,337),(262,327),(282,330),(286,386),(269,394),(252,392)])],255)
im=cv2.inpaint(im,mask,4,cv2.INPAINT_TELEA)
rng=np.random.default_rng(81309)
def save(n,a):Image.fromarray(np.uint8(np.clip(a,0,255))).save(dst/(n+'.jpg'),quality=97,subsampling=0)
def outnormal(n,height,strength):
    dx=cv2.Sobel(height.astype('f'),-1,1,0)*strength;dy=cv2.Sobel(height.astype('f'),-1,0,1)*strength
    mag=np.sqrt(1+dx*dx+dy*dy)
    save(n+'-n',np.stack([127.5*(1-dx/mag),127.5*(1+dy/mag),127.5*(1+1/mag)],2))
for i,n in enumerate(['green-main','green-side']):
    corners=[(38,53),(243,65),(245,623),(38,631)] if not i else [(249,65),(334,70),(335,615),(250,622)]
    w,h=(1120,2560) if not i else (640,2560)
    T=cv2.getPerspectiveTransform(np.float32(corners),np.float32([(0,0),(w-1,0),(w-1,h-1),(0,h-1)]))
    projected=cv2.warpPerspective(im,T,(w,h),flags=cv2.INTER_CUBIC)
    v,u=np.mgrid[:h,:w].astype('f');u/=w-1;v=1-v/(h-1)
    # Keep the metal-to-opening transition exactly on the mesh cutout, without remapping the grille or its highlights onto the face.
    la,ra=(.11,.861) if not i else (.15,.85)
    sx=np.interp(u,[0,la,ra,1],[.006,.118 if not i else .103,.894 if not i else .827,.995]).astype('f')
    sy=np.interp(v,[0,.53,.936,1],[.007,.547,.946,.996]).astype('f')
    rect=cv2.remap(projected,sx*(w-1),(1-sy)*(h-1),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101).astype('f')
    r,g,b=[rect[:,:,k] for k in range(3)];L=.29*r+.59*g+.12*b
    def field(a,b):return cv2.resize(rng.normal(size=(b,a)).astype('f'),(w,h),interpolation=cv2.INTER_CUBIC)
    med=field(115,243);fine=field(471,829);pin=rng.normal(0,.85,(h,w)).astype('f')
    wear=.58*med+.31*fine+.16*pin;hp=L-cv2.GaussianBlur(L,(0,0),12)
    green=np.clip((g-r+6)/19,0,1)
    oxide=np.clip((r-g-1.2+2.7*wear)/14,0,1)*np.clip((r-b+2)/19,0,1)
    primer=np.clip((L+5*wear-118)/34,0,1)*np.clip((r-g+16)/14,0,1)
    bottom=np.exp(-v/.030)*np.clip(.50+.34*field(28,13)+.23*wear,0,1)
    oxide=np.maximum(oxide,bottom*.8)
    # Small detached islands of coating have an exposed yellow-grey primer lip.
    lip=cv2.morphologyEx(primer,cv2.MORPH_GRADIENT,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(7,7)))
    shade=np.clip((L-79)*.26,-12,18)+.64*hp+1.7*fine+pin*.8
    rgb=np.array([86+2*i,105+2*i,88])+shade[:,:,None]
    rgb+=(np.array([114,82,62])+(hp*.52+4.2*wear)[:,:,None]-rgb)*oxide[:,:,None]*.94
    rgb+=(np.array([177,174,149])+(hp*.40+3.9*wear)[:,:,None]-rgb)*primer[:,:,None]
    rgb+=lip[:,:,None]*np.array([5,4,2])
    save(n,rgb);save(n+'-r',159+33*oxide+40*primer+4*med+3*fine+hp*.3)
    outnormal(n,.11*fine+.038*pin+.035*hp-.68*primer+.20*oxide+.34*lip,.40)
# A fresh-sawn reveal would look out of place around this door. Sample just the mineral render, away from the intercom.
w,h=1050,1350;v,u=np.mgrid[:h,:w].astype('f');u/=w;v/=h
def fld(a,b):return cv2.resize(rng.normal(size=(b,a)).astype('f'),(w,h),interpolation=cv2.INTER_CUBIC)
mineral=np.asarray(Image.open(source/'concrete-grain.jpg').convert('L').resize((w,h))).astype('f')
mineral-=cv2.GaussianBlur(mineral,(0,0),8)
a=fld(18,24);f=fld(121,182);p=fld(430,654);vertical=fld(88,9)
edge=np.clip((.70*a+.38*f+.20*p-.57)*1.8,0,1)
shade=6.2*a+3*f+2.5*p+.66*mineral+2.8*vertical
rgb=np.array([150,145,127])+shade[:,:,None]
rgb+=(np.array([130,123,103])+(mineral*.62+shade*.72)[:,:,None]-rgb)*edge[:,:,None]
save('entry-reveal',rgb);save('entry-reveal-r',208+11*edge+6*f)
outnormal('entry-reveal',.031*mineral+.13*p-.62*edge,.50)
