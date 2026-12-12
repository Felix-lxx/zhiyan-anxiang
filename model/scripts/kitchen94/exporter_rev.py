from pathlib import Path
def edit(n):return Path(n+'.py').read_text(encoding='utf-8-sig')
def save(n,s):Path(n+'.py').write_text(s,encoding='utf8')
s=edit('finish')
s=s.replace('    # all objects','''    S.camera=main
    for material in D.materials:
        if not material.node_tree:continue
        nodes=material.node_tree.nodes
        p=nodes.get('Principled BSDF')
        if not p:continue
        link=p.inputs['Base Color'].links
        for nod in nodes:nod.select=False
        active=link[0].from_node if link and link[0].from_node.type=='TEX_IMAGE' else p
        active.select=True
        nodes.active=active
    # all objects''').replace('v.overlay.show_overlays=False','v.overlay.show_overlays=False;v.overlay.show_extras=False;v.overlay.show_relationship_lines=False')
s=s.replace('03 餐区。','03 餐区、04 绑带、05 灶墙、06 调料、07 水壶和饭锅、08 餐桌、09 绿萝、10 钢窗、11 柜脚与布巾、12 菜袋、13 六月挂历。')
s=s.replace('    faux.hide_viewport=False','''    # Re-route native film and leaf shaders to glTF-compatible core materials on export only
    for k in ['绿萝叶'+str(i) for i in range(6)]+['半透聚乙烯','内折','封口边']:
        mt=mats[k];nt=mt.node_tree;p=nt.nodes.get('Principled BSDF')
        nt.links.new(p.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])
        if not k.startswith('绿萝'):
            p.inputs['Alpha'].default_value=mt.diffuse_color[3]
            mt.surface_render_method='BLENDED'
    faux.hide_viewport=False''')
save('finish',s)
save('audit',edit('audit').replace("len(report['cameras'])==4","len(report['cameras'])==13").replace('s.frame_end=288','s.frame_end=289').replace("'椅背结.png'","'椅背结.png','柜脚毛巾.png','菜袋.png','挂历.png'"))
save('render',edit('render').replace("frame('起火全景','01',1440,17,1)","frame('起火全景','01',1488,22,1)\n    frame('锅灶近景','02',1088,18,76)").replace("frame('日常全景','01',1104,11,1)","""frame('日常全景','01',1280,18,1)
    for i,n in enumerate(['灶墙无烟','调料特写','壶与饭锅','餐桌器物','绿萝','窗边','柜脚毛巾','菜袋','挂历'],5):
        frame(n,'%02d'%i,1056,22 if i!=12 else 48,1)""").replace("sequence/G%04d","sequence/loop%04d"))
