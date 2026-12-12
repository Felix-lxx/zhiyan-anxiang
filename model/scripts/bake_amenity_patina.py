"""Bake metre-scaled colour, roughness and normal maps for the close-up courtyard pass."""
import json, math, sys
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
rng=np.random.default_rng(98731)
out=Path(sys.argv[1])
tex=Path(__file__).parent/'textures'
def read(path,size=None):
    a=cv2.imread(str(path),cv2.IMREAD_COLOR)
    if a is None:a=np.array(Image.open(path).convert('RGB'))
    else:a=cv2.cvtColor(a,cv2.COLOR_BGR2RGB)
    return cv2.resize(a,size,interpolation=cv2.INTER_AREA) if size else a
def noise(w,h,nx,ny):
    return cv2.resize(rng.normal(0,1,(max(2,ny),max(2,nx))).astype('f'),(w,h),interpolation=cv2.INTER_CUBIC)
def save(n,a):
    Image.fromarray(np.uint8(np.clip(a,0,255))).save(out/(n+'.jpg'),quality=96,subsampling=0)
def norms(n,height,power):
    dx=cv2.Sobel(height.astype('f'),cv2.CV_32F,1,0)*power
    dy=cv2.Sobel(height.astype('f'),cv2.CV_32F,0,1)*power
    d=np.sqrt(1+dx*dx+dy*dy)
    save(n+'-n',np.stack([127.5*(1-dx/d),127.5*(1+dy/d),127.5*(1+1/d)],2))
def blend(a,b,f):return a+(b-a)*f[:,:,None]
def patina_roof(index):
    w,h=3072,768
    x=np.arange(w,dtype='f')[None,:]*14.5/w
    v=np.arange(h,dtype='f')[:,None]/(h-1)
    age=noise(w,h,31,9);flakes=noise(w,h,283,65);fine=noise(w,h,910,215);streak=noise(w,h,174,5)
    atlas=read(out/'roof-source.jpg',(w,h)).astype('f')
    grain=cv2.cvtColor(atlas,cv2.COLOR_RGB2GRAY)
    grain=(grain-np.mean(grain))/(np.std(grain)+1)
    ridges=14.5/91
    sheet=np.floor(x/(ridges*7)).astype(int)
    variations=rng.uniform(-19,17,16)[sheet]
    replacement=(sheet==([4,10] if index else [2,8])[0]) | (sheet==([4,10] if index else [2,8])[1])
    q=np.minimum((x+.003)%(ridges*7),ridges*7-(x+.003)%(ridges*7))
    overlap=np.exp(-q/.028)
    # Downhill rivulets run in the valleys. Wet laps, torn paint and old repairs vary by sheet.
    moist=np.clip(.38+.22*streak+.12*age,0,1)*(.17+.83*v**1.5)
    gully=np.clip((np.cos(x/ridges*math.tau-.88)+.42)*.52,0,1)
    basin=.63*age+.44*flakes+.24*fine+.32*grain+.75*moist+.64*overlap
    for cx,cy,rx,ry in ([(1.9,.72,.57,.22),(5.61,.36,.67,.38),(9.87,.85,.64,.20),(13.3,.55,.30,.23)] if index else [(1.00,.37,.28,.25),(4.51,.69,.60,.25),(8.0,.55,.41,.39),(12.26,.88,.73,.18)]):
        basin+=1.05*np.exp(-((x-cx)/rx)**2-((v-cy)/ry)**2)
    basin+=.90*np.exp(-(1-v)/.064)+.40*gully*moist
    raw_zinc=np.clip((basin-.55)*1.40,0,1)
    oxide=np.clip((basin-1.25)*2.5,0,1)
    # Fine streaks from fewer corroded fixings, as opposed to a dot at every washer.
    for t in rng.choice(np.arange(1,91,3),size=13,replace=False):
        cx=(t+.795)*ridges;cy=rng.choice([.044,.50,.956])
        tail=v-cy
        oxide+=.75*np.exp(-np.minimum(60,((x-cx)/.019)**2))*(tail>0)*np.exp(-np.maximum(0,tail)/rng.uniform(.045,.17))
    oxide=np.clip(oxide*(.53+.43*overlap+.31*moist),0,1)
    bare_sheet=np.clip(.52+.17*age+.15*flakes,0,1)*replacement
    run=np.clip(streak*.41+.16*flakes,0,1)*v**.77
    fade=np.clip((.39*age+.39*flakes+.32*streak+.31*grain+.46*v+.61*overlap-.15)*1.45,0,1)
    val=variations+7.3*age+2.9*fine+3.2*grain-13*moist-4.3*gully*moist
    rgb=np.array([140,140,129])+val[:,:,None]-(9.4*run)[:,:,None]
    rgb=blend(rgb,np.array([164,157,138])+(6*streak+6*grain)[:,:,None],fade*.57)
    rgb=blend(rgb,np.array([106,110,106])+(4.7*grain+5*flakes+3*fine)[:,:,None],raw_zinc)
    rgb=blend(rgb,np.array([113,75,51])+(9*grain+6*flakes+4*fine)[:,:,None],oxide)
    rgb=blend(rgb,np.array([128,139,140])+(8.3*streak+4*grain+4*flakes)[:,:,None],bare_sheet*.73)
    name=f'canopy-{index}'
    save(name,rgb);save(name+'-r',182+raw_zinc*5+oxide*46+fine*4+age*5)
    norms(name,fine*.08+grain*.17-raw_zinc*.18+oxide*.32,.30)
