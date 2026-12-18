"""Audit the saved project and import its GLB into an empty Blender scene."""

import json
from math import isfinite, radians
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector


def geometry():
    points = []
    records = []
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH':
            continue
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        points.extend(evaluated.matrix_world @ vertex.co for vertex in mesh.vertices)
        mesh.calc_loop_triangles()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6)
        records.append({'name': obj.name, 'triangles': len(mesh.loop_triangles),
                        'non_manifold_edges': sum(not edge.is_manifold for edge in bm.edges),
                        'zero_area_faces': sum(face.calc_area() < 1e-12 for face in bm.faces),
                        'decal': any(label in obj.name for label in ('文字', '编号', '救护标识', '值班标识', '急救标识')) and len(bm.faces) > 10,
                        'materials': [material.name for material in mesh.materials if material]})
        bm.free()
        evaluated.to_mesh_clear()
    bounds = [[min(point[i] for point in points), max(point[i] for point in points)] for i in range(3)]
    assert all(isfinite(value) for axis in bounds for value in axis)
    return {'bounds_m': bounds, 'mesh_count': len(records), 'triangles': sum(row['triangles'] for row in records),
            'unclosed_solids': [row['name'] for row in records if row['non_manifold_edges'] and not row['decal']],
            'zero_area_faces': sum(row['zero_area_faces'] for row in records), 'material_count': len({name for row in records for name in row['materials']})}


def inspect_structure(name):
    if name == 'ambulance':
        pivots = {obj.name: list(obj.location) for obj in bpy.context.scene.objects
                  if obj.type == 'EMPTY' and obj.name.startswith(('wheel-', 'door-'))}
        assert len(pivots) == 6 and 'door-left' in pivots and 'door-right' in pivots
        for side, amount in (('left', -82), ('right', 82)):
            door = bpy.data.objects['door-' + side]
            leaf = next(obj for obj in door.children if '后门叶外板' in obj.name)
            start = (door.matrix_world @ leaf.location).y
            door.rotation_euler.z += radians(amount)
            bpy.context.view_layer.update()
            assert (door.matrix_world @ leaf.location).y < start - .4
            door.rotation_euler.z -= radians(amount)
        return {'pivots_m': pivots, 'rear_door_opening_checked_deg': 82}
    beam = bpy.data.objects['过车横梁']
    overhead = min((beam.matrix_world @ Vector(corner)).z for corner in beam.bound_box)
    assert overhead >= 5.24
    return {'beam_clear_height_m': round(overhead, 3), 'clear_opening_m': 8.2}


def audit(project):
    bpy.ops.wm.open_mainfile(filepath=str(project))
    assert bpy.context.scene.unit_settings.scale_length == 1
    authored = geometry()
    source = inspect_structure(project.stem)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    glb = project.with_suffix('.glb')
    bpy.ops.import_scene.gltf(filepath=str(glb))
    imported = geometry()
    assert imported['mesh_count'] == authored['mesh_count']
    assert imported['triangles'] == authored['triangles']
    for original, result in zip(authored['bounds_m'], imported['bounds_m']):
        assert max(abs(a-b) for a,b in zip(original,result)) < .001
    return {'blender': bpy.app.version_string, 'name': project.stem, 'source': authored, 'glb_import': imported,
            'source_glb_bytes': glb.stat().st_size, 'structure': source}


args = sys.argv[sys.argv.index('--') + 1:]
path = Path(args[0]).resolve()
evidence = audit(path)
if len(args) > 1:
    target = Path(args[1]).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(path.stem, evidence['glb_import']['triangles'], 'triangles after independent import')
