"""Bake site-scale asphalt, rendered brickwork and corrugated roof finishes for the courtyard."""
import json
from pathlib import Path
from tempfile import gettempdir
import cv2
import numpy as np
from PIL import Image

cache = Path(gettempdir()) / 'zhiyan-reference-detail'
rng = np.random.default_rng(22739)

def read(filename, size):
    return cv2.resize(np.array(Image.open(cache / filename).convert('RGB')), size, interpolation=cv2.INTER_AREA)

def field(w, h, nx, ny):
    return cv2.resize(rng.normal(size=(max(2, ny), max(2, nx))).astype('f'), (w, h), interpolation=cv2.INTER_CUBIC)

def write(filename, pixels):
    Image.fromarray(np.clip(pixels, 0, 255).astype('uint8')).save(cache / filename, quality=95, subsampling=0)

def normal(name, height, strength):
    dx = cv2.Sobel(height, cv2.CV_32F, 1, 0) * strength
    dy = cv2.Sobel(height, cv2.CV_32F, 0, 1) * strength
    mag = np.sqrt(1 + dx * dx + dy * dy)
    write(name, np.stack([(1-dx/mag)*127.5, (1+dy/mag)*127.5, (1+1/mag)*127.5], axis=2))

def road():
    n = 4096
    plan = json.loads((cache/'wear-geometry.json').read_text('utf8'))
    mask = np.zeros((n, n), 'uint8')
    def uv(x, y):
        return (round((x/88.8+.5)*(n-1)), round((.5-y/88.8)*(n-1)))
    for tri in plan['road']:
        cv2.fillPoly(mask, [np.int32([uv(x,y) for x,y in tri])], 255)
    edge = cv2.distanceTransform(mask, cv2.DIST_L2, 5) * (88.8/n)
    old = read('renew-road-colour.jpg', (n,n)).mean(2, dtype='f')
    base = read('base-roads.jpg', (n,n)).mean(2, dtype='f')
    aggregate = read('courtyard-road-aged.jpg', (n,n)).mean(2, dtype='f')
    old_grain = old - cv2.GaussianBlur(old, (0,0), 2)
    fresh = aggregate - cv2.GaussianBlur(aggregate, (0,0), 3)
    broad = field(n,n,19,21)
    medium = field(n,n,81,72)
    low = cv2.GaussianBlur(base, (0,0), 8)
    # Newer reinstatements concentrate near inspection chambers rather than all over the street.
    service = np.zeros_like(mask)
    for x,y in plan['covers'] + [[-21.83,-36.61]]:
        cv2.ellipse(service, uv(x,y), (round(2.0*n/88.8),round(1.15*n/88.8)), 24,0,360,255,-1)
    service = cv2.blur(service, (85,85)).astype('f')/255
    shoulder = np.exp(-edge/.48)
    wheel = np.exp(-((edge-1.18)/.45)**2) * np.clip(.59+.24*broad,0,1)
    tone = (76 + .48*(low-76) + .13*(aggregate-78) + .09*(old-78)
            + service*.40*(old-78) + .61*old_grain + .54*fresh + 2.1*broad
            + medium*1.6 - 2.9*wheel - shoulder*(3+np.clip(2.7*medium,-2,4)))
    # Meandering fractures feather into original aggregate and only widen locally.
    cracks = np.zeros_like(mask)
    rr = np.random.default_rng(7731)
    def fissure(x,y,angle,length,branch):
        pts=[uv(x,y)]
        steps=round(length/.10)
        for j in range(steps):
            angle += rr.normal(0,.19)
            x += np.cos(angle)*.10
            y += np.sin(angle)*.10
            pts.append(uv(x,y))
            if branch and steps*.28 < j < steps*.7 and rr.random()<.048:
                fissure(x,y,angle+rr.choice([-1,1])*.82,rr.uniform(.28,1.0),False)
        cv2.polylines(cracks,[np.int32(pts)],False,int(rr.integers(75,191)),int(rr.choice([1,1,2])),cv2.LINE_AA)
    for _ in range(540):
        x,y=rr.uniform(-44,44,2)
        u,v=uv(x,y)
        if mask[v,u] and (edge[v,u]<1.45 or rr.random()<.35):
            fissure(x,y,rr.uniform(-3.14,3.14),rr.uniform(1.4,5.6),True)
    lost = (cracks.astype('f')/255)*np.clip(.78+.18*medium,.36,1)
    tone -= lost*35
    write('final-asphalt.jpg', np.stack([tone+3.2+shoulder*2.1, tone+.8, tone-2.5-shoulder*.4],2))
    write('final-asphalt-r.jpg', 207+medium*4+broad*2-wheel*9-shoulder*4-lost*24+fresh*.58)
    normal('final-asphalt-n.jpg', old_grain*.031+fresh*.031-lost*1.1, .34)

