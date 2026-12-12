"""Keep tyres, gaps, grille and mouldings from the source GLB while refinishing body paint and glass."""
from pathlib import Path
import sys,json,struct,io
from PIL import Image
import numpy as np
import cv2
from resident_sources import models
p=Path(sys.argv[1])
def maps(key):
    raw=models[key].read_bytes();l=struct.unpack_from('<I',raw,12)[0];g=json.loads(raw[20:20+l])
    mats=g['materials'][0]['pbrMetallicRoughness']
    def extract(name):
        index=g['textures'][mats[name]['index']]['source'];b=g['bufferViews'][g['images'][index]['bufferView']];a=28+l+b.get('byteOffset',0)
        return np.asarray(Image.open(io.BytesIO(raw[a:a+b['byteLength']])).convert('RGB')).copy()
    index=g['textures'][g['materials'][0]['normalTexture']['index']]['source']
    chunk=g['bufferViews'][g['images'][index]['bufferView']]
    start=28+l+chunk.get('byteOffset',0)
    normal=np.array(Image.open(io.BytesIO(raw[start:start+chunk['byteLength']])).convert('RGB'))
    return extract('baseColorTexture'),extract('metallicRoughnessTexture'),normal
def smooth(a,lo,hi):
    t=np.clip((a-lo)/(hi-lo),0,1);return t*t*(3-2*t)
items=[('family',[(0,(66,83,96)),(2,(117,55,48))]),('luxury',[(1,(165,151,128)),(3,(156,157,153))]),
       ('wheelie',[(4,(62,95,137)),(5,(63,66,61)),(6,(75,112,68))])]
for key,variants in items:
    albedo,orm,source_normal=maps(key)
    h,w=albedo.shape[:2]
    tri=np.load(p/(key+'-spatial.npz'));uv=tri['uv'].copy();uv[:,:,0]*=w-1;uv[:,:,1]=(1-uv[:,:,1])*(h-1)
    surfaces=np.zeros((h,w,4),'float32')
    for pts,xyz,n in zip(uv,tri['xyz'],tri['normal']):
        x,y,z=xyz
        cv2.fillConvexPoly(surfaces,np.int32(np.round(pts)),(float(z),float(y),float(abs(2*x-1)),float(n[2])))
    z,y,X,nz=cv2.split(surfaces)
    a=albedo.astype('f');R,G,B=cv2.split(a);lum=a@np.array([.28,.54,.18],'f')
    if key=='family':
        paint=smooth(G-R,2.1,11)*smooth(lum,13,41)
    elif key=='luxury':
        paint=smooth(lum,49,105)*smooth(R-B,1,13)
    else:
        paint=smooth(G-R,1.5,7.5)*smooth(lum,11,33)
    if key!='wheelie':
        # Identify glazed bands by geometry as well as hue, so pillar paint and rims remain intact.
        shell=smooth(z,.585,.665)*(1-smooth(z,.94,.982))
        side=smooth(X,.55,.75)*(1-smooth(abs(nz),.45,.92))
        end=np.maximum(np.exp(-((y-.305)/.12)**4),np.exp(-((y-.735)/.11)**4))*smooth(abs(nz),.22,.48)*(1-smooth(abs(nz),.92,.98))
        glass=shell*np.maximum(side,end)
        if key=='family':glass*=1-smooth(G-R,3.3,11.5)
        else:glass*=np.maximum(smooth(lum,80,152),.42)
    else:glass=np.zeros_like(lum)
    if key!='wheelie':
        axle=np.minimum(((y-.197)/.087)**2,((y-.806)/.087)**2)+((z-.208)/.224)**2
        paint*=1-smooth(X,.57,.73)*(1-smooth(axle,1.04,1.24))
        if key=='family':
            glass=np.maximum(glass,smooth(z,.576,.68)*(1-smooth(G-R,2.8,9.))*(1-smooth(z,.945,.992)))
            # Close the original windscreen UV islands, including the photographed specular shapes inside the pane.
            clear=np.zeros((h,w),np.uint8)
            for poly in [[(126,248),(147,244),(155,257),(159,291),(151,314),(125,308)],
                         [(26,247),(53,250),(54,302),(24,306)]]:
                cv2.fillPoly(clear,[np.int32(np.array(poly)*[w/320,h/320])],255)
            glass=np.maximum(glass,cv2.GaussianBlur(clear,(9,9),1.7)/255.)
        if key=='luxury':
            # Glazing on the cream sedan has very little chroma difference from the paint. Use physical height and slope.
            sides=smooth(X,.64,.77)*(1-smooth(np.abs(nz),.63,.87))
            winds=np.maximum(np.exp(-((y-.295)/.117)**6),np.exp(-((y-.736)/.108)**6))*smooth(abs(nz),.20,.49)*(1-smooth(abs(nz),.93,.986))
            glass=np.maximum(glass,smooth(z,.60,.685)*(1-smooth(z,.932,.987))*np.maximum(sides,winds))
        glass=np.float32(np.clip(glass,0,1))
    # Feather UV islands by a texel to preserve filtered edges at overview distance.
    paint=cv2.GaussianBlur(paint,(3,3),.6);glass=cv2.GaussianBlur(glass,(3,3),.7)
    rng=np.random.default_rng(718)
    broad=cv2.resize(rng.normal(0,1,(75,67)).astype('f'),(w,h),interpolation=cv2.INTER_CUBIC)
    tex_detail=lum-cv2.GaussianBlur(lum,(0,0),8)
    median=float(np.median(lum[paint>.5])) if np.any(paint>.5) else 80
    for i,color in variants:
        gain=np.clip((lum+10)/(median+10),.32,1.83)
        body=np.array(color,'f')*np.power(gain[:,:,None],.85)+(.16*tex_detail)[:,:,None]
        foot=(1-smooth(z,.11,.45))*(.7+.18*broad)
        if key=='wheelie':
            body+=((3.7*broad+4.7*smooth(z,.83,.99)+.44*tex_detail)[:,:,None])
            body-=foot[:,:,None]*np.array([14,16,17])
        else:
            body=body*(1-.12*foot[:,:,None])+np.array([111,97,81])*(.12*foot[:,:,None])
        new=a*(1-paint[:,:,None])+body*paint[:,:,None]
        if key!='wheelie':
            sky=smooth(z,.59,.97);vv=41+.045*np.clip(lum-75,-32,60)+25*sky+5*np.sin(y*9+X*1.6)
            glazing=np.stack([vv+1.5,vv+4.2,vv+6.1],2)
            new=new*(1-glass[:,:,None])+glazing*glass[:,:,None]
        out=orm.astype('f')
        out[:,:,1]=out[:,:,1]*(1-paint)+paint*(145+8*broad if key=='wheelie' else 104+4*broad)
        out[:,:,2]=out[:,:,2]*(1-paint)+paint*(2 if key=='wheelie' else 68)
        out[:,:,1]=out[:,:,1]*(1-glass)+glass*72;out[:,:,2]=out[:,:,2]*(1-glass)+glass*41
        for tail,im in [('colour',new),('orm',out),('normal',source_normal*(1-glass[:,:,None]*.89)+np.array([128,128,255])*(glass[:,:,None]*.89))]:
            Image.fromarray(np.uint8(np.clip(im,0,255))).save(p/f'resident-{i}-{tail}.jpg',quality=95,subsampling=0)
