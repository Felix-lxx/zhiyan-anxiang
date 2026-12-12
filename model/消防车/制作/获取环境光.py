import urllib.request,hashlib,pathlib,time,concurrent.futures
p=pathlib.Path(__file__).resolve().parents[1]/'贴图'/'工业库房.hdr'
url='https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/2k/empty_warehouse_01_2k.hdr'
size=6581920
def get(pos):
 end=min(pos+196608,size)-1
 v0=b''
 for a in range(10):
  if len(v0)==end-pos+1:return v0
  try:
   req=urllib.request.Request(url+f'?part={pos}&try={a}',headers={'Range':f'bytes={pos+len(v0)}-{end}','User-Agent':'Blender Firetruck scene asset downloader'})
   with urllib.request.urlopen(req,timeout=20) as src:
    try:v=src.read()
    except Exception as e:v=getattr(e,'partial',b'')
    if src.status==206 and src.headers.get('Content-Range','').startswith('bytes '+str(pos+len(v0))+'-'):
     v0+=v
     if len(v0)==end-pos+1:return v0
     continue
    if src.status==206 and len(v)==end-pos+1:return v
    if len(v)==size:return v[pos:end+1]
    print(src.status,src.headers.get('Content-Range'),len(v),flush=True)
  except Exception as e:print(str(e),flush=True)
 raise Exception(pos)
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
 data=b''.join(pool.map(get,range(0,size,196608)))
assert hashlib.md5(data).hexdigest()=='bc3fa539601289d2a176b5e8d3be1740'
p.write_bytes(data);print(len(data))
