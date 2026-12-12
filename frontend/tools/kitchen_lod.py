"""Bake the small, movable kitchen assemblies for the interactive drill."""
from collections import defaultdict
from io import BytesIO
import numpy as np
from PIL import Image


def local_matrix(node):
    if 'matrix' in node:
        return np.array(node['matrix']).reshape(4, 4).T
    x, y, z, w = node.get('rotation', [0, 0, 0, 1])
    mat = np.eye(4)
    mat[:3, :3] = np.array([
        [1-2*y*y-2*z*z, 2*x*y-2*z*w, 2*x*z+2*y*w],
        [2*x*y+2*z*w, 1-2*x*x-2*z*z, 2*y*z-2*x*w],
        [2*x*z-2*y*w, 2*y*z+2*x*w, 1-2*x*x-2*y*y],
    ]) @ np.diag(node.get('scale', [1, 1, 1]))
    mat[:3, 3] = node.get('translation', [0, 0, 0])
    return mat


def bake_modules(doc, source):
    """Flatten the Blender hierarchy once, before simplification, not on each floor.

    Source is the embedded, uncompressed GLB from export-kitchen.py. Most parts
    are smaller than a pixel in the floor plan. Sample their base colour on the
    vertices and retain UV maps only where patterns or printing remain legible.
    """
    data = bytearray()
    views, accessors, meshes, nodes, images, textures = [], [], [], [], [], []
    materials = [{'name': 'enamel', 'doubleSided': True,
                  'pbrMetallicRoughness': {'metallicFactor': .1, 'roughnessFactor': .68}}]
    materials.append({'name': 'cabinet', 'doubleSided': True,
                      'pbrMetallicRoughness': {'metallicFactor': .04, 'roughnessFactor': .64}})
    maps, printed = {}, {}

    def read(index):
        info = doc['accessors'][index]
        view = doc['bufferViews'][info['bufferView']]
        dtype = {5126: '<f4', 5125: '<u4', 5123: '<u2', 5121: 'u1'}[info['componentType']]
        components = {'VEC2': 2, 'VEC3': 3, 'SCALAR': 1}[info['type']]
        offset = view.get('byteOffset', 0) + info.get('byteOffset', 0)
        stride = view.get('byteStride', np.dtype(dtype).itemsize * components)
        return np.ndarray((info['count'], components), dtype, source, offset, (stride, np.dtype(dtype).itemsize))

    def append(raw):
        data.extend(bytes(-len(data) % 4))
        views.append({'buffer': 0, 'byteOffset': len(data), 'byteLength': len(raw)})
        data.extend(raw)
        return len(views) - 1

    def attribute(array, kind, component=5126, bounds=False):
        arr = array.astype({5126: '<f4', 5125: '<u4', 5121: 'u1'}[component])
        info = {'bufferView': append(arr.tobytes()), 'componentType': component, 'count': len(arr), 'type': kind}
        if bounds:
            info.update(min=arr.min(axis=0).tolist(), max=arr.max(axis=0).tolist())
        if component == 5121:
            info['normalized'] = True
        accessors.append(info)
        return len(accessors) - 1

    def style(mat, uv):
        pbr = mat.get('pbrMetallicRoughness', {})
        base = np.array(pbr.get('baseColorFactor', [1, 1, 1, 1])[:3])
        tint = np.broadcast_to(base, (len(uv), 3))
        paint = int(mat['name'].startswith(('老漆面', '漆0', '漆1', '漆2', '漆3', '漆4')))
        if mat['name'] == '白日':
            tint = np.broadcast_to([.75, .84, .91], tint.shape)
        if 'baseColorTexture' not in pbr:
            return paint, tint
        index = doc['textures'][pbr['baseColorTexture']['index']]['source']
        view = doc['bufferViews'][doc['images'][index]['bufferView']]
        start = view.get('byteOffset', 0)
        if mat['name'] in ('年纸', '山水挂历', '六月', '坐垫印花', '暖瓶漆', '牡丹釉'):
            if index not in printed:
                images.append({'bufferView': append(source[start:start+view['byteLength']]),
                               'mimeType': doc['images'][index]['mimeType']})
                textures.append({'source': len(images)-1})
                printed[index] = len(materials)
                materials.append({'name': mat['name'], 'doubleSided': True, 'pbrMetallicRoughness': {
                    'baseColorTexture': {'index': len(textures)-1}, 'metallicFactor': 0, 'roughnessFactor': .72}})
            return printed[index], tint
        if index not in maps:
            with Image.open(BytesIO(source[start:start+view['byteLength']])) as img:
                img.thumbnail((128, 128))
                rgb = np.asarray(img.convert('RGB'), dtype=np.float32) / 255
                maps[index] = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055)**2.4)
        rgb = maps[index]
        x, y = ((uv % 1) * rgb.shape[1::-1]).astype(int).T
        return paint, rgb[y, x] * tint

    def collect(index, parent, batches):
        node = doc['nodes'][index]
        mat = parent @ local_matrix(node)
        for child in node.get('children', []):
            collect(child, mat, batches)
        if 'mesh' not in node:
            return
        for prim in doc['meshes'][node['mesh']]['primitives']:
            material = doc['materials'][prim['material']]
            if material.get('alphaMode') == 'BLEND':
                continue
            attrs = prim['attributes']
            pos = read(attrs['POSITION']) @ mat[:3, :3].T + mat[:3, 3]
            normal = read(attrs['NORMAL']) @ np.linalg.inv(mat[:3, :3])
            normal /= np.maximum(1e-9, np.linalg.norm(normal, axis=1, keepdims=True))
            uv = read(attrs['TEXCOORD_0'])
            key, colour = style(material, uv)
            # Darken toe kicks, undersides and the back of each counter. This costs
            # no dynamic light or shadow pass while orbiting the floor.
            if key < 2:
                light = (.68 + .21*normal[:, 1] + .10*normal[:, 2] - .06*normal[:, 0])
                light *= .52 + .48*np.clip(pos[:, 1] / .28, 0, 1)
                colour = colour * light[:, None]
            indices = read(prim['indices']).astype(np.uint32).ravel()
            if np.linalg.det(mat[:3, :3]) < 0:
                indices = indices.reshape(-1, 3)[:, ::-1].ravel()
            batches[key].append((pos, normal, colour, uv, indices))

    for index in doc['nodes'][0]['children']:
        module = doc['nodes'][index]
        batches = defaultdict(list)
        collect(index, np.eye(4), batches)
        primitives = []
        for key, rows in batches.items():
            positions, normals, colors, uv, indices = zip(*rows)
            offsets = np.cumsum([0] + [len(p) for p in positions[:-1]])
            faces = np.concatenate([i + offset for i, offset in zip(indices, offsets)])
            attrs = {'POSITION': attribute(np.concatenate(positions), 'VEC3', bounds=True),
                     'NORMAL': attribute(np.concatenate(normals), 'VEC3')}
            if key >= 2:
                attrs['TEXCOORD_0'] = attribute(np.concatenate(uv), 'VEC2')
            else:
                attrs['COLOR_0'] = attribute(np.rint(np.clip(np.concatenate(colors), 0, 1)*255), 'VEC3', 5121)
            primitives.append({'attributes': attrs, 'indices': attribute(faces, 'SCALAR', 5125), 'material': key})
        nodes.append({'name': module['name'], 'mesh': len(meshes)})
        meshes.append({'primitives': primitives})
    doc.clear()
    doc.update(asset={'version': '2.0'}, scene=0, scenes=[{'nodes': list(range(len(nodes)))}],
               nodes=nodes, meshes=meshes, accessors=accessors, bufferViews=views, buffers=[{'byteLength': len(data)}],
               materials=materials, images=images, textures=textures)
    data.extend(bytes(-len(data) % 4))
    return data
