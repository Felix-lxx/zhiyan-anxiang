# 实时模式下的底盘环境遮蔽随根节点移动，只作用于棚面，车辆和 Cycles 不使用此贴图。
from pathlib import Path
import cv2,numpy as np
x=np.linspace(-2,10,2048,dtype='f')[None,:];y=np.linspace(-3,3,1024,dtype='f')[:,None]
def g(cx,cy,rx,ry,p=2):return np.exp(-np.abs((x-cx)/rx)**p-np.abs((y-cy)/ry)**2)
mask=(1-.61*g(4,0,4.01,1.255,6))*(1-.545*g(4,0,3.725,.947,8))*(1-.19*g(4,0,4.19,1.57,4))
for xx in (1.41,3.01,5.405,6.625):
 for s in [-1,1]:
  for yy in ([1.063,.73] if xx>5 else [1.063]):
   mask*=(1-.72*g(xx,s*yy,.344,.228))*(1-.961*g(xx,s*yy,.183,.166,4))
pth=Path(__file__).resolve().parent.parent/'贴图'/'精细表面'/'棚面环境遮蔽.png'
pth.write_bytes(cv2.imencode('.png',np.rint(255*mask).astype('uint8'))[1].tobytes())
