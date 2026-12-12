exec((__import__('pathlib').Path(__file__).parent/'机位.py').read_text(encoding='utf-8-sig'))
exec((D/'预览光.py').read_text(encoding='utf-8-sig'))
print([(k,getattr(lights[0].data,k)) for k in dir(lights[0].data) if 'shadow' in k or 'diffuse' in k],flush=True)
studio(sc,lights)
lights=[o for o in sc.objects if o.type=='LIGHT']
setup(True)
roof('实验/分光首帧',1)
roof('实验/分光静止',20)
locker('实验/分光舱室',12)
for o in lights:
 if '投影' in o.name:o.data.use_shadow=False
roof('实验/分光无影',1)
