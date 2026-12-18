"""Compile the delivered GLBs for WebGL. Needs native gltfpack 1.3 with WebP."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

frontend = Path(__file__).resolve().parents[1]
model = frontend.parent / 'model'
dest = frontend / 'public/assets/blender'
dest.mkdir(exist_ok=True)
site = model / '小区场景_全区自由浏览_设施精修_岗亭玻璃与路面.glb'
kitchen = frontend / 'node_modules/.cache/blender-tour/kitchen.glb'
parts = {'stove': '灶墙', 'shed': '04 中央钢构车棚', 'hydrant': '室外消火栓 04',
         'tree': '补植庭院乔木 1', 'bench': '木条长椅 01', 'car': '居民轿车 01',
         'shrub': '常绿灌木 1', 'lamp': '弯臂庭院路灯 01'}
jobs = {
    **{key: (site, 768, .46) for key in parts},
    'court': (site, 1024, .54),
    'canopy': (site, 1024, 1),
    'tree': (site, 1024, 1),
    **{f'block{i}': (next(model.glob(f'0{i}_*.glb')), 1536, .82) for i in (1, 2, 4, 5)},
    'truck': (model / '消防车/消防车.glb', 1280, .66),
    'patrol': (model / '无人小区巡检火情通知车/无人小区巡检火情通知车.glb', 1280, .65),
    **{name: (model / 'workbench-response' / f'{name}.glb', 1024, .70 if name == 'ambulance' else 1.)
       for name in ('ambulance', 'gatenorth', 'gatesouth')},
    'kitchen': (kitchen, 2048, 1),
    'stove': (kitchen, 512, .045),
    'shed': (site, 768, .7),
    'hydrant': (site, 768, .8),

}


def prune(doc):
    def compact(key, refs):
        used = sorted({obj[k] for obj, k in refs})
        indexes = {old: i for i, old in enumerate(used)}
        doc[key] = [doc[key][i] for i in used]
        for obj, k in refs:
            obj[k] = indexes[obj[k]]

    def textures(obj):
        for key, value in obj.items():
            if isinstance(value, dict):
                if key.endswith('Texture') and 'index' in value:
                    yield value, 'index'
                else:
                    yield from textures(value)

    compact('meshes', [(n, 'mesh') for n in doc['nodes'] if 'mesh' in n])
    compact('materials', [(p, 'material') for mesh in doc['meshes']
                          for p in mesh['primitives'] if 'material' in p])
    compact('textures', [pair for mat in doc['materials'] for pair in textures(mat)])
    compact('images', [(t, 'source') for t in doc['textures']])


def name_kitchen_maps(doc):
    # Blender gives RGB and packed roughness the same basename. Keep a stable
    # identity across gltfpack pruning and the full-resolution replacement pass.
    for i, image in enumerate(doc['images']):
        image['name'] = f"k{i}-{image['name']}"


def kitchen_modules(nodes, wall):
    """Keep movable assemblies, letting gltfpack merge parts inside each assembly."""
    def children(name):
        return next(n['children'] for n in nodes if n.get('name') == name)

    modules = {}
    def add(key, index):
        modules.setdefault(key, []).append(index)

    for i in wall['children']:
        node = nodes[i]
        name = node['name'].split('.')[0]
        x, y, _ = node.get('translation', [0, 0, 0])
        if name in ('墙段', '手贴釉砖', '灶墙底灰', '踢脚'):
            continue
        if name == '木凳和菜篮':
            continue
        elif name == '油烟机':
            add('hood', i)
        elif name == '软线' or x > 1.891 or node['name'] == '柜门 · 合页.005':
            add('kettle', i)
        elif y > 1.5:
            add('upper', i)
        elif x < .62:
            # These bottles sit on the adjoining sink return in the original L-shaped kitchen.
            continue
        else:
            add('burner', i)
    for i in children('窗墙'):
        name = nodes[i]['name'].split('.')[0]
        if name == '雪柜':
            add('fridge', i)
        elif name == '三开钢窗':
            add('window', i)
        elif name in ('侧板', '卷边', '压边', '双层碗架', '地脚', '层板', '弯管', '挡水条', '排水',
                      '杆', '柜门 · 合页', '水槽台面', '水龙头', '沥水筋', '洗洁精瓶', '洗碗巾',
                      '米饭碗', '背板', '菜板', '铝盆', '盆壁', '盆底'):
            add('sink', i)
    for i in children('餐墙'):
        if nodes[i]['name'] == '玻璃餐柜':
            add('dresser', i)
        elif nodes[i]['name'] in ('一九九四', '年画'):
            add('prints', i)
    add('dining', next(i for i, n in enumerate(nodes) if n.get('name') == '餐桌'))
    # Named parents have identity transforms, even when gltfpack quantizes child meshes.
    for n in nodes:
        n.pop('name', None)
    wall['children'] = []
    for key, indices in modules.items():
        wall['children'].append(len(nodes))
        nodes.append({'name': key, 'children': indices})


def extract(source, target, name):
    # Reuse original buffer data. Select subassemblies for user-edited drill layouts.
    with source.open('rb') as f:
        f.seek(12)
        size, _ = struct.unpack('<II', f.read(8))
        doc = json.loads(f.read(size))
        if name in ('kitchen', 'stove'):
            name_kitchen_maps(doc)
        nodes = doc['nodes']
        if name in ('court','canopy'):
            # Tiny disconnected leaves are the first casualties of simplification.
            tree_meshes = {i for i, m in enumerate(doc['meshes']) if m.get('name') in ('国槐', '榆树')}
            trees = [n for n in nodes if n.get('mesh') in tree_meshes]
            if name == 'canopy':
                doc['nodes'] = nodes = trees
                doc['scenes'] = [{'nodes': list(range(len(trees)))}]
                prune(doc)
                for k in ('images','textures','samplers'):
                    if not doc.get(k):
                        doc.pop(k, None)
            else:
                for tree in trees:
                    tree.pop('mesh')
        if name in ('kitchen', 'stove'):
            # Use the EEVEE scene and replace the portable ribbon stand-ins with a volume.
            doc['scene'] = 0
            doc['scenes'] = doc['scenes'][:1]
            doc.pop('animations', None)
            for n in nodes:
                if 'children' in n:
                    n['children'] = [i for i in n['children']
                                     if not nodes[i].get('name', '').startswith(('烟缕', '焰丝'))]
        if name in parts or name == 'kitchen':
            root = '南巷 1994 | Kitchen' if name == 'kitchen' else parts[name]
            idx = next(i for i, n in enumerate(nodes) if n.get('name') == root)
            for n in nodes:
                if idx in n.get('children', []):
                    n['children'].remove(idx)
            part = nodes[idx]
            for key in ('translation', 'rotation', 'matrix'):
                part.pop(key, None)
            if name == 'shed':
                # The bikes are siblings of the shelter in the site collection.
                north = [i for i in part['children'] if nodes[i]['name'].startswith('北棚')]
                bikes = [i for i, node in enumerate(nodes)
                         if node.get('name', '').startswith(('电动车 ', '自行车 '))
                         and -4.87 <= node['translation'][2] <= -1.13
                         and abs(node['translation'][0]) <= 7.25]
                if len(bikes) != 12:
                    raise ValueError(f'Expected 12 parked bikes in the north shelter, got {len(bikes)}')
                part['children'] = north + bikes
            if name == 'stove':
                kitchen_modules(nodes, part)
            doc['scenes'] = [{'nodes': [idx]}]
            doc['scene'] = 0
            doc.pop('animations', None)
            keep = []

            def collect(i):
                keep.append(i)
                for child in nodes[i].get('children', []):
                    collect(child)

            collect(idx)
            remap = {old: i for i, old in enumerate(keep)}
            doc['nodes'] = nodes = [nodes[i] for i in keep]
            for n in nodes:
                if 'children' in n:
                    n['children'] = [remap[i] for i in n['children']]
            doc['scenes'][0]['nodes'] = [0]
            prune(doc)
        if name == 'kitchen':
            # Reconstruct area lights in Three. Exported punctual placeholders would double light.
            doc['scenes'][0]['nodes'] = [i for i in doc['scenes'][0]['nodes'] if 'Kitchen' in nodes[i]['name']]
            for n in nodes:
                if 'Fire' not in n.get('name', '') and '顶棚' != n.get('name'):
                    n.pop('name', None)
        # GLTFLoader binds animation channels by name. Make decimal points unambiguous.
        for i, n in enumerate(nodes):
            if name in ('truck','patrol') and 'name' in n:
                n['name'] = n['name'].replace('.', '_')
        baked = None
        if name in ('ambulance', 'gatenorth', 'gatesouth'):
            from response_lod import bake_response
            f.seek(8, 1)
            baked = bake_response(doc, f.read(), name)
        if name == 'stove':
            from kitchen_lod import bake_modules
            f.seek(8, 1)
            baked = bake_modules(doc, f.read())
        data = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode()
        data += b' ' * (-len(data) % 4)
        length = source.stat().st_size - size + len(data)
        if baked is not None:
            length = 28 + len(data) + len(baked)
        with target.open('wb') as out:
            out.write(struct.pack('<4sIII4s', b'glTF', 2, length, len(data), b'JSON'))
            out.write(data)
            if baked is not None:
                out.write(struct.pack('<I4s', len(baked), b'BIN\0'))
                out.write(baked)
                return
            while chunk := f.read(2**20):
                out.write(chunk)


def pack(name):
    src, limit, ratio = jobs[name]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'source.glb'
        extract(src, path, name)
        args = [os.getenv('GLTFPACK', 'gltfpack'), '-i', str(path), '-o', str(dest / (name + '.glb')),
                '-cc', '-ce', 'ext', '-vp', '16', '-vt', '16', '-vn', '12', '-af', '60',
                '-tw', '-tq', '9', '-tl', str(limit), '-tl', 'attrib,normal', str(min(limit, 768)),
                '-tj', '6', '-si', str(ratio), '-se', '0.002', '-v']
        if name in ('court', 'canopy', 'kitchen'):
            args += ['-mi']
        if name in ('shed', 'stove'):
            args += ['-kn']
        if name in ('ambulance', 'gatenorth', 'gatesouth'):
            args += ['-kn', '-km', '-ke']
        if name == 'stove':
            args[args.index('-se') + 1] = '0.035'
            args += ['-sp', '-sv']
        if name in ('kitchen', 'truck', 'patrol'):
            args += ['-mm']
        print(name, flush=True)
        subprocess.run(args, check=True)


def originals(name):
    # Extract the actual authored JPEG/PNG streams, without re-encoding.
    from PIL import Image
    from io import BytesIO
    folder = dest / 'originals'
    folder.mkdir(exist_ok=True)
    manifest = {}
    with jobs[name][0].open('rb') as f:
        f.seek(12)
        length, _ = struct.unpack('<II', f.read(8))
        doc = json.loads(f.read(length))
        offset = f.tell() + 8
        if name == 'kitchen':
            name_kitchen_maps(doc)
        colors = {doc['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
                  for m in doc['materials'] if 'baseColorTexture' in m.get('pbrMetallicRoughness', {})}
        if name == 'kitchen':
            for m in doc['materials']:
                if m.get('name', '').startswith('旧红木 · 实色磨损'):
                    for tex in (m['emissiveTexture'], m['pbrMetallicRoughness']['metallicRoughnessTexture']):
                        colors.add(doc['textures'][tex['index']]['source'])
        for i, im in enumerate(doc['images']):
            view = doc['bufferViews'][im['bufferView']]
            f.seek(offset + view.get('byteOffset', 0))
            raw = f.read(view['byteLength'])
            size = max(Image.open(BytesIO(raw)).size)
            if i not in colors and not any(k in im['name'] for k in ('cx-street-n','cx-walk-n','wall-','消防红')):
                continue
            if size <= 1024 and name == 'court':
                continue
            file = f"{name}-{i}." + ('jpg' if im['mimeType']=='image/jpeg' else 'png')
            (folder / file).write_bytes(raw)
            manifest[im['name']] = file
    (folder / (name + '.json')).write_text(json.dumps(manifest, ensure_ascii=False), 'utf8')


def kitchen_finishes():
    """Export small albedo maps for the drill without loading the tour at runtime."""
    from io import BytesIO
    from PIL import Image
    with (dest / 'kitchen.glb').open('rb') as stream:
        stream.seek(12)
        length, _ = struct.unpack('<II', stream.read(8))
        doc = json.loads(stream.read(length))
        offset = stream.tell() + 8
        for label, key in [('墙灰', 'plaster'), ('墙砖', 'tile'), ('水磨陶砖', 'floor'), ('红木', 'wood')]:
            mat = next(m for m in doc['materials'] if m.get('name') == label)
            tex = doc['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]
            source = tex['source'] if 'source' in tex else tex['extensions']['EXT_texture_webp']['source']
            view = doc['bufferViews'][doc['images'][source]['bufferView']]
            stream.seek(offset + view.get('byteOffset', 0))
            image = Image.open(BytesIO(stream.read(view['byteLength'])))
            image.thumbnail((512, 512), Image.Resampling.LANCZOS)
            image.save(dest / f'drill-{key}.webp', quality=86)


for job in sys.argv[1:] or [*jobs, 'originals']:
    if job == 'kitchen-finishes':
        kitchen_finishes()
    elif job == 'kitchen-maps':
        originals('kitchen')
    elif job == 'originals':
        for key in ('court', 'truck', 'patrol', 'kitchen'):
            originals(key)
    else:
        pack(job)
        if job == 'kitchen':
            kitchen_finishes()