def masonry():
    w,h=5632,512
    X=np.arange(w,dtype='f')[None,:]*24/w
    Z=(h-.5-np.arange(h,dtype='f')[:,None])*2.10/h
    macro=field(w,h,27,4)
    mid=field(w,h,120,14)
    teeth=field(w,h,620,57)
    grit=rng.normal(0,1,(h,w)).astype('f')
    stains=field(w,h,46,3)
    runs=np.maximum(0,field(w,h,185,3)+.4*field(w,h,434,5)-.47)
    drip=runs*(.45+.55*np.maximum(0,stains)) * np.exp(-((2.12-Z)/(.44+.5*np.maximum(0,stains)))**2)
    damp=np.clip((.30+.08*macro+.035*mid-Z)*4,0,1)
    source=read('plaster.jpg',(w,h)).mean(2,dtype='f')
    # Mortar bed, friable brown-coat plaster and surviving lime finish use offset thresholds.
    damage=.55*macro+.36*mid+.19*teeth+.09*grit+.7*damp+.15*runs
    roughcoat=np.clip((damage-.78)*7,0,1)
    brick=np.clip((damage-1.14)*9,0,1)
    course=np.floor((Z+.0018*teeth)/.077)
    xx=(X+.127*(course%2)+.0015*teeth)/.252
    zz=(Z+.0018*teeth)/.077
    gap=np.minimum(np.minimum(xx%1,1-xx%1)*.252,np.minimum(zz%1,1-zz%1)*.077)
    solid=np.clip((gap-.0038)*430,0,1)
    unit=np.sin(np.floor(xx)*21.73+course*65.1)*5
    paint=np.stack([161+.31*(source-145),151+.32*(source-145),129+.29*(source-145)],2)
    grain=macro*6+mid*3.5+teeth*2.5+grit*2.4-13*drip-36*damp
    paint+=grain[:,:,None]
    under=np.array([132,123,105])+(.51*grain+teeth*3.1+grit*4.0)[:,:,None]
    palette=np.array([137,95,74])+(unit+mid*3+teeth*3.5+grit*3.7-14*damp)[:,:,None]
    joints=np.array([110,105,91])+(grit*3+mid*4-15*damp)[:,:,None]
    exposed=joints+(palette-joints)*solid[:,:,None]
    rgb=paint+(under-paint)*roughcoat[:,:,None]
    rgb+=(exposed-rgb)*brick[:,:,None]
    write('final-masonry.jpg',rgb)
    write('final-masonry-r.jpg',213+roughcoat*13+brick*(4+solid*5)-damp*26+teeth*3)
    normal('final-masonry-n.jpg', teeth*.13+grit*.085-roughcoat*.67-brick*(1.04+(1-solid)*1.12),.31)

def sheet(index):
    w,h=3000,760
    x=np.arange(w,dtype='f')[None,:]*14.5/w
    y=np.arange(h,dtype='f')[:,None]*3.6/h
    broad=field(w,h,21,7);fine=field(w,h,275,73);speck=field(w,h,1000,260)
    dirt=field(w,h,96,8)
    laps=np.minimum((x+.007)%1.115,1.115-(x+.007)%1.115)
    edge=np.minimum(np.minimum(y,3.6-y),np.minimum(x,14.5-x))
    exposure=np.exp(-edge/.062)*1.65+np.exp(-laps/.014)*1.22+.30*field(w,h,45,9)
    for rail in [.16,1.80,3.44]:
        for i in range(1,91,3):
            u=(i+.795)*14.5/91
            dx=(x-u)/.017
            tail=y-rail
            exposure+=np.exp(-np.minimum(32,dx*dx+(tail/.026)**2))*1.5
            exposure+=.87*np.exp(-np.minimum(32,(dx*.74)**2+np.maximum(tail,0)/.12))*((tail>0)&(tail<.38))
    chips=np.clip((exposure+.36*fine+.22*speck-1.02)*2.2,0,1)
    rust=np.clip((exposure+.43*fine+.16*speck-1.37)*3.2,0,1)
    shade=7*broad+4*dirt+2*speck-1.6*np.maximum(dirt,0)*y
    rgb=np.array([158,159,150]) + shade[:,:,None]
    zinc=np.array([116,122,118])+(5*broad+6*fine)[:,:,None]
    oxide=np.array([123,78,49])+(11*fine+7*speck)[:,:,None]
    rgb+=(zinc-rgb)*chips[:,:,None]
    rgb+=(oxide-rgb)*rust[:,:,None]
    write(f'final-sheet-{index}.jpg',rgb)
    write(f'final-sheet-{index}-r.jpg',158+10*fine+chips*25+rust*32)
    normal(f'final-sheet-{index}-n.jpg',speck*.075+chips*.22+rust*.30,.26)

if __name__=='__main__':
    road()
    masonry()
    for i in range(2): sheet(i)
