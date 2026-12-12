"""Rebuild aged, bare courtyard walls with occasional chipped coping."""
import math
import random
import bpy

from courtyard_mesh import Batch, mat

plaster='院墙 · 风化抹灰和露砖'
coping='院墙 · 旧水泥压顶'
broken='院墙 · 破口砖芯'
wood='藤本木茎'
leaves=['藤叶 · 墨绿','藤叶 · 橄榄','藤叶 · 叶背','藤叶 · 浅梢','藤叶 · 黄绿']

def build_walls(cache, root):
    mat(plaster,'9c927d',.86,0,cache/'final-masonry.jpg',cache/'final-masonry-n.jpg',cache/'final-masonry-r.jpg')
    mat(coping,'867e6b',.89,0,cache/'plaster.jpg')
    mat(broken,'8a634e',.94)
    sc=bpy.context.scene
    old=sorted((o for o in sc.objects if o.name.startswith('分段院墙 ') or o.name=='菜园与停车区之间的旧墙'),key=lambda o:o.name)
    plants=bpy.data.collections['11 菜畦、野花与地被']
    for o in list(sc.objects):
        if o.name.startswith('爬山虎 · '):
            bpy.data.objects.remove(o,do_unlink=True)
    for idx,ob in enumerate(old):
        rng=random.Random(6514+idx*179)
        garden=ob.name.startswith('菜园')
        label=ob.name
        col=ob.users_collection[0]
        if garden:
            x,y=-13.29,-43.89
            length=22.63;h=1.86;count=7;rot=math.pi/2
        else:
            x,y,_=ob.location;rot=ob.rotation_euler.z
            length=max(v.co.x for v in ob.data.vertices)-.15
            h=1.83 if 'x1' in label else 1.65
            count=max(1,round(length/3.65))
        ground=ob.location.z
        bpy.data.objects.remove(ob,do_unlink=True)
        width=length/count; b=Batch()
        notches=0
        damage={'分段院墙 x1 111':3,'分段院墙 y1 282':12}.get(label,-1)
        def build(batch,name,collection):
            result=batch.build(name,collection)
            if result:
                result.parent=root;result.location=(x,y,ground);result.rotation_euler.z=rot
            return result
        def boxsurf(a,c,half,low,high,offset):
            for sign in (-1,1):
                pts=[(a,half*sign,low),(c,half*sign,low),(c,half*sign,high),(a,half*sign,high)]
                if sign==1:pts.reverse()
                b.face(pts,plaster,[((u+offset+8.2*(sign>0))/24,z/2.10) for u,v,z in pts])
            for u,rev in [(a,False),(c,True)]:
                pts=[(u,-half,low),(u,-half,high),(u,half,high),(u,half,low)]
                if rev:pts.reverse()
                b.face(pts,plaster,[((v+offset)/24,z/2.10) for u,v,z in pts])
            b.face([(a,-half,high),(c,-half,high),(c,half,high),(a,half,high)],coping)
        for j in range(count+1):
            u=j*width
            boxsurf(u-.115,u+.115,.153,0,h+.073,rng.uniform(0,21))
            b.box((u,0,h+.105),(.291,.362,.064),coping)
        for j in range(count):
            a=j*width+.115;c=(j+1)*width-.115
            H=h+rng.uniform(-.023,.018)
            span=c-a; offset=rng.uniform(0,24)
            notch=j==damage
            if notch:
                mid=a+span*.57
                profile=[(a,H),(mid-.23,H),(mid-.18,H-.056),(mid-.11,H-.054),(mid-.091,H-.147),(mid+.048,H-.16),(mid+.078,H-.096),(mid+.16,H-.085),(mid+.20,H),(c,H)]
                notches+=1
            else:profile=[(a,H),(c,H)]
            for (u,z),(v,t) in zip(profile,profile[1:]):
                for s in (-1,1):
                    pts=[(u,s*.104,0),(v,s*.104,0),(v,s*.104,t),(u,s*.104,z)]
                    if s==1:pts.reverse()
                    b.face(pts,plaster,[((i+offset+9.77*(s>0))/24,k/2.10) for i,_,k in pts])
                if z==H and t==H:
                    b.box(((u+v)/2,0,H+.029),(v-u,.268,.058),coping)
                else:
                    b.face([(u,-.104,z),(v,-.104,t),(v,.104,t),(u,.104,z)],broken)
                    for s in (-1,1):
                        pts=[(u,s*.1044,z-.018),(v,s*.1044,t-.026),(v,s*.1044,t),(u,s*.1044,z)]
                        b.face(pts if s<0 else pts[::-1],broken)
        wall=build(b,label,col)
        wall['真实压顶缺口数']=notches
