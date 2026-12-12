"""Physical wear in site coordinates and per-part pigment and grime atlases."""
import numpy as np, cv2 as cv, json, math, tempfile, sys, gc
from PIL import Image
from pathlib import Path
cv.setNumThreads(3)
cache=Path(tempfile.gettempdir())/'zhiyan-aged-surfaces'
rng=np.random.default_rng(460871)
def clip(a):return np.clip(a,0,1)
def read(name):return np.asarray(Image.open(cache/(name+'.jpg')).convert('RGB'))
def save(name,a,q=94):
    Image.fromarray(np.clip(a,0,255).astype('uint8')).save(cache/('cx-'+name+'.jpg'),quality=q,subsampling=0)
def noise(h,w,s,t=None):
    return cv.resize(rng.standard_normal((max(2,int(h/(t or s))),max(2,int(w/s))),dtype='f'),(w,h),interpolation=cv.INTER_CUBIC)
def normal(key,relief,strength,original=None):
    a=-strength*cv.Sobel(relief,-1,1,0)
    b=strength*cv.Sobel(relief,-1,0,1)
    if original is not None:
        a+=(original[:,:,0].astype('f')-127.5)/223.
        b+=(original[:,:,1].astype('f')-127.5)/223.
    d=1/np.sqrt(1+a*a+b*b)
    save(key+'-n',np.dstack([127.5*(1+a*d),127.5*(1+b*d),127.5*(1+d)]),91)
def fixtures():
    # Per-panel glazing. The central areas stay substantially clearer than the seals.
    h,w=1024,512
    X=np.linspace(0,1,w,dtype='f')[None,:];Y=np.linspace(1,0,h,dtype='f')[:,None]
    for k in ['glass','lamp']:
        fields=[]
        for j in range(6):
            wide=noise(h,w,99);detail=noise(h,w,14);dust=noise(h,w,2)
            d=np.minimum(np.minimum(X,1-X)*.68,np.minimum(Y,1-Y))
            runoff=noise(h,w,5,110)
            stale=clip(1-d/.095+.19*wide+.081*detail+.053*dust)
            grime=clip(.56*stale+.49*np.exp(-Y/.086)+.15*detail*stale+.16*runoff*np.exp(-(1-Y)/.27)+.06*dust)
            r=13+4.3*wide+3.2*detail+2.1*dust+grime*63+runoff*(2.4+stale*5.4)
            r+=clip((dust+detail*.42-2.21)*1.81)*72
            if k=='glass':fields.append(np.clip(r,6,101))
            else:fields.append(clip(.08+.52*stale+.21*grime))
        if k=='glass':save('pane-r',np.vstack([np.hstack(fields[:3]),np.hstack(fields[3:])]),95)
    # 64 different rubber sections. One tile per block, along travel vertically.
    parts=[];heights=[];rough=[]
    h=w=288
    X=np.linspace(-1,1,w,dtype='f')[None,:];Y=np.linspace(-1,1,h,dtype='f')[:,None]
    for j in range(64):
        wear=rng.uniform(.24,1.15)
        grain=rng.standard_normal((h,w),dtype='f')
        stain=noise(h,w,46);dirt=noise(h,w,19);rug=noise(h,w,6);fine=noise(h,w,2.4)
        tire=noise(h,w,2.2,84)
        edge=clip((np.maximum(abs(X),abs(Y))-.78)*5.5+.22*rug)
        crown=clip(1.26-1.6*abs(Y)+stain*.32)
        worn=clip(.32*grain+.5*fine+.56*rug+.27*stain+.54*dirt+.29*tire+1.25*edge+wear*crown-1.42)
        soil=clip(edge+stain*.3+dirt*.21+tire*.09)
        val=37+4*stain+4*dirt+4*rug+3.3*grain+19*soil+2.6*tire
        rubber=np.dstack([val+2,val,val-3])
        if j%2:
            ochre=9*stain+6*rug+5.6*grain+5.4*tire-18*soil-21*wear*crown+4*dirt+rng.uniform(-10,6)
            color=np.dstack([189+ochre,141+ochre*.83,60+ochre*.66])
            cut=clip(worn*1.21+.16*soil+.075*grain)
            rubber=rubber*cut[:,:,None]+color*(1-cut[:,:,None])
        heights.append(grain*.27+fine*.38+.26*rug-.67*worn)
        rough.append(177+stain*10+9*grain+23*soil-35*wear*crown+5*tire)
        parts.append(rubber)
    def grid(a):return np.vstack([np.hstack(a[j:j+8]) for j in range(0,64,8)])
    save('rubber',grid(parts));save('rubber-r',grid(rough),88);normal('rubber',grid(heights),.068)
    print('Window roughness and segment-specific rubber',flush=True)