def boards():
    w,h=2048,896
    X=np.arange(w,dtype='f')[None,:]/w*2.25;Y=np.arange(h,dtype='f')[:,None]/h*.82
    fibers=noise(w,h,14,530);mid=noise(w,h,13,63);bleach=noise(w,h,14,29)
    warp=.0034*np.sin(X*4.3+Y*12)+.0016*noise(w,h,10,16)
    rings=np.zeros((h,w),'f')
    for cx,cy,l,f in [(.28,.16,.091,.012),(.87,.49,.14,.021),(1.71,.29,.10,.018),(1.3,.73,.13,.015)]:
        r2=((X-cx)/l)**2+((Y-cy)/f)**2
        warp+=.0051*np.exp(-r2*.15)*np.sign(Y-cy)
        rings+=np.exp(-r2*.33)*(6.5*np.cos(np.sqrt(r2+.001)*8)-13*np.exp(-r2*1.4))
    wave=np.sin((Y+warp)*1990+2.1*mid)
    grain=mid*4.3+fibers*3.8+np.minimum(wave+.33,0)*6.4+rings
    bare=np.clip((bleach*.58+.46*mid+.25*fibers+.27)*1.8,0,1)
    a=np.array([123,90,60])+grain[:,:,None]
    a=blend(a,np.array([154,145,123])+(grain*.92)[:,:,None],bare)
    slits=np.clip((-fibers-.6*mid-1.3)*1.6,0,1)
    save('wood',a-slits[:,:,None]*21)
    save('wood-r',180+bare*42+mid*5+fibers*6)
    norms('wood',.17*fibers+.10*wave-.37*slits,.42)
    w,h=1024,768
    a=noise(w,h,14,12);b=noise(w,h,91,93);c=noise(w,h,430,510)
    mask=np.clip((.67*a+.45*b+.34*c-.83)*2.8,0,1)
    save('iron',blend(np.array([82,85,78])+(5*a+5*b+5*c)[:,:,None],np.array([120,81,57])+(6*b+8*c)[:,:,None],mask))
    save('iron-r',179+29*mask+9*b+6*c);norms('iron',.19*c+.24*mask,.34)
    # An unshadowed surface for all coping faces; no dark moss band from the previous wall-plaster atlas.
    substrate=read(tex/'concrete-grain.jpg',(w,h)).mean(2).astype('f')
    grain=substrate-cv2.GaussianBlur(substrate,(0,0),14)
    val=grain*.63+2.8*b+3.3*a+1.8*c
    save('coping',np.array([150,145,130])+val[:,:,None]);save('coping-r',210+7*b+4*c);norms('coping',.035*grain+.09*c,.30)
    for idx in range(2):
        im=read(out/f'notice-input-{idx}.jpg').astype('f');hh,ww=im.shape[:2]
        u=np.linspace(0,1,ww)[None,:];v=np.linspace(0,1,hh)[:,None]
        fog=noise(ww,hh,18,12);paper=noise(ww,hh,126,67);runs=np.maximum(noise(ww,hh,108,3)-.48,0)
        lum=im.mean(2)
        im=.83*im+.17*lum[:,:,None]
        sun=np.clip(.18+.10*fog+.10*(1-v),.06,.40)
        im=blend(im,np.array([196,185,153]),sun)
        grime=(np.exp(-np.minimum(u,1-u)/.021)*12+np.exp(-v/.042)*15+
               np.exp(-(1-v)/.072)*(8+7*np.clip(fog,0,2))+runs*5.8+paper*1.7)
        save(f'notice-{idx}',im-grime[:,:,None])
