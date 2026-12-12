from pathlib import Path
import numpy as np, json, struct
folder=Path(__file__).resolve().parents[2]/'厨房火灾'
scene=folder/'南巷厨房_1994_门廊精修.glb'
raw=scene.read_bytes()
mag,ver,size,ln=struct.unpack_from('<4sIII',raw)
assert mag==b'glTF' and ver==2 and size==len(raw)
j=json.loads(raw[20:20+ln]);buf=memoryview(raw)[28+ln:]
def read(i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']]
    assert a['componentType']==5126
    st=a.get('byteOffset',0)+v.get('byteOffset',0)
    n=dict(VEC3=3,VEC4=4,SCALAR=1)[a['type']]
    return np.frombuffer(buf,dtype='<f',offset=st,count=n*a['count'])
assert len(j['animations'])==1
loop=j['animations'][0]
diff=0;length=0;events={}
for ch in loop['channels']:
    samp=loop['samplers'][ch['sampler']]
    t=read(samp['input'])
    y=read(samp['output']).reshape(len(t),-1)
    assert abs(t[-1]-12)<.00001 and t[0]==0 and len(t)==289 and np.isfinite(y).all() and (np.diff(t)>0).all()
    diff=max(diff,float(abs(y[0]-y[-1]).max()))
    length+=int(np.ptp(y,axis=0).max()>1e-5)
    label=j['nodes'][ch['target']['node']]['name'].split('.')[0]
    events[label]=events.get(label,0)+1
assert diff==0 and length>70
assert all('bufferView' in im and 'uri' not in im for im in j['images'])
assert sum(a.get('name','').startswith('墙面砖 ') for a in j['nodes'])==253
assert all(any(a.get('name','')==o for a in j['nodes']) for o in ['菜袋','漏勺','锅铲','汤勺','小汤匙','宽铲','挂钩'])
print('GLB payload, embedded images, duration, samples, animated channels, max endpoint delta:',size,len(j['images']),12,len(t),length,diff,events)
print('material count',len(j['materials']))
for a in j['materials']:
    if a['name'] in ['绿萝叶0','黄釉旧砖','半透聚乙烯','老玻璃','火舌','cloud']:
        print(a['name'],a.get('alphaMode','OPAQUE'),a.get('pbrMetallicRoughness'))
for file in folder.glob('audit*.json'):
    d=json.loads(file.read_text('utf8'))
    print(file.name, {k:len(v) if type(v) is list else v for k,v in d.items() if k in ['uvMissing','triangles','meshes','images','unpacked','nonmanifold','inverted','cameras','degenerate']})
