"""Keep the existing patina. Tie edge wear and faint tracks to the 26 sheet profiles."""
from pathlib import Path
CHANNELS=(('Base Color',''),('Roughness','-r'),('Normal','-n'))

def gather_sources(cache):
    """Run in the original .blend, then run this module externally to bake."""
    import bpy
    for i,n in enumerate('南北'):
        m=bpy.data.materials['棚面 · '+n+'棚锌板']
        for slot,tail in CHANNELS:
            node=m.node_tree.nodes.get('Principled BSDF').inputs[slot].links[0].from_node
            if node.type=='NORMAL_MAP':
                node=node.inputs['Color'].links[0].from_node
            (cache/f'shade-source-{i}{tail}.jpg').write_bytes(node.image.packed_file.data)

def weather_canopy(scene,cache):
    import bpy
    from courtyard_pavement_canopy import replace_map
    for i,n in enumerate('南北'):
        m=bpy.data.materials['棚面 · '+n+'棚锌板']
        pieces=[o for o in scene.objects if o.name.startswith(n+'棚分片 ')]
        assert len(pieces)==13
        for o in pieces:
            me=o.data
            layer=me.uv_layers.active.data
            # The old V coordinate wrapped the ridge onto the last few cm of
            # the eave. Fit the existing paint to each actual corrugation.
            columns={}
            for p in me.polygons:
                if me.materials[p.material_index]!=m: continue
                for k in p.loop_indices:
                    co=me.vertices[me.loops[k].vertex_index].co
                    columns.setdefault(co.x,[]).append((k,abs(co.y)))
            assert columns
            for group in columns.values():
                a=min(y for k,y in group)
                b=max(y for k,y in group)
                assert b-a>3.4
                for k,y in group:
                    layer[k].uv.y=.9992-.9984*(y-a)/(b-a)
            me.update()
        for slot,tail in CHANNELS:
            node=replace_map(m,slot,cache/f'shade-final-{i}{tail}.jpg')
            node.extension='EXTEND'
            assert node.image.packed_file
    return 26

def bake(cache,i):
    import cv2
    import numpy as np
    from PIL import Image
    rng=np.random.default_rng(62133+181*i)
    def read(tail):
        return np.asarray(Image.open(cache/f'shade-source-{i}{tail}.jpg'),np.float32)
    def write(tail,data):
        Image.fromarray(np.clip(data+.5,0,255).astype('uint8')).save(
            cache/f'shade-final-{i}{tail}.jpg',quality=96,subsampling=0)
    src=read('')
    h,w=src.shape[:2]
    clip=lambda a:np.clip(a,0,1)
    def noise(hs,ws):
        return cv2.resize(rng.standard_normal((hs,ws),dtype='f'),(w,h),interpolation=cv2.INTER_CUBIC)
    def lerp(c,a,b):
        return a+(b-a)*c[:,:,None]
    x=(np.arange(w,dtype='f')[None,:]+.5)/w*91
    v=(np.arange(h,dtype='f')[:,None]+.5)/h
    grain=noise(h,w)
    flake=noise(290,1170)
    mottled=noise(58,279)
    stria=noise(11,773)
    broad=noise(5,89)
    valleys=np.exp(-((x%1-.25)/.30)**2)
    new=np.isin((x//7).astype(int),[4,10] if i else [2,8])
    # Broken zinc islands soften just the centers of a few large rust blooms.
    rust=clip((src[:,:,0]-src[:,:,1]-4.)/21.)
    flecks=clip((.48*flake+.52*mottled+.49*stria+.23*grain+.24*broad-.37)*1.85)
    bare=rust*flecks*.73
    steel=np.array([112,113,107],dtype='f')+(5*mottled+6*flake+4*grain)[:,:,None]
    rgb=lerp(bare,src,steel)
    # Lap edges collect dust and hold a little moisture on the downhill side.
    lap=np.exp(-np.abs((x+3.5)%7-3.5)/.139)
    seep=lap*clip(.32+.35*broad+.22*mottled+.28*stria+.14*flake)
    grit=clip(.44+.22*broad+.19*stria+.10*grain+.17*mottled)
    lip=np.exp(-(1.-v)/(.008+.029*grit))*grit
    # Small runoff trails follow gravity from real washers and existing oxide.
    runs=np.zeros((h,w),'f')
    for sheet in range(13):
        repl=sheet in ([4,10] if i else [2,8])
        for j in ([1,4,6] if repl else [1,4]):
            for start in (.053,.49,.94):
                if rng.random()>(.15 if repl else .41):continue
                cx=sheet*7+j+.782
                a=max(0,int(cx/91*w)-21)
                b=min(w,a+42)
                tail=np.maximum(v-start,0)
                axis=cx+rng.choice([-.24,.26])*(1-np.exp(-tail/.027))+.022*stria[:,a:b]
                dist=x[:,a:b]-axis
                track=np.exp(-(dist/rng.uniform(.047,.136))**2-tail/rng.uniform(.046,.215))
                runs[:,a:b]+=track*(v>start)*rng.uniform(.37,.80)
    washed=np.zeros_like(rust)
    for y in range(1,h):
        washed[y]=.987*washed[y-1]+.013*rust[y-1]
    iron=clip(runs*(.86+.24*flake+.16*grain)+washed*(.37+.28*stria)*valleys*(1-rust))
    dirt=clip(.51*seep+.76*lip+.08*grit*valleys*v)*(1-.46*new)
    rgb=lerp(clip(iron+.25*dirt),rgb,np.array([113,73,43],'f')+(6*grain+8*flake)[:,:,None])
    rgb+=(1.35*stria+1.8*valleys*stria+rust*(5.*mottled+4.2*grain)-dirt*21)[:,:,None]
    write('',rgb)
    rough=read('-r')
    delta=iron*21+dirt*13-bare*26+1.4*stria
    write('-r',rough+(delta if rough.ndim==2 else delta[:,:,None]))
    normal=read('-n')/127.5-1.
    gy,gx=np.gradient(.14*(iron+dirt-bare)+.036*rust*grain)
    normal[:,:,0]-=gx
    normal[:,:,1]+=gy
    normal/=np.maximum(.001,np.linalg.norm(normal,axis=2,keepdims=True))
    write('-n',127.5*(1.+normal))
    print(i,'mean change',np.mean(np.abs(rgb-src)), 'oxide',rust.mean(), 'recovered zinc',bare.mean())

if __name__=='__main__':
    import tempfile
    for i in range(2):bake(Path(tempfile.gettempdir())/'zhiyan-aged-surfaces',i)