def roads():
    n=4096;metres=88.8/n;plan=json.loads((out/'road.json').read_text('utf8'))
    def px(x,y):return (round((x/88.8+.5)*(n-1)),round((.5-y/88.8)*(n-1)))
    road=np.zeros((n,n),'uint8')
    for tri in plan['road']:cv2.fillPoly(road,[np.int32([px(*v) for v in tri])],255)
    dist=cv2.distanceTransform(road,cv2.DIST_L2,5)*metres
    wide=noise(n,n,28,31);m=noise(n,n,103,116);grain=noise(n,n,523,534)
    field=cv2.GaussianBlur(cv2.resize(dist,(768,768)),(0,0),4)
    gy,gx=np.gradient(field)
    def tangent(u,v):
        i,j=int(v*767/(n-1)),int(u*767/(n-1))
        return math.atan2(gx[i,j],-gy[i,j])
    joints=np.zeros_like(road);patch=np.full_like(road,128);lip=np.zeros_like(road)
    def walk(u,v,angle,length,ink,widep,side=True):
        heading=angle;pts=[(u,v)];count=max(3,round(length/.12))
        for k in range(count):
            heading+=.24*math.sin(angle-heading)+rng.normal(0,.27)
            step=rng.uniform(3.7,7.4);u+=step*math.cos(heading);v+=step*math.sin(heading)
            if not(2<u<n-2 and 2<v<n-2) or road[int(v),int(u)]==0:break
            pts.append((u,v))
            if side and 2<k<count-2 and rng.random()<.06:
                walk(u,v,heading+rng.choice([-1,1])*rng.uniform(.65,1.3),rng.uniform(.29,1.24),int(ink*.72),1,False)
        if len(pts)>2:cv2.polylines(joints,[np.int32(pts)],False,ink,widep,cv2.LINE_AA)
    rr,cc=np.where(road[::6,::6]>0);ids=rng.permutation(len(rr))
    accepted=[]
    for ii in ids[:1400]:
        u,v=int(cc[ii]*6),int(rr[ii]*6);theta=tangent(u,v)
        if dist[v,u]<.16:continue
        if len(accepted)<57 and all((u-a)**2+(v-b)**2>95**2 for a,b in accepted):
            accepted.append((u,v))
            L=rng.uniform(.74,3.8)/metres;W=rng.uniform(.33,1.51)/metres
            ct,st=math.cos(theta),math.sin(theta);p=[]
            for a in np.linspace(0,math.tau,33)[:-1]:
                scale=rng.uniform(.87,1.12)
                ca,sa=math.cos(a),math.sin(a);power=.61 if len(accepted)%6==0 else .91
                xx=.5*L*math.copysign(abs(ca)**power,ca)*scale;yy=.5*W*math.copysign(abs(sa)**power,sa)*scale
                p.append((u+ct*xx-st*yy,v+st*xx+ct*yy))
            poly=np.int32(p)
            cv2.fillPoly(patch,[poly],int(rng.choice([104,108,111,114,118,120,137,141,144])),cv2.LINE_AA)
            if len(accepted)%3==0:cv2.polylines(lip,[poly[:rng.integers(9,25)]],False,118,2,cv2.LINE_AA)
        if rng.random()<(.26 if dist[v,u]<1.0 else .105):
            walk(u,v,theta+rng.uniform(-.56,.56),rng.uniform(.8,4.6),int(rng.integers(100,218)),int(rng.choice([1,1,1,2])))
    src=read(out/'road-input.jpg',(n,n))
    aggregate=read(tex/'worn-aggregate.jpg',(900,900)).mean(2).astype('f')
    aggregate-=np.median(aggregate)
    phase=np.tile(aggregate,(5,5))[:n,:n]
    delta=(patch.astype('f')-128)*np.clip(.80+.14*m+.21*grain,.37,1.3)
    dust=np.exp(-dist/.49)*np.maximum(.2,1+.22*m)
    cracks=joints.astype('f')/255
    fine=phase*.22
    relief=delta*.044-cracks*.62-lip.astype('f')*.001+grain*.10+fine*.027
    for item in plan['pits']:
        pts=np.int32([px(*p) for p in item['outer']]);cv2.fillPoly(lip,[pts],188)
    change=delta+wide*4.7+m*2.6+fine+3.1*dust-27*cracks-lip.astype('f')*.064
    rgb=src.astype('f')+change[:,:,None]
    rgb[:,:,0]+=dust*2.3
    save('streets',rgb);save('streets-r',206+wide*4.4+grain*5+delta*.34-cracks*19+fine*.6)
    norms('streets',relief,.45)
    # Worn thermoplastic coverage, with small missing islands that show real asphalt through them.
    w=h=1536
    a=noise(w,h,28,27);b=noise(w,h,150,140);c=noise(w,h,650,670)
    cov=np.clip((.75*a+.52*b+.43*c+.91)*2.8,0,1)
    for key,col in [('white',[183,177,153]),('yellow',[180,148,84])]:
        val=6*a+5*b+4*c
        rgba=np.dstack([np.array(col)+val[:,:,None],cov*255])
        Image.fromarray(np.uint8(np.clip(rgba,0,255))).save(out/(key+'.png'))
    w=h=3072
    base=read(out/'walk-input.jpg',(w,h)).astype('f')
    a=noise(w,h,39,40);b=noise(w,h,197,202);c=noise(w,h,967,904)
    masks=np.clip((.72*a+.4*b+.21*c-.73)*1.3,0,.83)
    val=3.7*a+3.1*b+2.8*c-masks*18
    save('footpath',base+val[:,:,None])
for i in range(2):patina_roof(i)
boards();roads()
