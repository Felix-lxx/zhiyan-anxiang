import numpy as np,cv2
from pathlib import Path
d=Path('../../../images/厨房火灾/终版验收/门廊精修')
def read(n):
    return cv2.imdecode(np.frombuffer((d/(n+'.png')).read_bytes(),np.uint8),1)
for prefix in ('EEVEE检查','火焰衔接'):
    if not (d/(prefix+'289.png')).exists():continue
    a=read(prefix+'001')
    b=read(prefix+'289')
    diff=cv2.absdiff(a,b)
    print(prefix,a.shape,'seam max',diff.max(),'mean',diff.mean(),'different',np.count_nonzero(diff))
    if prefix.startswith('EE'):
        f=cv2.absdiff(a,read(prefix+'118'))
        print('flame',f[295:470,310:528].max(),'smoke',f[104:258,255:485].max(),'frame change',f.mean())
