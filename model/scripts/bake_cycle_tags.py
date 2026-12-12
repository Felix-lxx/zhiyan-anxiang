"""Small, fictional local registration tags for the parked scooters."""
from pathlib import Path
import tempfile,random
from PIL import Image, ImageFont, ImageDraw
import numpy as np
base=Path(tempfile.gettempdir())/'zhiyan-aged-surfaces'
rng=random.Random(651923)
im=Image.new('RGB',(1024,864))
d=ImageDraw.Draw(im)
a=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',23)
b=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',63)
for i in range(24):
    x=256*(i%4);y=144*(i//4)
    rgb=rng.choice([(186,184,150),(193,179,124),(168,179,155),(171,174,162)])
    ink=(45,59,54)
    d.rectangle((x,y,x+255,y+143),fill=rgb)
    d.rounded_rectangle((x+8,y+8,x+247,y+135),radius=12,width=4,outline=ink)
    d.text((x+128,y+36),'电 动 车',anchor='mm',font=a,fill=ink)
    d.text((x+128,y+89),rng.choice('EGHMPB')+str(rng.randrange(1000,10000)),anchor='mm',font=b,fill=ink)
R=np.random.default_rng(718)
out=np.asarray(im).astype('f')+R.normal(0,8,(864,1024,1))-R.uniform(0,1,(864,1024,1))**18*46
Image.fromarray(np.clip(out,0,255).astype('uint8')).save(base/'court-cycle-tags.jpg',quality=94)
