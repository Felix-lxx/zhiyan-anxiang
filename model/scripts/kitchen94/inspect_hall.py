import bpy as b
D=b.data
for a in D.objects:
 if a.parent and a.parent.name in ['入口','窗墙'] and (a.location.x<-.44 or a.parent.name=='入口') and (a.location.y>0.12 or a.location.z>=2 or a.type=='EMPTY' or a.name.startswith(('门','窗','分隔','压花','过道'))):
    print(a.name,a.parent.name,*[tuple(round(x,3) for x in u) for u in (a.location,a.dimensions)],len(a.children))
print([a.name for a in D.collections])
print([a.name for a in D.workspaces])
print([a.name for a in D.objects if a.type=='LIGHT'])
print('lights, eevee', [a.identifier for a in b.context.scene.eevee.bl_rna.properties if any(k in a.identifier for k in ['sample','volume','shadow','taa'])])
print('WORKSPACE', [(p.identifier,p.is_readonly) for p in b.context.workspace.bl_rna.properties if 'scene' in p.identifier])
print('mats',[(n.name,[(t.name,t.inputs[0].default_value) for t in n.node_tree.nodes if t.type=='MATH' and t.operation=='FRACT']) for n in D.materials if n.name.startswith(('火焰体积','油烟0'))])
