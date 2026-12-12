"""为 FP-U06 生成可随 GLB 携带的颜色、金属粗糙度和切线法线图。长度单位为米。"""
from pathlib import Path
import math
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

dest=Path(__file__).resolve().parents[1]/'贴图'
rng=np.random.default_rng(606)
def clipped(x):
    return np.clip(x,0,1)
def image(name,arr):
    data=np.clip(np.rint(arr),0,255).astype('uint8')
    cv2.imencode('.png',cv2.cvtColor(data,cv2.COLOR_RGB2BGR),[cv2.IMWRITE_PNG_COMPRESSION,4])[1].tofile(str(dest/(name+'.png')))

def finish(name,base,rough,metal,size,mm,kind):
    w,h=size
    def noise(length,vertical=None):
        freq=max(3,int(w*mm/length))
        fy=max(3,int(h*mm/(vertical or length)))
        grain=rng.standard_normal((fy,freq),dtype='f')
        return cv2.resize(grain,(w,h),interpolation=cv2.INTER_CUBIC)
    macro=noise(130)
    cloud=noise(32)
    chips=noise(6)
    tiny=noise(1.4)
    grain=rng.standard_normal((h,w),dtype='f')
    powder=noise(2.3,56)
    # Ground splash is confined to the sill. Only the lower band of the panel maps uses this gradient.
    lower=clipped((np.arange(h,dtype='f')[:,None]/h-.46)*2.15+macro*.08)
    is_body=kind=='body'
    dirty=kind in ('arch','tread','frame','tyre')
    dirt_load=lower if is_body else (1 if dirty else .28)
    fluid=clipped((powder*.72+cloud*.18+macro*.12+tiny*.14-1.02)*.9)
    patina=(.48*macro+.46*cloud+.58*chips+.42*tiny+.31*grain)
    patches=clipped(.40+.15*macro+.18*cloud+.09*chips+.08*grain)
    # Fine particles accumulate in clusters with a few wider stone marks and a narrow pale rim.
    flecks=np.zeros((h,w),np.float32)
    scuffs=np.zeros_like(flecks)
    count=int(w*h*mm**2*(.009 if dirty else .0025))
    for j in range(count):
        x,y=rng.integers([0,0],[w,h])
        radius=max(1,int(rng.exponential(.52 if dirty else .36)/mm))
        if rng.random()<.019:radius+=round(rng.uniform(.7,1.85)/mm)
        cv2.circle(flecks,(x,y),radius,float(rng.uniform(.19,.93)),-1)
    for j in range(int(w*h*mm**2*(.00044 if dirty else .00013))):
        x,y=rng.integers([0,0],[w,h])
        angle=rng.normal(-.13,.52)
        length=min(48,rng.exponential(7.8)+1)/mm
        cv2.line(scuffs,(x,y),(x+round(math.cos(angle)*length),y+round(math.sin(angle)*length)),float(rng.uniform(.13,1)),1)
    scuffs*=clipped(.75+grain*.28+cloud*.18)
    flecks*=clipped(.72+cloud*.32+grain*.17)
    wear=clipped(flecks*.83+scuffs)
    wear*=clipped(.32+.70*dirt_load) if is_body else 1.0
    dust=clipped(.15*patches*dirt_load+fluid*.034+flecks*.68*(.09+.91*dirt_load))
    if kind=='tread':dust=clipped(dust*1.55+.07*chips)
    if kind=='tyre':dust*=.60
    if kind=='metal':dust*=.37
    if kind=='skin':dust*=.52
    if kind=='body':dust*=.48
    grain_strength={'metal':4.1,'body':2.45,'skin':2.8,'arch':4.9,'frame':4,'tread':4.8,'tyre':3.5}[kind]
    albedo=np.asarray(base,dtype='f')+(patina*grain_strength+grain*1.8-fluid*5.0)[:,:,None]
    albedo+=(np.array((122,107,89),dtype='f')-albedo)*dust[:,:,None]
    scratch_color=(111,108,99) if kind in ('tyre','tread') else (145,136,122)
    albedo+=(np.asarray(scratch_color,dtype='f')-albedo)*wear[:,:,None]*.95
    if kind in ('body','frame','arch','skin'):
        pit=clipped((-grain-.6)*.33)*flecks
        albedo*=1-pit[:,:,None]*.82
    image(name+'_底色',albedo)
    r=clipped(rough+macro*.009+cloud*.013+chips*.018+grain*.025+fluid*.054+wear*.13+dust*.22)
    m=clipped(metal*(1-dust*.88)+wear*(.32 if kind not in ('tread','tyre') else 0))
    # glTF packed metallic/roughness: G roughness, B metallic, R reserved for occlusion.
    image(name+'_粗糙度金属度',255*np.stack((np.ones_like(r),r,m),axis=2))
    amp={'body':.010,'skin':.013,'arch':.036,'frame':.028,'metal':.009,'tread':.046,'tyre':.029}[kind]
    height=amp*(grain*.57+tiny*.68+chips*.6+cloud*1.7+macro*3.0+fluid*.52-wear*5.-flecks*1.5)
    if kind=='metal':height+=noise(28,1.1)*.004
    dy,dx=np.gradient(height,mm)
    normals=np.stack((-dx,dy,np.ones_like(dx)),axis=2)
    normals/=np.linalg.norm(normals,axis=2,keepdims=True)
    image(name+'_法线',127.5*(normals+1))
    print(name,flush=True)

import runpy
runpy.run_path(str(Path(__file__).with_name('面漆纹理.py')))
finish('设备黑镍',(44,45,47),.365,.63,(1024,1024),.52,'skin')
finish('防撞管钢',(56,55,54),.365,.74,(1024,1024),.65,'frame')
finish('耐磨轮眉',(52,52,53),.56,.27,(1536,768),.66,'arch')
finish('底盘黑钢',(35,35,35),.51,.59,(1024,1024),.83,'frame')
finish('铸铁壳',(68,69,68),.45,.67,(1024,1024),.54,'frame')
finish('磨砂合金',(135,133,128),.33,.89,(1024,1024),.43,'metal')
finish('轮圈铸钢',(57,56,54),.41,.76,(768,768),.53,'metal')
finish('硫化胎侧',(34,33,32),.79,0,(1024,1024),.62,'tyre')
finish('越野胎块',(39,38,36),.76,0,(1024,1024),.52,'tread')




runpy.run_path(str(Path(__file__).with_name('前桥材质纹理.py')))
