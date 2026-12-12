exec((__import__('pathlib').Path(__file__).parent/'机位.py').read_text(encoding='utf-8-sig'))
setup(True)
print([(o.name,o.hide_render,o.data.use_shadow) for o in lights],flush=True)
roof('实验/基准单采样',1);roof('实验/基准静止',24)
locker('实验/开舱原版',12)
for o in lights:o.data.use_shadow=False
roof('实验/去软影',1)
for o in lights:o.data.use_shadow=True
for m in [bpy.data.materials[k] for k in ('消防红','菱板','框','铝','钢','帘片铝')]:
 n=m.node_tree.nodes
 for p in list(n):
  if p.type=='NORMAL_MAP':p.inputs['Strength'].default_value=0
 bs=n.get('Principled BSDF')
 for l in list(bs.inputs['Roughness'].links):m.node_tree.links.remove(l)
roof('实验/去表面变化',1)
