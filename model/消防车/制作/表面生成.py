from pathlib import Path
from PIL import Image
import numpy as np
out=Path(__file__).resolve().parents[1]/'贴图'
rng=np.random.default_rng(4242)
for kind,n,base,variation,strength in [('烤漆',2048,62,5,.043),('拉丝',2048,79,11,.09),('胎胶',2048,178,12,.12),('铸件',1024,142,14,.17),('踏板',1024,90,8,.42),('透镜',1024,32,4,.13)]:
 def noise(size,size2=None):
  return np.asarray(Image.fromarray(rng.normal(size=(size,size2 or size)).astype('f')).resize((n,n),Image.Resampling.BICUBIC))
 a=noise(n)*.25+noise(n//4)*.52+noise(n//12)*.2
 if kind=='拉丝': a=noise(n,14)*.8+noise(n,120)*.3
 if kind in ('踏板','透镜'):
  y,x=np.mgrid[0:n,0:n].astype('f')
  if kind=='踏板':
   u=(x+y)%64-32;v=(x-y)%64-32
   a+=8*np.clip(1-(u/7)**2-(v/25)**2,0,1)+8*np.clip(1-((x+y+32)%64-32)**2/625-((x-y+32)%64-32)**2/49,0,1)
  else:a=a*.16+np.cos(x*np.pi/8)*3+np.cos(y*np.pi/12)
 Image.fromarray(np.clip(base+variation*(noise(30)*.55+a*.65),0,255).astype('uint8')).save(out/(kind+'粗糙度.png'))
 dy,dx=np.gradient(a)
 v=np.stack((-dx*strength,-dy*strength,np.ones_like(dx)),axis=2)
 v/=np.linalg.norm(v,axis=2,keepdims=True)
 Image.fromarray(np.clip(127.5+127.5*v,0,255).astype('uint8')).save(out/(kind+'法线.png'))
