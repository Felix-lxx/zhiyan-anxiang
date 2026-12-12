from pathlib import Path
exec(Path(__file__).with_name('denoise5.py').read_text('utf-8-sig'))
M=[D.materials[c] for c in ['绿玻璃','白玻璃','黄玻璃','褐玻璃','青玻璃']]
def chk(n):shot(n,(.56,-1.246,1.228),(1.409,-.713,1.005),47,15,1,904)
for m in M:m.use_transparent_shadow=False
chk('testA')
for a in S.objects:
    if a.type=='MESH' and a.active_material in M:a.visible_shadow=False
chk('testB')
for m in M:
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Transmission Weight'].default_value=0
chk('testC')
for m in M:
    m.use_transparency_overlap=False
    m.use_backface_culling=True
chk('testD')
for m in M:
    p=m.node_tree.nodes.get('Principled BSDF')
    for k in ['Normal','Roughness']:
        for l in list(p.inputs[k].links):m.node_tree.links.remove(l)
chk('testE')
