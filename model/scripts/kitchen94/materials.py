# Surface maps for the kitchen mesh, run once with system Python
from pathlib import Path
import os, numpy as np, cv2
from PIL import Image,ImageFont,ImageDraw
os.chdir(Path(__file__).parent/'tex')
rng=np.random.default_rng(1994)
def put(name,c):
    Image.fromarray(np.clip(c,0,255).astype('uint8')).save(name+'.jpg',quality=94)
def noise(a,b=None):
    return cv2.resize(rng.normal(size=(b or a,a)).astype('f'),(W,H),interpolation=cv2.INTER_CUBIC)
def sat(a): return a.clip(0,1)
def normals(name,d,k):
    y,x=np.gradient(d)
    v=np.stack([-x*k,y*k,np.ones_like(d)],2)
    put(name+'n',127.5+127.5*v/np.linalg.norm(v,axis=2,keepdims=True))
for src,name,k in [('9507f.png','lime',.052),('0b930.png','timber',.035),('7d7e0.png','porcelain',.026),('c88d9.png','terracotta',.037)]:
    d=cv2.imread(src,0).astype('f')
    normals(name,cv2.GaussianBlur(d,(5,5),1),k)
H=W=1024
y,x=np.mgrid[0:H,0:W].astype('f')/W
edge=np.minimum.reduce([x,y,1-x,1-y])
f=noise(12)*.38+noise(52)*.29+noise(136)*.23+noise(450)*.22+noise(1024)*.19
for i in range(5):
    grime=sat(f+.13*noise(80,6)+.26*noise(9)+1.15*np.exp(-edge*35)+1.22*np.exp(-y[::-1]*9)-.54)
    chips=sat((grime+noise(350)*.21+noise(1024)*.21+np.exp(-edge*80)*.38-1.24)*5)
    age=grime**2*.38+chips*.52
    age+=(sat(noise(90,9)-.6)*sat(noise(13))*.095)
    put('cream'+str(i),np.array([225,208,173])+((noise(10)*4+f*7+noise(W)*3)[:,:,None])-age[:,:,None]*[134,152,140])
    if i==0:normals('cream',f-.9*chips,.5)
for key,col,strength in [('steel',[185,180,169],1),('iron',[53,49,46],.5),('zinc',[142,130,113],1.3),('cotton',[218,189,153],.3)]:
    d=f*13+noise(21,990)*5+noise(1024)*5+noise(8)*7
    rust=sat(f*.7+noise(6)*.27+noise(42)*.32-.83)*strength
    put(key,col+d[:,:,None]-rust[:,:,None]*[92,116,105])
    normals(key,d,.016)
# Uneven deposits above the hob. Used as a transparent material layer.
for name in ['film','singe']:
    mask=sat(1.2-((x-.5-.035*f)**2*5+(y-.38)**2*2))
    g=(.22+noise(11)*.16+noise(61)*.1+f*.26+noise(520,6)*.07+noise(W)*.1)
    if name=='singe': g+=.7-y*.56
    a=sat(mask*g)*sat(np.minimum(edge*12,1))
    Image.fromarray((np.dstack((a*0+.18,a*0+.09,a*0+.042,a*.91))*255).astype('uint8')).save(name+'.png')
# Portable opacity card for soot in GLB
a=sat(1-4*((x-.5)**2+(y-.5)**2))**1.6*sat(.65+f*.26+noise(9)*.18)
Image.fromarray((np.dstack((a*0+.135,a*0+.122,a*0+.111,a*.58))*255).astype('uint8')).save('cloud.png')
# narrow woven towels and cane
put('towel',np.array([226,212,182])+f[:,:,None]*11+noise(630,6)[:,:,None]*6-((np.cos(x*10*np.pi)>.87)*.42+(np.cos(y*22*np.pi)>.96)*.6+((abs(y-.1)<.028)|(abs(y-.9)<.028))*.43)[:,:,None]*[36,121,104])
put('reed',np.array([159,107,62])+(noise(12,240)*16+f*14)[:,:,None])
# Selected registered lettering decals
for t in ['福','酱油','陈醋','老酒','花生油','茶','味精','春','上海','开  关','熊猫牌']:
    im=Image.new('RGB',(512,512),'#a22612' if len(t)==1 else '#d7ad65')
    dd=ImageDraw.Draw(im)
    for i in (15,24):dd.rectangle((i,i,511-i,511-i),outline='#ebbc62' if len(t)==1 else '#8f2814',width=4)
    dd.text((256,249),t,font=ImageFont.truetype('C:/Windows/Fonts/simkai.ttf',int(430/len(t))),fill='#180e08' if len(t)==1 else '#7d160e',anchor='mm',stroke_width=4)
    im.save(t+'.png')