def ground(key,street):
    info=json.loads((cache/'ground-plan.json').read_text('utf8'))
    layout=json.loads((cache/'site-check.json').read_text('utf8'))
    drains=json.loads((cache/'street-drains.json').read_text('utf8'))
    old=read(key+'-aged')
    n=old.shape[0];ppm=n/88.8
    mask=np.zeros((n,n),np.uint8)
    def pixel(x,y):return (round((x+44.4)*ppm-.5),round((44.4-y)*ppm-.5))
    for face in info[key]:cv.fillPoly(mask,[np.int32([pixel(*v) for v in face])],255)
    d=cv.distanceTransform(mask,cv.DIST_L2,5)/ppm
    small=cv.GaussianBlur(cv.resize(d,(896,896)),(0,0),2.6)
    dy,dx=np.gradient(small)
    def axis(x,y):
        i,j=int(895*y/n),int(895*x/n)
        return math.atan2(dx[i,j],-dy[i,j])
    def field(s):return noise(n,n,ppm*s)
    large=field(2.1);mid=field(.51);bit=field(.109);fine=field(.034)
    dust=clip(.49+.32*mid+.25*large+.23*bit+.16*fine)
    fringe=clip(1-d/(.42 if street else .24)+.16*bit+.07*fine)
    grey=cv.cvtColor(old,cv.COLOR_RGB2GRAY).astype('f')
    src=cv.GaussianBlur(grey,(0,0),2.1)
    runs=np.zeros_like(mask);spall=np.zeros_like(mask);spurs=np.zeros_like(mask)
    def fissure(x,y,bearing,length,power,branch=1):
        direction=bearing;path=[(int(x),int(y))]
        for j in range(max(4,int(length/.069))):
            direction+=.41*(bearing-direction)+rng.normal(0,.47)
            radius=ppm*rng.uniform(.035,.107)
            x+=radius*math.cos(direction);y+=radius*math.sin(direction)
            if not (0<=x<n and 0<=y<n and mask[int(y),int(x)]):break
            q=round(x),round(y);path.append(q)
            if branch and j>2 and rng.random()<.13:
                fissure(x,y,direction+rng.choice([-1,1])*rng.uniform(.74,1.63),rng.uniform(.18,.61),power*.68,0)
        if len(path)>3:
            cv.polylines(runs,[np.int32(path)],False,int(power),1,cv.LINE_AA)
            if branch and rng.random()<.45:
                cv.polylines(spurs,[np.int32(path[:max(3,len(path)//2)])],False,155,2,cv.LINE_AA)
    def crumble(x,y,r):
        shape=[]
        for a in np.linspace(0,math.tau,11,endpoint=False):
            rad=r*rng.uniform(.58,1.19)
            shape.append((int(x+rad*math.cos(a)),int(y+.64*rad*math.sin(a))))
        cv.fillPoly(spall,[np.int32(shape)],int(rng.integers(140,254)),cv.LINE_AA)
    # Fissures interrupt only selected margins and long wheel paths.
    yd,xd=np.where((mask[::6,::6]>0)&(d[::6,::6]>.091))
    for i in rng.choice(len(xd),size=174 if street else 191,replace=False):
        x,y=xd[i]*6,yd[i]*6;th=axis(x,y)
        fissure(x,y,th+rng.normal(0,.65),rng.uniform(.51,2.82 if street else .83),rng.integers(110,229))
        if rng.random()<.48:crumble(x,y,ppm*rng.uniform(.045,.155 if street else .107))
    # Actual exposed patch edges anchor local branching and area loss.
    for p in drains:
        x,y=pixel(*p[1:3])
        for j in range(3):
            a=rng.uniform(0,math.tau)
            fissure(x+.23*ppm*math.cos(a),y+.23*ppm*math.sin(a),a,rng.uniform(.26,1.3),rng.integers(129,213))
    if street:
        for x,y,z in layout['pits']:
            if z>-.011:continue
            u,v=pixel(x,y)
            for j in range(9):
                a=rng.uniform(0,math.tau)
                fissure(u+.24*ppm*math.cos(a),v+.24*ppm*math.sin(a),a,rng.uniform(.29,1.3),rng.integers(132,212))
        # Broken polygon networks mostly on the outside of bends; leave large quiet spans.
        for k in rng.choice(len(xd),size=51,replace=False):
            x,y=xd[k]*6,yd[k]*6
            if d[y,x]>1.95:continue
            ang=axis(x,y)
            for j in range(rng.integers(4,15)):
                t=rng.normal(0,.36)*ppm
                u=x+math.cos(ang)*t+rng.normal(0,.148)*ppm
                v=y+math.sin(ang)*t+rng.normal(0,.148)*ppm
                radius=rng.uniform(.071,.21)*ppm
                path=np.asarray([(int(u+math.cos(q)*radius*rng.uniform(.66,1.3)),int(v+math.sin(q)*radius*rng.uniform(.76,1.19))) for q in np.arange(0,6.28,1.04)],dtype=np.int32)
                cv.polylines(runs,[path[:rng.integers(4,8)]],False,int(rng.integers(85,188)),1,cv.LINE_AA)
                if j%4==0:crumble(u,v,radius*.81)
    crack=runs.astype('f')/255
    fracture=spurs.astype('f')/255
    chips=spall.astype('f')/255
    chiprim=cv.dilate(chips,np.ones((3,3),np.uint8))-chips
    halo=cv.GaussianBlur(crack+fracture+chips,(0,0),2.62)
    if street:
        track=np.exp(-((d-1.37-.076*mid-.09*large)/.32)**2)*clip(.52+.21*mid+.24*large+.18*bit)
        # Differing aggregate on previous repairs and a gritty perimeter around the heads of the ramps.
        oldcuts=clip((cv.GaussianBlur(src,(0,0),9.8)-src-3)*.14)
        edgewear=clip(.56*bit+.42*fine+.39*mid+.36*large+1.17*fringe+.65*oldcuts-.94)
        grit=clip(.21*mid+.27*bit+.27*fine+.35*large+.62*fringe-.33)
        shoulder=np.zeros((n,n),np.uint8)
        for title,data in layout.items():
            if title=='pits':continue
            (x,y,_),theta,coords=data
            co,si=math.cos(theta),math.sin(theta)
            def xy(a,b):return pixel(x+a*co-b*si,y+a*si+b*co)
            for s in (-1,1):
                cv.line(shoulder,xy(coords[0],s*.181),xy(coords[-1],s*.181),187,3,cv.LINE_AA)
            for u in np.linspace(coords[0]+.13,coords[-1]-.13,9):
                if rng.random()<.51:continue
                px,py=xy(u,.17)
                fissure(px,py,-theta+1.52,rng.uniform(.21,.73),147,0)
        rubber=cv.GaussianBlur(shoulder,(0,0),1.23).astype('f')/255
        shade=.27*(src-74)+3.7*large+2.3*mid+2.62*bit-.27*(grey-src)
        shade+=13*grit-11*edgewear-10*track-12*oldcuts-24*fringe*dust-21*rubber
        shade+=-39*crack-16*fracture-17*chips+8*chiprim-24*halo
        shade+=np.minimum(14,np.maximum(-10,fine*6.8*edgewear))
        tint=fringe*(2+5*dust)+2.7*grit
        rough=read('street-aged-r')[:,:,0].astype('f')+14*grit-28*track-15*oldcuts+9*edgewear-12*halo
        rel=.21*fine-.76*crack-.91*chips-.41*fracture-.24*oldcuts-.5*edgewear
        normal(key,rel,.080,read('street-aged-n'))
    else:
        # Follow the joints in the actual paving pattern. Pick out weathered, open and chipped joints separately.
        delta=cv.GaussianBlur(grey,(0,0),1.31)-grey
        jnt=clip((delta-1.58)/13)
        seams=np.maximum(cv.blur(jnt,(8,1)),cv.blur(jnt,(1,8)))
        seam=clip((seams-.11)*1.93)
        grass=clip(.29*mid+.39*bit+.18*fine+.37*large+.39*fringe+.51*seam-.66)
        broken=clip((cv.dilate(seam,np.ones((4,4),np.uint8))*.91+.27*mid+.27*bit+.18*fine+.2*fringe-.84)*2.7)
        shade=-7+.15*(src-101)+4.6*mid+3.6*bit+3*fine-9*grass-15*seam-23*broken-8*fringe
        shade+=-38*crack-14*fracture-27*chips+11*chiprim-16*halo
        tint=1+2.7*dust+1.3*grass
        rough=read('walk-aged-r')[:,:,0].astype('f')+10*bit+14*broken-14*halo
        normal(key,.3*fine-1.3*jnt-1.45*broken-1.5*chips-.7*crack,.107)
    save(key+'-r',rough,90)
    out=old.astype('f')+shade[:,:,None]
    out[:,:,0]+=tint;out[:,:,2]-=tint*.8
    if not street:
        out[:,:,1]+=3.6*grass
        out[:,:,0]-=6.8*grass
    else:out=np.maximum(out,18)
    save(key,out,96)
    print('BAKE',key, np.quantile(old[:,:,1][mask>0],[.1,.5,.9]),np.quantile(out[:,:,1][mask>0],[.1,.5,.9]),flush=True)

def frontage(key):
    a=read(key).astype('f')
    h,w=a.shape[:2];l=cv.cvtColor(a,cv.COLOR_RGB2GRAY)
    mid=noise(h,w,49);det=noise(h,w,10);fine=noise(h,w,2.4)
    y=np.linspace(0,1,h,dtype='f')[:,None]
    line=clip((cv.GaussianBlur(l,(0,0),2.41)-l-4)*.082)
    if 'curb' in key:
        run=clip(.46*det+.23*mid+.38*fine+.45*y-.39)
        shift=-8-17*y-18*run-8*line+3*mid+2*det
    else:
        seam=np.maximum(cv.blur(line,(1,14)),cv.blur(line,(14,1)))
        run=clip(1.4*seam+.37*mid+.32*det+.23*fine-.49)
        shift=-7-21*run-12*seam+4*det+.19*(l-128)+4*mid
    b=a+shift[:,:,None];b[:,:,2]-=run*6
    save(key,b)
if __name__=='__main__':
    fixtures()
    for key in ('court-curb','court-landing','court-apron-01','court-apron-02','court-apron-04','court-apron-05'):
        frontage(key)
    gc.collect()
    ground('walk',False)
    gc.collect()
    ground('street',True)
