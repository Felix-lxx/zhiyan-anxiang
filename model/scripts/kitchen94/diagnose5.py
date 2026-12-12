import bpy as b
from collections import Counter
d=b.data;s=b.context.scene
print('workspaces',[(w.name,len(w.screens)) for w in d.workspaces])
print('eevee',s.eevee.taa_samples,s.eevee.use_taa_reprojection)
print([t.identifier for t in d.materials['玻璃'].bl_rna.properties if any(q in t.identifier for q in ['alpha','shadow','surface','transp','render','refraction','cull'])])
for m in d.materials:
    if not m.node_tree:continue
    p=m.node_tree.nodes.get('Principled BSDF')
    if not p:continue
    a=p.inputs['Alpha'];t=p.inputs['Transmission Weight']
    tr=[n.name for n in m.node_tree.nodes if n.type in ['BSDF_TRANSPARENT','MIX_SHADER']]
    if a.is_linked or a.default_value<1 or tr or t.default_value>0:
        ob=[o.name.split('.')[0] for o in s.objects if o.type=='MESH' and o.active_material==m]
        print(m.name,'num',len(ob),m.surface_render_method,'alpha',round(a.default_value,3),'link',a.is_linked,'trans',round(t.default_value,3),'nodes',tr,'overlap',m.use_transparency_overlap, Counter(ob).most_common(4))
for a in d.objects:
    if a.type=='CAMERA' or (a.type=='EMPTY' and a.name.startswith(('碗','餐边','条柜','玻璃','餐桌','饭桌','茶柜','杯','壁橱','餐椅'))):
        print(a.name,[round(i,3) for i in a.matrix_world.translation])
