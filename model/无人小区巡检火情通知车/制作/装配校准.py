"""保留车轮转向架和底盘基准，将前防撞架收至轮眉内侧。"""
def align_hoops():
    for o in list(front.objects):
        if '辅助灯 ｜' in o.name:
            s=-1 if o.name.startswith('左') else 1
            # The housing, lens, bracket and cable remain at symmetric centres.
            for v in o.data.vertices:
                p=v.co+origins[o]
                p.y-=s*.119
                p.x=-1.755+(p.x+1.769)*.895
                p.y=s*.541+(p.y-s*.498)*.864
                p.z=.613+(p.z-.590)*.864
                p.z+=.044
                v.co=p-origins[o]
        elif any(name in o.name for name in ('前防撞杠 ｜','前杠 ｜','护杠 ｜','前拖耳 ｜','前绞盘 ｜','绞盘带 ｜','下进气窗 ｜')):
            if '弓形卸扣' in o.name:
                o.data.materials.append(steel)
                for f in o.data.polygons:
                    if (f.center+origins[o]).z<.308:f.material_index=len(o.data.materials)-1
            for v in o.data.vertices:
                p=v.co+origins[o]
                if '防撞杠' in o.name:
                    p.y*=.859
                elif '前拖耳' in o.name:
                    p.y-=math.copysign(.110,p.y)
                elif '前杠 ｜' in o.name or '护杠' in o.name:
                    p.y-=math.copysign(.068,p.y)
                else:p.y*=.922
                if "绞盘带" in o.name or "前绞盘" in o.name:p.y=-p.y
                p.z+=.043+.044*min(1,max(0,(.72-p.z)/.257))
                v.co=p-origins[o]
        else:continue
        if "绞盘带" in o.name or "前绞盘" in o.name:
            o.data.flip_normals()
        o.data.update()
        center=sum((v.co for v in o.data.vertices),V((0,0,0)))/len(o.data.vertices)
        for v in o.data.vertices:v.co-=center
        origins[o]+=center
        o.location+=center
        o.data.update()
    for mat,level,rough in [(red,.48,.188),(graph,.17,.266),(deck,.21,.246),(ruby,.36,.211)]:
        sh=mat.node_tree.nodes.get('Principled BSDF')
        sh.inputs['Coat Weight'].default_value=level
        sh.inputs['Coat Roughness'].default_value=rough
        sh.inputs['Coat IOR'].default_value=1.51
align_hoops()


for label,cw,cr in [('护杠 · 经磨耗的发黑钢',.30,.237),('轮盘 · 石墨金属',.23,.25),('喷丸不锈钢',.08,.37)]:
    sh=bpy.data.materials[label].node_tree.nodes.get('Principled BSDF')
    sh.inputs['Coat Weight'].default_value=cw
    sh.inputs['Coat Roughness'].default_value=cr

def nose_form():
    # Keep highlights unbroken from the grille crown into the upper light seal.
    for ob in list(front.objects)+list(hull.objects):
        if not any(key in ob.name for key in ('前灯 ｜','前翼板 ｜','前脸 ｜','中网 ｜','前格栅 ｜','机盖头缘 ｜','灯座 ｜')):continue
        for v in ob.data.vertices:
            p=v.co+origins[ob]
            slope=max(0,min(1,(-p.x-1.405)/.205))
            fac=min(1,max(0,(p.z-.750)/.157))
            if '前灯 ｜' in ob.name or '前翼板 ｜' in ob.name:
                v.co.z+=slope*(.020+(.96-p.z)*.162)*min(1,max(0,(p.z-.75)/.113))
                v.co.z+=max(0,min(1,(-p.x-1.278)/.295))*(.025+.026*max(0,abs(p.y)-.37))

            else:v.co.z+=slope*.029*fac
        ob.data.update()
    for ob in sc.objects:
        if ob.type!='MESH' or not any(n in ob.name for n in ('前悬 ｜','前下护板','前拖耳 ｜','前杠 ｜','护杠 ｜','前防撞杠')):continue
        for slot in ob.material_slots:
            if slot.material==steel and '前悬' not in ob.name:slot.material=iron
nose_form()

# Carry the new front rise through the centre bonnet, grilles, perimeter seal, latches and their screw heads.
for obj in hull.objects:
    if obj.type!='MESH' or '前翼板 ｜' in obj.name:continue
    for vert in obj.data.vertices:
        p=vert.co+origins[obj]
        if p.x<-1.278 and p.z>1.007 and abs(p.y)<.706:
            vert.co.z+=.025*min(1,(-p.x-1.278)/.295)
    obj.data.update()
