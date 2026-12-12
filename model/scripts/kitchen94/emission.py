import numpy as np
from PIL import Image
from pathlib import Path
t,s=np.mgrid[1:0:512j,0:1:256j]
n=.5*np.sin(41*s+5*t)+.22*np.sin(88*s-t*19)+.2*np.cos(45*t+92*s)+.08*np.sin(s*145+t*23)
v=np.clip((.98-t+n*.19)**2,0,1)
a=(.038+.37*v+.324*n+.095*np.sin(s*27+t*7))*np.clip((1-t)*6,0,1)
Image.fromarray((np.stack([1.-.19*t,.325+.519*v,.0008+.06*v*v,a],axis=-1).clip(0,1)*255).astype('uint8')).save(Path(__file__).parent/'tex/fire.png')
