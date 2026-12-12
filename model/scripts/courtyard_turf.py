"""Rebuild the turf colour and trampled soil in the site UV atlas."""
from pathlib import Path
from PIL import Image
import numpy as np,cv2,sys
p=Path(sys.argv[1])
base=np.asarray(Image.open(p/'base-lawn.jpg').convert('RGB')).copy()
h,w=base.shape[:2];rng=np.random.default_rng(5199)
patch=np.float32(Image.open(Path(__file__).parent/'textures/courtyard-grass.png').convert('RGB'))
small=cv2.cvtColor(patch,cv2.COLOR_RGB2GRAY)
small-=cv2.GaussianBlur(small,(0,0),4)
def field(nx,ny):
    return cv2.resize(rng.normal(0,1,(ny,nx)).astype('float32'),(w,h),interpolation=cv2.INTER_CUBIC)
macro=field(22,19);soil=field(117,101);grit=field(566,550)
for start in range(0,h,128):
    end=min(h,start+128);Y,X=np.mgrid[start:end,:w].astype('float32')
    x=(X/(w-1)-.5)*88.8;y=(.5-Y/(h-1))*88.8
    m=macro[start:end];s=soil[start:end];f=grit[start:end]
    grains=cv2.remap(small,(X*.26+Y*.10+5*s).astype('float32'),(Y*.25-X*.11+4*f).astype('float32'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
    old=base[start:end].astype('float32')
    ground=old@np.array([.26,.61,.13],'f')
    base_green=np.stack((ground*.83+3.7,ground*.91+4.2,ground*.49+3.5),2)
    base_green+=(grains*.62+m*4.2+f*3.2)[:,:,None]
    earth=np.clip((m*.46+s*.28+f*.10-.31)*.64,0,.49)
    def wear(cx,cy,rx,ry):
        d=np.sqrt(((x-cx)/rx)**2+((y-cy)/ry)**2)
        return np.clip((1.19-d+.11*s+.05*f)*3.4,0,.98)
    earth=np.maximum(earth,wear(-5.35,-19.68,3.60,2.56))
    earth=np.maximum(earth,wear(19.35,-2.85,2.70,2.31))
    dust=5*s+7*f+3.3*m+rng.normal(0,2.8,x.shape)
    dirt=np.stack((87+dust,74+dust*.96,56+dust*.91),2)
    base[start:end]=np.clip(base_green*(1-earth[:,:,None])+dirt*earth[:,:,None],0,255)
Image.fromarray(base).save(p/'turf-and-trampled-soil.jpg',quality=96)
# A quiet sky gradient in tinted auto glass gives each pane a readable sill and top edge at this scale.
y,x=np.mgrid[:256,:512];f=y/255
lum=5*np.cos(x/189)+2.8*np.cos(x/73+y/61)
sky=np.stack([93-47*f+lum,105-50*f+lum,109-48*f+lum],2)
Image.fromarray(np.uint8(sky)).save(p/'sky-glass.jpg',quality=94)
