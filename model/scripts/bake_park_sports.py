"""Metre-scaled sun fade, handling marks, worn table paint and corrosion at fixings."""
import sys,math
from pathlib import Path
from PIL import Image
import numpy as np,cv2
out=Path(sys.argv[1]);rng=np.random.default_rng(6277)
def wr(n,a):
    Image.fromarray(np.uint8(np.clip(a,0,255))).save(out/(n+'.jpg'),quality=96,subsampling=0)
def fields(w,h,nx,ny):
    return cv2.resize(rng.normal(size=(ny,nx)).astype('f'),(w,h),interpolation=cv2.INTER_CUBIC)
def mix(a,b,t):return a+(b-a)*t[:,:,None]
def pbr(n,col,r,hh,s):
    wr(n,col);wr(n+'-r',r)
    dx=cv2.Sobel(hh.astype('f'),-1,1,0)*s;dy=cv2.Sobel(hh.astype('f'),-1,0,1)*s;den=np.sqrt(1+dx*dx+dy*dy)
    wr(n+'-n',np.stack([127.5*(1-dx/den),127.5*(1+dy/den),127.5*(1+1/den)],2))
# Preserve primer, oxidised steel and scratches. Adjust the remaining green paint in display colour space.
for typ in ('main','side'):
    src=np.asarray(Image.open(out/('green-'+typ+'.jpg')).convert('RGB')).astype('f')
    r,g,b=[src[:,:,i] for i in range(3)]
    pigment=np.clip((g-r+4)/15,0,1)*np.clip((145-g)/27,0,1)
    grey=(r*.28+g*.57+b*.15)[:,:,None]
    darker=(src*.87+grey*.13)*np.array([.876,.855,.883])
    wr('subdued-green-'+typ,mix(src,darker,pigment))
w,h=2400,1360
v,u=np.mgrid[:h,:w].astype('f');u/=w-1;v=1-v/(h-1)
large=fields(w,h,15,10);mid=fields(w,h,98,66);fine=fields(w,h,610,393);speck=rng.normal(size=(h,w)).astype('f')
x=u*2.74;y=v*1.525
edge=np.minimum(np.minimum(x,2.74-x),np.minimum(y,1.525-y))
zone=np.exp(-edge/.031)
ends=np.exp(-((x-.30)/.31)**2-((y-.79)/.66)**2)+np.exp(-((x-2.43)/.31)**2-((y-.82)/.64)**2)
chipfield=.50*large+.50*mid+.38*fine+.17*speck+1.31*zone+.25*ends
chips=np.clip((chipfield-.86)*2.25,0,1)
rubs=4*large+3.0*mid+2.1*fine+.9*speck+8.5*ends
base=np.array([94,117,108])+rubs[:,:,None]
base=mix(base,np.array([139,139,117])+(5*mid+7*fine+3*speck)[:,:,None],chips*.86)
raw=np.clip((chipfield-1.31)*2.44,0,1)
base=mix(base,np.array([131,127,111])+(6*mid+9*fine+4*speck)[:,:,None],raw)
white=(np.minimum(np.minimum(x,2.74-x),np.minimum(y,1.525-y))<.021)|(abs(y-.7625)<.0027)
line=np.clip(.90-.84*chips+.12*mid,0,1)*white
base=mix(base,np.array([192,186,159])+(4*large+4*mid+4*fine)[:,:,None],line)
cuts=np.zeros((h,w),np.uint8)
for i in range(71):
    xx=rng.choice([rng.uniform(.04,.39),rng.uniform(2.35,2.70),rng.uniform(.19,2.53)]);yy=rng.uniform(.025,1.50)
    a=rng.uniform(-math.pi,math.pi);L=rng.uniform(.012,.077);pts=[]
    for j in range(6):
        pts.append((round((xx+j/5*L*math.cos(a))*w/2.74),round((1-(yy+j/5*L*math.sin(a)+.0009*math.sin(j*.8))/1.525)*h)))
    cv2.polylines(cuts,[np.int32(pts)],False,int(rng.integers(40,136)),1,cv2.LINE_AA)
scratch=cuts/255;base=mix(base,np.array([157,149,126])+fine[:,:,None]*3,scratch)
pbr('pingpong-finish',base,183+18*chips+10*raw+5*fine-11*ends,-.55*chips-.48*raw+.18*fine+.068*speck-.60*scratch,.31)
for name,col,style in [('equip-blue',[57,77,91],'post'),('equip-ochre',[169,139,72],'rail'),('equip-oldsteel',[106,108,98],'steel'),('equip-net',[110,76,64],'net'),('equip-rubber',[57,55,47],'grip')]:
    w,h=1152,768;v,u=np.mgrid[:h,:w].astype('f');u/=w-1;v=1-v/(h-1)
    a=fields(w,h,12,12);m=fields(w,h,73,63);f=fields(w,h,401,296);g=rng.normal(size=(h,w)).astype('f')
    near=np.exp(-v/.15)
    wear=(np.exp(-((u-.29)/.116)**2)+np.exp(-((u-.71)/.14)**2))*np.clip(.69+.24*a+.16*m,0,1)
    if style=='post':force=.90*near+.24*np.exp(-((v-.84)/.03)**2);contact=np.zeros_like(v)
    elif style=='rail':force=.33*np.exp(-np.minimum(u,1-u)/.08)+.34*wear;contact=wear
    else:force=.39*near;contact=.2*wear
    val=.48*a+.37*m+.35*f+.16*g+force
    chip=np.clip((val-.84)*2.45,0,1);oxide=np.clip((val-1.19)*2.2,0,1)
    colr=np.array(col)+(3.5*a+3.2*m+2.7*f+1.3*g)[:,:,None]
    if style=='grip':
        colr+=6*wear[:,:,None];rough=194-30*wear+6*f;ht=.13*f+.08*g
    else:
        fade=np.clip(.24+.19*a+.11*m+.16*contact,0,.70)
        colr=mix(colr,np.array(col)*.78+np.array([80,80,68])*.57+(m*4+f*4)[:,:,None],fade)
        colr=mix(colr,np.array([135,130,112])+(5*m+5*f)[:,:,None],chip)
        colr=mix(colr,np.array([107,75,55])+(m*5+f*7)[:,:,None],oxide)
        if style=='rail':colr=mix(colr,np.array([132,129,114])+f[:,:,None]*3,np.clip((wear+.36*m+.27*f-.67)*.86,0,.74))
        rough=169+34*chip+18*oxide-29*contact+5*f;ht=.10*f+.06*g-.50*chip+.20*oxide
    pbr(name,colr,rough,ht,.34)
