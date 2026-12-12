"""制作本车使用的丝印和有尺度的表面纹理。"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math, random
import numpy as np

dest=Path(__file__).resolve().parents[1]/'贴图'
dest.mkdir(exist_ok=True)
fonts=Path('C:/Windows/Fonts')
def font(name,size):
    return ImageFont.truetype(str(fonts/name),size)
def sheet(w,h):
    return Image.new('RGBA',(w,h))
ink=(235,235,222,255)
silver=(187,194,191,255)
def lettering(d,xy,words,size,face='bahnschrift.ttf',fill=ink):
    d.text(xy,words,font=font(face,size),fill=fill,anchor='lt')
def save(im,name):
    im.save(dest/(name+'.png'),optimize=True)

im=sheet(1850,286); d=ImageDraw.Draw(im)
lettering(d,(12,24),'FIRE INSPECTION',164,'ARIALNB.TTF')
lettering(d,(22,211),'U N M A N N E D   P A T R O L   V E H I C L E',42,'bahnschrift.ttf',silver)
d.rectangle((1228,19,1237,254),fill=ink)
lettering(d,(1281,17),'消防巡检',112,'msyhbd.ttc')
lettering(d,(1288,178),'无人巡检车',66,'msyh.ttc',ink)
save(im,'车侧中英文字标')
im=sheet(900,232);d=ImageDraw.Draw(im)
lettering(d,(179,50),'FP-U06',145,'ARIALNB.TTF')


save(im,'车组编号')
im=sheet(690,275);d=ImageDraw.Draw(im)
d.rounded_rectangle((6,6,683,268),radius=8,fill=(157,164,159,255),outline=(75,79,75,255),width=6)
d.rectangle((21,25,669,93),fill=(46,52,54,255))
lettering(d,(38,36),'FPU  /  ELECTRICAL SYSTEM',44,'ARIALNB.TTF')
for y,t in [(107,'MODEL   FP-U06     /    DC PLATFORM'),(158,'SERIAL   FP06-2408     IP 65')]:
    lettering(d,(41,y),t,30,'bahnschrift.ttf',(30,34,34,255))
for i in range(98):
    if (i*37)%11<7: d.rectangle((40+i*6,211,42+i*6,242),fill=(36,39,37,255))
save(im,'电气检修铭牌')
im=sheet(2048,2048)
# Characters follow the wheel mould, centred at the twelve and six o'clock positions.
def arc_text(text,center_angle,radius,bottom=False,size=83):
    face=font('ARIALNB.TTF',size)
    widths=[face.getlength(c)+6 for c in text]
    sign=-1 if bottom else 1
    phi=center_angle-sign*sum(widths)/radius/2
    for c,w in zip(text,widths):
        angle=phi+sign*w/(2*radius);phi+=sign*w/radius
        a=Image.new('RGBA',(152,152));dr=ImageDraw.Draw(a)
        dr.text((76,76),c,font=face,fill=(128,122,115,218),anchor='mm',stroke_width=1,stroke_fill=(77,75,69,220))
        a=a.rotate(-math.degrees(angle)+(180 if bottom else 0),resample=Image.Resampling.BICUBIC)
        px=1024+math.sin(angle)*radius;py=1024-math.cos(angle)*radius
        im.alpha_composite(a,(int(px-76),int(py-76)))
arc_text('BFGoodrich',0,839,False,109)
arc_text('ALL TERRAIN   T/A   •   KO2',math.pi,838,True,65)
save(im,'轮胎硫化侧壁字')
