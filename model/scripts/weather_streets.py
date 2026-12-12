"""Site-specific texture refinements for the two main ground meshes.
Inputs: run surface_wear_inputs.py and extract_street_maps() on the accepted .blend.
Bake in ordinary Python by passing the cache directory, apply weather_streets in Blender.
"""
import json
import math
from pathlib import Path


def extract_street_maps(scene, cache):
    bs = scene.objects['小区道路与消防车道'].data.materials[0].node_tree.nodes.get('Principled BSDF')
    for channel, suffix in [('Normal','n'), ('Roughness','r')]:
        node = bs.inputs[channel].links[0].from_node
        if node.type == 'NORMAL_MAP':
            node = node.inputs['Color'].links[0].from_node
        (cache/('street-original-'+suffix+'.jpg')).write_bytes(node.image.packed_file.data)
    drains = [(o.name,*o.matrix_world.translation.xy,*o.dimensions.xy,o.rotation_euler.z)
              for o in scene.objects if o.name.startswith(('雨水篦子 ', '铸铁检查井盖 '))]
    (cache/'street-drains.json').write_text(json.dumps(drains), 'utf8')


def weather_streets(scene, cache):
    from courtyard_pavement_canopy import replace_map
    for key, name in [('street','小区道路与消防车道'), ('walk','人行道及楼门铺装')]:
        obj = scene.objects[name]
        assert '场地' in obj.data.uv_layers
        m = obj.data.materials[0]
        if m.users > 1:
            m = m.copy()
            m.name = '旧水泥方砖 · 路侧沉积与缝隙磨损'
            obj.data.materials[0] = m
        for channel, suffix in [('Base Color',''),('Roughness','-r'),('Normal','-n')]:
            if key=='walk' and channel=='Normal':
                continue  # Preserve the original high-frequency detail coordinates.
            nd=replace_map(m,channel,cache/(key+'-aged'+suffix+'.jpg'))
            if not nd.inputs['Vector'].links:
                uv=m.node_tree.nodes.new('ShaderNodeUVMap')
                uv.uv_map='场地'
                m.node_tree.links.new(uv.outputs[0],nd.inputs['Vector'])
            assert nd.inputs['Vector'].links[0].from_node.uv_map=='场地' and nd.image.packed_file
        print('GROUND',obj.name, len(obj.data.polygons), m.name, flush=True)


