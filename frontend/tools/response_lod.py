"""Flatten static Blender details per material, retaining independent pivots and clearance regions."""
from collections import defaultdict

import numpy as np

from kitchen_lod import local_matrix


VAN_PARTS = ('警灯底座', '高顶围板', '左警灯透罩', '右警灯透罩')
GATE_PARTS = ('门柱主骨', '收拢伸缩门框', '车牌识别镜头', '岗亭值班台', '门禁识别箱',
              '道闸驱动箱', '伸缩门机头', '机制混凝土台基', '岗亭防潮台基', '门卫值班室', '过车横梁')


def bake_response(doc, source, name):
    # Blender exports interleaved or separate, uncompressed primitives in one binary buffer.
    out = bytearray()
    views, accessors, nodes, meshes = [], [], [], []
    groups, pivots = defaultdict(lambda: defaultdict(list)), {}
    original_triangles = 0

    def read(index):
        info = doc['accessors'][index]
        view = doc['bufferViews'][info['bufferView']]
        dtype = np.dtype({5126: '<f4', 5125: '<u4', 5123: '<u2', 5121: 'u1'}[info['componentType']])
        count = {'VEC2': 2, 'VEC3': 3, 'SCALAR': 1}[info['type']]
        offset = view.get('byteOffset', 0) + info.get('byteOffset', 0)
        return np.ndarray((info['count'], count), dtype, source, offset,
                          (view.get('byteStride', dtype.itemsize * count), dtype.itemsize))

    def append_bytes(raw):
        out.extend(bytes(-len(out) % 4))
        views.append({'buffer': 0, 'byteOffset': len(out), 'byteLength': len(raw)})
        out.extend(raw)
        return len(views)-1

    def attribute(values, kind, bounds=False):
        arr = np.ascontiguousarray(values, dtype='<u4' if kind == 'SCALAR' else '<f4')
        info = {'bufferView': append_bytes(arr.tobytes()), 'componentType': 5125 if kind == 'SCALAR' else 5126,
                'count': len(arr), 'type': kind}
        if bounds:
            info.update(min=arr.min(axis=0).tolist(), max=arr.max(axis=0).tolist())
        accessors.append(info)
        return len(accessors)-1

    def category(label, parent, vertices, on_lane):
        if name == 'ambulance':
            if label in VAN_PARTS:
                return label
            return parent or 'ambulance-body'
        if on_lane:
            return 'portal-surface'
        if label.startswith(GATE_PARTS):
            return label
        if parent:
            return parent
        if vertices[:, 1].min() >= 5.238:
            return 'portal-lintel'
        # Place opposed piers in distinct nodes so a combined AABB cannot close the opening.
        if vertices[:, 0].min() > 0:
            return 'portal-right'
        if vertices[:, 0].max() < 0:
            return 'portal-left'
        raise ValueError('Solid in the gate clearance envelope: ' + label)

    def visit(index, parent_matrix, anchor=None):
        nonlocal original_triangles
        node = doc['nodes'][index]
        label = node.get('name', '')
        matrix = parent_matrix @ local_matrix(node)
        if label.startswith(('wheel-', 'door-', 'barrier-hinge')):
            anchor = label
            pivots[anchor] = matrix[:3, 3].copy()
        if 'mesh' in node:
            for prim in doc['meshes'][node['mesh']]['primitives']:
                attrs = prim['attributes']
                pos = read(attrs['POSITION']) @ matrix[:3, :3].T + matrix[:3, 3]
                key = category(label, anchor, pos, node.get('extras', {}).get('road_surface'))
                if key in pivots:
                    pos -= pivots[key]
                normal = read(attrs['NORMAL']) @ np.linalg.inv(matrix[:3, :3])
                normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
                uv = read(attrs['TEXCOORD_0']) if 'TEXCOORD_0' in attrs else np.zeros((len(pos), 2))
                ids = read(prim['indices']).astype(np.uint32).reshape(-1, 3)
                if np.linalg.det(matrix[:3, :3]) < 0:
                    ids = ids[:, ::-1]
                original_triangles += len(ids)
                groups[key][prim['material']].append((pos, normal, uv, ids))
        for child in node.get('children', []):
            visit(child, matrix, anchor)

    for root in doc['scenes'][0]['nodes']:
        visit(root, np.eye(4))
    for image in doc.get('images', []):
        view = doc['bufferViews'][image['bufferView']]
        offset = view.get('byteOffset', 0)
        image['bufferView'] = append_bytes(source[offset:offset+view['byteLength']])
    for key, materials in groups.items():
        obj = {'name': key, 'mesh': len(meshes)}
        if key == 'portal-surface':
            obj['extras'] = {'road_surface': True}
        if key in pivots:
            obj['translation'] = pivots[key].tolist()
        nodes.append(obj)
        primitives = []
        for mat, items in materials.items():
            positions, normals, uvs, faces = map(list, zip(*items))
            offsets = np.cumsum([0]+[len(a) for a in positions[:-1]])
            ids = np.concatenate([idx+offset for idx, offset in zip(faces, offsets)])
            original_triangles -= len(ids)
            primitives.append({'attributes': {
                'POSITION': attribute(np.concatenate(positions), 'VEC3', True),
                'NORMAL': attribute(np.concatenate(normals), 'VEC3'),
                'TEXCOORD_0': attribute(np.concatenate(uvs), 'VEC2'),
            }, 'indices': attribute(ids.ravel(), 'SCALAR'), 'material': mat})
        meshes.append({'primitives': primitives})
    assert original_triangles == 0
    out.extend(bytes(-len(out) % 4))
    doc.update(nodes=nodes, meshes=meshes, bufferViews=views, accessors=accessors,
               buffers=[{'byteLength': len(out)}], scenes=[{'nodes': list(range(len(nodes)))}], scene=0)
    return out
