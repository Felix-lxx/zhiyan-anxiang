"""Surface detail for close viewing of enamelled steel, stair treads and cast iron."""
import json,sys,math
from pathlib import Path
import numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
dst=Path(sys.argv[1]);rng=np.random.default_rng(818)
w,h=1024,1024
y,x=np.mgrid[:h,:w].astype('f');v=1-y/h;u=x/w
def noise(nx,ny):
    return cv2.resize(rng.normal(size=(ny,nx)).astype('f'),(w,h),interpolation=cv2.INTER_CUBIC)
broad=noise(8,9);soft=noise(38,39);grain=noise(520,480);raw=rng.normal(size=(h,w)).astype('f')
def save(name,a):
    Image.fromarray(np.uint8(np.clip(a,0,255))).save(dst/(name+'.jpg'),quality=94)
def pbr(name,base,rough,height):
    save(name,base);save(name+'-r',rough)
    dx=cv2.Sobel(height.astype('f'),-1,1,0)*.25;dy=cv2.Sobel(height.astype('f'),-1,0,1)*.25
    den=np.sqrt(1+dx*dx+dy*dy)
    save(name+'-n',np.stack([127.5*(1-dx/den),127.5*(1+dy/den),127.5*(1+1/den)],2))
def lerp(a,b,k):return a+(b-a)*k[:,:,None]
for name,base,kind in [('entry-enamel',[94,108,101],'paint'),('entry-jamb',[64,74,70],'paint'),('cast-red',[151,68,54],'iron'),('entry-wall',[174,168,149],'lime'),('entry-dado',[121,133,115],'lime')]:
    texture=3.4*broad+2.7*soft+2*grain+raw*1.4
    rgb=np.array(base)+texture[:,:,None];bottom=np.exp(-v/.17)
    if kind=='iron':
        abrasion=np.exp(-((v-.26)/.032)**2)+.7*np.exp(-((v-.88)/.027)**2)
        edge=.80*broad+.40*soft+.22*grain+.60*bottom+.42*abrasion
        chip=np.clip((edge+.09)*5.4,0,1)
        rgb=lerp(rgb,np.array([153,112,78])+(9*grain+3*raw)[:,:,None],chip)
        rgb=lerp(rgb,np.array([96,71,54])+(soft*11+grain*10)[:,:,None],np.clip((edge-.085)*5.1,0,1))
        relief=.39*grain+.14*raw-(.88+.30*grain)*chip;rough=166+61*chip+8*soft
    elif kind=='paint':
        edge=np.exp(-np.minimum(u,1-u)/.026)+np.exp(-np.minimum(v,1-v)/.019)
        chip=np.clip((.41*soft+.28*grain+.20*broad+.98*edge+.43*bottom-1.00)*2.6,0,1)
        rgb=lerp(rgb,np.array([114,101,80])+5*grain[:,:,None],chip)
        rgb+=(bottom*(2.7*soft-6))[:,:,None];relief=.075*grain-.38*chip;rough=151+52*chip+6*soft+5*bottom
    else:
        rgb-=((10+5*soft)*bottom)[:,:,None]
        relief=.18*grain+.04*raw;rough=215+6*grain
    pbr(name,rgb,rough,relief)
stone=np.array([134,130,117])+broad[:,:,None]*5+grain[:,:,None]*4+raw[:,:,None]*3
chips=np.zeros((h,w,3),np.uint8);mask=np.zeros((h,w),np.uint8)
for i in range(44000):
    xx,yy=rng.integers(0,1024,2);rr=rng.choice([1,1,1,2,2,3]);col=rng.choice([83,99,121,158,179,197])
    cv2.ellipse(chips,(int(xx),int(yy)),(int(rr),max(1,int(rr*.7))),int(rng.integers(0,180)),0,360,(int(col)+1,int(col),int(col)-6),-1,cv2.LINE_AA)
    cv2.circle(mask,(int(xx),int(yy)),int(rr),245,-1,cv2.LINE_AA)
pbr('entry-terrazzo',lerp(stone,chips,mask.astype('f')/255*.76),168+7*soft+4*grain,.065*grain+.016*raw)
save('entry-glass-r',39+10*soft+4*grain+22*np.exp(-np.minimum(u,1-u)/.045))
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',94)
for i in range(1,6):
    im=Image.new('RGB',(600,200),(62,86,91));d=ImageDraw.Draw(im)
    d.rounded_rectangle((8,8,591,191),radius=14,outline=(191,196,178),width=4)
    unit=2 if i==5 else 1
    d.text((300,94),f'{unit} 单 元',fill=(222,225,208),font=font,anchor='mm',stroke_width=1)
    arr=np.asarray(im).astype('f');arr+=rng.normal(0,2.1,(200,600,1)).astype('f')
    save('entry-number-'+str(i),arr)
