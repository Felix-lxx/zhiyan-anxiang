"""Meter-scaled PBR surfaces for tapered concrete posts and their galvanized hardware."""
from pathlib import Path
import tempfile
import cv2
import numpy as np
from PIL import Image, ImageFont, ImageDraw

cache = Path(tempfile.gettempdir()) / 'zhiyan-aged-surfaces'
cache.mkdir(exist_ok=True)
grain_source = Path(__file__).parent / 'textures' / 'concrete-grain.jpg'
stone = np.asarray(Image.open(grain_source).convert('L')).astype('f')
stone -= cv2.GaussianBlur(stone, (0, 0), 11)
rng = np.random.default_rng(3171)
font = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 51)

def noise(w, h, nx, ny):
    data = rng.standard_normal((ny,nx),dtype='f')
    field = np.concatenate((data[:,-2:],data,data[:,:2]),axis=1)
    cell = int(round(w/nx))
    return cv2.resize(field,(w+4*cell,h),interpolation=cv2.INTER_CUBIC)[:,cell:cell+w]

def paint(base,col,weight):
    base += (col-base)*weight[...,None]

def physical(rgb, height, roughness):
    dx = cv2.Sobel(height, -1, 1, 0) * .31
    dy = cv2.Sobel(height, -1, 0, 1) * .31
    m = np.sqrt(1+dx*dx+dy*dy)
    norm = np.stack([127.5*(1-dx/m),127.5*(1+dy/m),127.5*(1+1/m)],2)
    return [np.uint8(np.clip(q,0,255)) for q in (rgb, norm, roughness)]

def write(name, textures):
    for channel, tex in zip(('', '-n', '-r'),textures):
        Image.fromarray(tex).save(cache / ('pole-'+name+channel+'.jpg'),quality=95,subsampling=0)

def pole(index):
    w,h = 384, 3136
    theta = np.arange(w,dtype='f')[None,:]/w
    z = 6.64 - np.arange(h,dtype='f')[:,None]*6.76/(h-1)
    cloud=noise(w,h,6,22)
    fines=noise(w,h,142,1280)
    stain=noise(w,h,24,112)
    runs=noise(w,h,43,11)
    grain = cv2.remap(stone, np.broadcast_to((theta*0.89+index*.71)*390,z.shape[:1]+(w,)).copy(),
                      np.broadcast_to(z*390+index*99,(h,w)).copy(),
                      cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
    pores = np.clip((-.066*grain-fines*.51-stain*.24-.89)*1.4,0,1)
    damping = np.clip(np.exp(-np.maximum(z,0)/.46) * (.92+.16*cloud+.09*stain+.09*fines),0,1)
    cap = np.exp(-(6.64-z)/.31) * np.clip(.60+.20*cloud+.21*runs,0,1)
    join = np.exp(-((theta-(.125 if index%2 else .365))/.0032)**2) + np.exp(-((theta-(.625 if index%2 else .865))/.0032)**2)
    tone = 5.8*cloud+3.4*stain+3.9*fines+grain*.56+2.7*runs+3.2*join-17*pores
    color = np.array([146,141,130],dtype='f') + (tone+rng.uniform(-7,5))[...,None]
    paint(color, np.array([80,75,56])+tone[...,None],damping)
    paint(color, np.array([118,112,94])+tone[...,None],cap)
    rust = np.zeros((h,w),dtype='f')
    straps = [6.38,5.95]
    if index in (1,3,6,7):
        straps += [4.78,4.50,3.62,2.21,.69]
    for contact in straps:
        wet = np.exp(-np.abs(z-contact)/.029)*np.clip(.33+.19*cloud+.11*fines,0,.87)
        rust += wet
        for _ in range(4):
            at = rng.uniform(.1,.9)
            tail = np.clip((contact-z)*130,0,1)*np.exp(-np.clip(contact-z,0,20)/rng.uniform(.11,.45))
            rust += tail*np.exp(-((theta-at+.002*cloud)/rng.uniform(.003,.021))**2)*np.clip(.70+.19*stain+.17*fines,0,1)
    paint(color,np.array([107,72,49])+tone[...,None]*.7,np.clip(rust,0,.87))
    if index in (1,4,5,7):
        # Faded stencilled numbers on the street-facing half of the concrete, chipped away at the pores.
        label=Image.new('L',(w,h))
        draw=ImageDraw.Draw(label)
        cx = 204 if index < 5 else 229
        cy = int((6.64-2.02)*h/6.76)
        draw.rectangle((cx-44,cy-32,cx+44,cy+33),fill=255)
        field = np.asarray(label).astype('f') / 255
        paint(color, np.array([183,178,158])+tone[...,None],field*np.clip(.65+.18*fines-.62*pores,0,.95))
        label = Image.new('L',(w,h));draw=ImageDraw.Draw(label)
        draw.text((cx,cy),str(index+1).zfill(2),font=font,fill=255,anchor='mm')
        ink=np.asarray(label).astype('f')/255
        paint(color,np.array([52,55,51])+tone[...,None]*.62,ink*np.clip(.85+.12*stain-.57*pores,0,1))
    if index in (0,7):
        # Paint survives only in parts of the old visibility bands at the entrance.
        survival = np.clip(.60+.32*cloud+.23*stain+.15*fines-.47*pores,0,1)
        mask = (z>.34)&(z<1.03)
        strip = (((z+.42*theta+.004*fines)/.21)%1)<.5
        band = np.where(strip[:,:,None],np.array([152,120,60]),np.array([63,64,57]))
        paint(color,band+tone[...,None],survival*mask*.88)
    height = .033*grain+.12*fines+.08*stain+.28*join-.54*pores
    return physical(color,height,208+4.4*fines+8.8*pores+5.3*stain-18*damping)

parts = [pole(i) for i in range(8)]
write('cement',[np.concatenate(channel,axis=1) for channel in zip(*parts)])
w,h = 1024,768
a,b,c = noise(w,h,16,13),noise(w,h,72,60),noise(w,h,468,341)
oxide = np.clip((.54*a+.48*b+.25*c-.69)*2.3,0,1)
color = np.array([82,86,81])+(5*a+3*b+2*c)[...,None]
paint(color,np.array([116,74,49])+(5*b+4*c)[...,None],oxide)
write('iron',physical(color,.17*c+.11*b+.34*oxide,156+59*oxide+7*a+8*c))
