from pathlib import Path
import numpy as np, json,struct
path=Path(__file__).resolve().parents[2]/'厨房火灾'/'南巷厨房_1994_门廊精修.glb'
f=path.read_bytes()
ln=struct.unpack_from('<I',f,12)[0]
j=json.loads(f[20:20+ln])
data=bytearray(f[28+ln:])
clip={'name':'油锅起火 | 12s Loop','samplers':[],'channels':[]}
def read(idx):
    a=j['accessors'][idx];v=j['bufferViews'][a['bufferView']]
    off=v.get('byteOffset',0)+a.get('byteOffset',0)
    n={'VEC3':3,'VEC4':4,'SCALAR':1}[a['type']]
    return np.frombuffer(data,dtype='<f',offset=off,count=a['count']*n)
inputs=set();diff=0
for a in j['animations']:
    for ch in a['channels']:
        s=a['samplers'][ch['sampler']]
        inputs.add(s['input'])
        y=read(s['output']).reshape((j['accessors'][s['input']]['count'],-1))
        assert np.isfinite(y).all()
        diff=max(diff,float(abs(y[0]-y[-1]).max()))
        y[-1]=y[0]
        ch['sampler']=len(clip['samplers'])
        clip['samplers'].append(s);clip['channels'].append(ch)
for i in inputs:
    x=read(i); n=len(x)
    assert n==289
    x[:]=np.arange(n)/24
    j['accessors'][i].update(min=[0.0],max=[12.0])
j['animations']=[clip]
assert all('bufferView' in im for im in j['images'])
raw=json.dumps(j,ensure_ascii=False,separators=(',',':')).encode()
raw+=b' '*(-len(raw)%4)
tmp=path.with_suffix('.tmp')
tmp.write_bytes(struct.pack('<4s4I',b'glTF',2,len(raw)+len(data)+28,len(raw),0x4e4f534a)+raw+struct.pack('<II',len(data),0x004e4942)+data)
tmp.replace(path)
print('Loop count',len(clip['channels']),'seam max before snapping',diff)