def bake(cache, key):
    from PIL import Image
    import cv2
    import numpy as np
    cv2.setNumThreads(4)
    street = key=='street'
    rng = np.random.default_rng(46873 if street else 4871)
    plan = json.loads((cache/'ground-plan.json').read_text('utf8'))
    drains = json.loads((cache/'street-drains.json').read_text('utf8'))
    old = np.array(Image.open(cache/(key+'-original.jpg')).convert('RGB'))
    n = len(old)
    ppm = n/88.8
    def px(x,y):
        return (round((44.4+x)*ppm-.5),round((44.4-y)*ppm-.5))
    def save(suffix, data):
        im=Image.fromarray(np.clip(data,0,255).astype('uint8'))
        im.save(cache/(key+'-aged'+suffix+'.jpg'),quality=96,subsampling=0)
    def field(span):
        cells = round(88.8/span)
        return cv2.resize(rng.standard_normal((cells,cells),dtype='f'),(n,n),interpolation=cv2.INTER_CUBIC)
    mask=np.zeros((n,n),np.uint8)
    for tri in plan[key]:
        cv2.fillPoly(mask,[np.int32([px(*v) for v in tri])],255)
    dist=cv2.distanceTransform(mask,cv2.DIST_L2,5)/ppm
    field_low=cv2.GaussianBlur(cv2.resize(dist,(768,768)),(0,0),2.7)
    gy,gx=np.gradient(field_low)
    def axis(u,v):
        j,i=int(v*767/n),int(u*767/n)
        return math.atan2(gx[j,i],-gy[j,i])
    large=field(2.74)
    mid=field(.52)
    mottled=field(.138)
    grain=field(.045)
    edge=np.exp(-dist/(.25 if street else .206))
    capillary=np.clip(.61+.38*mid+.23*mottled+.18*grain,0,1.35)
    sediment=edge*capillary
    crack=np.zeros_like(mask)
    repairs=np.full_like(mask,128)
    lip=np.zeros_like(mask)

    # Jagged microfractures from loading at patches, grates and slab edges.
    def fracture(u,v,theta,length,value,branch=False):
        d=theta
        pts=[(int(u),int(v))]
        steps=round(length/.089)
        for j in range(steps):
            d+=.32*(theta-d)+rng.normal(0,.43)
            ds=ppm*rng.uniform(.063,.12)
            u+=math.cos(d)*ds
            v+=math.sin(d)*ds
            if not (1<u<n-2 and 1<v<n-2 and mask[int(v),int(u)]):
                break
            pts.append((round(u),round(v)))
            if not branch and j>=2 and rng.random()<.079:
                fracture(u,v,d+rng.choice([-1,1])*rng.uniform(.63,1.42),rng.uniform(.21,.88),
                         int(value*.65),True)
        if len(pts)>2:
            cv2.polylines(crack,[np.int32(pts)],False,int(value),1,cv2.LINE_AA)
            if street and len(pts)>13 and not branch and rng.random()<.16:
                cv2.polylines(lip,[np.int32(pts[1:-3])],False,198,2,cv2.LINE_AA)
    yy,xx=np.nonzero(mask[::7,::7])
    for idx in rng.choice(len(yy),size=(134 if street else 79),replace=False):
        u,v=xx[idx]*7,yy[idx]*7
        fracture(u,v,axis(u,v)+rng.normal(0,.67),rng.uniform(.58,3.03 if street else 1.15),rng.integers(102,243))

    # A few repaired utility cuts, broken into asymmetric edges and aligned with local traffic.
    if street:
        used=[]
        for idx in rng.choice(len(yy),size=240,replace=False):
            u,v=int(xx[idx]*7),int(yy[idx]*7)
            if dist[v,u]<.43 or any((u-a)**2+(v-b)**2<(4.45*ppm)**2 for a,b in used):
                continue
            used.append((u,v))
            theta=axis(u,v)+rng.normal(0,.083)
            co,si=math.cos(theta),math.sin(theta)
            length=ppm*rng.uniform(.87,3.79)
            width=ppm*min(rng.uniform(.44,1.32),dist[v,u]*1.4)
            points=[]
            # Chipped corners and occasional offsets rather than four straight edges.
            for ax,ay,bx,by in ((-.48,-.46,.44,-.49),(.49,-.40,.47,.46),(.41,.51,-.45,.44),(-.50,.39,-.49,-.34)):
                offset=0
                for j in range(11):
                    if rng.random()<.091:
                        offset=rng.uniform(-.11,.09)*width
                    x=(ax+(bx-ax)*j/11)*length+rng.normal(0,.73)
                    y=(ay+(by-ay)*j/11)*width+rng.normal(0,.62)+offset
                    points.append((round(u+x*co-y*si),round(v+x*si+y*co)))
            tone=int(rng.choice([101,106,109,111,114,115,146,141]))
            cv2.fillPoly(repairs,[np.int32(points)],tone,cv2.LINE_AA)
            start=int(rng.integers(0,len(points)))
            line=(points*2)[start:start+int(rng.integers(9,34))]
            cv2.polylines(lip,[np.int32(line)],False,int(rng.integers(92,193)),1,cv2.LINE_AA)
            fracture(*points[0],theta+math.pi+rng.normal(0,.41),rng.uniform(.8,2.3),rng.integers(135,222))
            if len(used)==22:
                break

    # Rust and silt follow real grate rectangles and iron manhole seating rings.
    water=np.zeros_like(dist)
    for name,wx,wy,sx,sy,rot in drains:
        u,v=px(wx,wy)
        rs=round(ppm*2)
        box=np.s_[max(0,v-rs):min(n,v+rs),max(0,u-rs):min(n,u+rs)]
        row,col=np.mgrid[box].astype('f')
        x=(col-u)/ppm
        y=(v-row)/ppm
        round_top=name.startswith('铸铁')
        if round_top:
            d=np.hypot(x,y)-sx*.5
        else:
            a=abs(x*math.cos(rot)+y*math.sin(rot))-sx*.5
            b=abs(y*math.cos(rot)-x*math.sin(rot))-sy*.5
            d=np.maximum(a,b)
        d=np.maximum(d,0)
        water[box]=np.maximum(water[box],np.exp(-d/.23)*(.66+capillary[box]*.86)+.44*np.exp(-abs(d-.064)/.023))
        if street:
            for _ in range(4 if round_top else 2):
                phi=rng.uniform(0,math.tau)
                fracture(u+.25*ppm*math.cos(phi),v+.25*ppm*math.sin(phi),phi,rng.uniform(.39,1.42),rng.integers(144,242))

    gray=cv2.cvtColor(old,cv2.COLOR_RGB2GRAY).astype('f')
    c=crack.astype('f')/255
    sealed=lip.astype('f')/255
    silt_basin=np.clip(.52*large+.42*mid+.26*mottled+.19*grain+edge*.43-.86,0,1)
    if street:
        # Two softly polished wheel tracks follow the curves. Break them up at wider intersections.
        smoothed=cv2.resize(field_low,(n,n),interpolation=cv2.INTER_CUBIC)
        tracks=np.exp(-((smoothed-1.54+.11*large+.029*mid)/.291)**2)*np.clip(.54+.31*large+.18*mid,.12,1)
        patch=(repairs.astype('f')-128)*np.clip(.82+mid*.12+.17*mottled+.12*grain,.38,1.18)
        relief=.028*patch-.99*c-.18*sealed-.15*water-.14*silt_basin+.09*grain
        # Retain earlier repairs and physical spalls. Contrast the quiet midtones, not the aggregate.
        soft=cv2.GaussianBlur(gray,(0,0),1.96)
        change=.24*(soft-88)+patch+1.9*mid+1.26*mottled-7.6*tracks-12*silt_basin
        change+=9*sediment-17*np.exp(-dist/.065)*capillary-37*c-22*sealed-18*water
        tint=4.7*sediment+5.0*water+1.83*silt_basin
        rough=np.array(Image.open(cache/'street-original-r.jpg').convert('L'),dtype='f')
        rough+=.38*patch-15*tracks+9*sediment-15*water-11*c-21*sealed+5*grain
        save('-r',rough)
        base_n=np.array(Image.open(cache/'street-original-n.jpg').convert('RGB'),dtype='f')/127.5-1
        base_n[:,:,0]-=.28*cv2.Sobel(relief,-1,1,0)
        base_n[:,:,1]+=.28*cv2.Sobel(relief,-1,0,1)
        base_n/=np.sqrt(np.maximum(.001,(base_n*base_n).sum(axis=2)))[:,:,None]
        save('-n',127.5*(base_n+1))
        del base_n,rough
    else:
        # Isolate linear joints from the original grout, retaining its actual grid and native UV scale.
        dark=np.clip((cv2.GaussianBlur(gray,(0,0),1.35)-gray-1)/14,0,1)
        grooves=np.maximum(cv2.blur(dark,(1,7)),cv2.blur(dark,(7,1)))
        grout=np.clip((grooves-.17)*1.63,0,1)
        lichen=np.clip((.42*large+.28*mid+.44*mottled+.19*grain+edge*.73-.69)*1.57,0,1)
        change=-7+2.9*mid+1.84*mottled+1.38*grain-.03*gray-18*sediment-19*silt_basin
        change-=grout*(11+21*lichen)+11*lichen-2.3*large+16*water+36*c
        tint=2*sediment+4*lichen+3.1*water
        save('-r',202+7*mid+5*mottled+12*grout-23*water+12*sediment-9*c)
    out=old.astype('f')+change[:,:,None]
    out[:,:,0]+=tint
    out[:,:,2]-=tint*.74
    save('',out)
    proof=Image.fromarray(np.where((mask>0)[:,:,None],np.clip(out,0,255).astype('uint8'),23))
    proof.thumbnail((1016,1016))
    proof.save(cache/(key+'-proof.png'))
    print('BAKED',key,n,'mean RGB',np.round(old[mask>0].mean(0),1),np.round(out[mask>0].mean(0),1),flush=True)


if __name__=='__main__':
    import sys
    for name in ('street','walk'):
        bake(Path(sys.argv[1]),name)
