"""Generate packed surface maps for the reference courtyard, using the base scene's asphalt scan."""
import argparse
import math
import random
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import Voronoi

rng = np.random.default_rng(21073)
random.seed(2971)


def field(w, h, cells_x, cells_y):
    src = rng.normal(0, 1, (cells_y, cells_x)).astype("float32")
    return cv2.resize(src, (w, h), interpolation=cv2.INTER_CUBIC)


def save(path, data):
    Image.fromarray(np.clip(data, 0, 255).astype("uint8")).save(path, quality=92)


def worn_surfaces(dest):
    w, h = 1536, 768
    y = np.linspace(1, 0, h)[:, None]
    blot = field(w,h,24,13)*6 + field(w,h,160,75)*3 + rng.normal(0,3,(h,w))
    moisture = np.clip((.28-y+field(w,h,14,6)*.055)*4.8,0,1)
    streaks = np.maximum(field(w,h,130,3)-.8,0)*np.exp(-((y-.87)/.39)**2)*10
    stain = blot-streaks-moisture*44
    wall = np.array([158,151,131])+stain[:,:,None]
    wall[:,:,0] -= moisture*9
    save(dest/'plaster.jpg',wall)
    w,h=2048,512
    y=np.linspace(1,0,h)[:,None]+field(w,h,20,2)*.032
    clast = field(w,h,300,60)*9+rng.normal(0,6,(h,w))+field(w,h,28,6)*6
    rock = np.array([98,83,66])+clast[:,:,None]
    rock -= ((y>.80)*28+((y>.26)&(y<.51))*15)[:,:,None]
    rock += ((y>.59)&(y<.64))[:,:,None]*12
    save(dest/'soil-cut.jpg',rock)
    p=field(1024,1024,8,7)*7+field(1024,1024,90,80)*3+rng.normal(0,4,(1024,1024))
    save(dest/'court.jpg',np.array([140,135,123])+p[:,:,None])


def broken_asphalt(src, dest):
    tile=Image.open(src).convert('RGB')
    w,h=tile.size
    n=2048
    points=rng.uniform(-.12,1.12,(990,2))*n
    cells=Voronoi(points)
    mask=Image.new('L',(n,n),128)
    draw=ImageDraw.Draw(mask)
    def boundary(i,j):
        a,b=sorted((i,j))
        local=random.Random(a*4567+b*31)
        p,q=cells.vertices[[a,b]]
        l=np.linalg.norm(q-p)
        if l<1:return [tuple(p),tuple(q)]
        t=(q-p)/l
        v=np.array([-t[1],t[0]])
        steps=max(2,min(60,round(l/3)))
        line=[tuple(p+(q-p)*k/steps+v*math.sin(math.pi*k/steps)*(2.4*math.sin(k*.53)+local.uniform(-1.9,1.9))) for k in range(steps+1)]
        return line if i==a else line[::-1]
    for region in cells.regions:
        if not region or -1 in region or random.random()>.21:continue
        path=[]
        for i,j in zip(region,region[1:]+region[:1]):path.extend(boundary(i,j))
        draw.polygon(path,fill=random.choice([98,105,109,114,137,141]))
        if random.random()<.47:draw.line(path,fill=98,width=1)
    for edge in cells.ridge_vertices:
        if -1 in edge or random.random()>.13:continue
        path=boundary(*edge);draw.line(path,fill=random.choice([90,98,105,112]),width=1)
    gray=np.asarray(mask.resize((w,h),Image.Resampling.BICUBIC))
    base=np.asarray(tile)
    out=np.empty_like(base)
    for channel in range(3):
        out[:,:,channel]=np.clip((base[:,:,channel].astype('float32')+2)*(gray/128),0,255)
    save(dest/'asphalt.jpg',out)


def notices(dest):
    f=Path('C:/Windows/Fonts')
    font=lambda size: ImageFont.truetype(str(f/'msyh.ttc'),size)
    bold=lambda size: ImageFont.truetype(str(f/'msyhbd.ttc'),size)
    for n,(title,subheads) in enumerate([('社区公告栏',['邻里公约','物业通知','便民服务']),('小区生活园地',['垃圾分类指南','文明养犬','活动预告'])]):
        im=Image.new('RGB',(1050,550),(173,183,155));d=ImageDraw.Draw(im)
        d.rectangle((14,13,1036,106),fill=(63,96,91))
        d.text((47,22),title,fill=(227,220,192),font=bold(58))
        for j,heading in enumerate(subheads):
            x=30+338*j;y=127+random.randint(0,16)
            d.rectangle((x,y,x+307,y+353),fill=[(215,205,177),(197,207,185),(217,199,172)][j])
            d.text((x+19,y+16),heading,font=bold(31),fill=(99,66,51))
            d.line((x+17,y+64,x+287,y+64),fill=(150,126,99),width=3)
            for row,t in enumerate(['共建美好家园','请爱护院内公共设施','保持楼道整洁畅通','活动安排详见本栏','欢迎居民参与']):
                d.text((x+18,y+93+row*43),t,font=font(23),fill=(99,100,84))
            d.ellipse((x+222,y+276,x+270,y+324),outline=(162,107,87),width=3)
        im.save(dest/f'notice-{n}.jpg',quality=95)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    args=parser.parse_args()
    worn_surfaces(args.directory)
    broken_asphalt(args.directory/'base-roads.jpg',args.directory)
    notices(args.directory)
