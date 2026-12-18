"""Small metre-based Blender mesh tools shared by the response assemblies."""
from math import cos, pi, sin
from pathlib import Path
import os

import bpy
from mathutils import Vector

MODEL = Path(__file__).resolve().parents[1]


def finish(name, color, metal=0., roughness=.46, *, alpha=1., light=0., coat=0.):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, alpha)
    shader = mat.node_tree.nodes['Principled BSDF']
    values = {'Base Color': (*color, 1), 'Metallic': metal, 'Roughness': roughness,
              'Coat Weight': coat, 'Coat Roughness': .19, 'Alpha': alpha,
              'Emission Color': (*color, 1), 'Emission Strength': light}
    for key, value in values.items():
        shader.inputs[key].default_value = value
    if alpha < 1:
        mat.surface_render_method = 'BLENDED'
        mat.use_transparency_overlap = False
    return mat


def pivot(name, position, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location, obj.parent, obj.empty_display_size = position, parent, .1
    return obj


def project_uv(mesh, scale=1.8):
    """Metre-scaled planar unwrap. Keep original UV layers on appended architecture."""
    if mesh.uv_layers:
        return
    uv = mesh.uv_layers.new(name='WorkshopUV')
    for face in mesh.polygons:
        normal = face.normal
        axis = max(range(3), key=lambda i: abs(normal[i]))
        u, v = ((1, 2), (0, 2), (0, 1))[axis]
        flip = -1 if normal[axis] * (-1 if axis == 1 else 1) < 0 else 1
        for i in face.loop_indices:
            pt = mesh.vertices[mesh.loops[i].vertex_index].co
            uv.data[i].uv = (.5 + flip * pt[u] / scale, .5 + pt[v] / scale)


def part(name, verts, faces, position, material, radius=0., parent=None, segments=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location, obj.parent = position, parent
    if material:
        mesh.materials.append(material)
    if radius:
        fillet = obj.modifiers.new('折边圆角', 'BEVEL')
        fillet.width = radius
        fillet.segments = segments or (3 if radius > .02 else 2 if radius > .006 else 1)
        fillet.harden_normals = True
        fillet.affect = 'EDGES'
        fillet.limit_method = 'ANGLE'
        weighted = obj.modifiers.new('面加权法线', 'WEIGHTED_NORMAL')
        weighted.keep_sharp = True
    return obj


def box(name, dims, position, material, radius=.018, parent=None, *, segments=None):
    coords = [(x * dims[0]/2, y * dims[1]/2, z * dims[2]/2)
              for z in (-1, 1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return part(name, coords, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
                                (2, 3, 7, 6), (3, 0, 4, 7)], position, material,
                min(radius, min(dims)*.47), parent, segments)


def cylinder(name, radius, depth, position, material, axis='z', parent=None, sides=24, bevel=True):
    coords = [(radius*cos(i*2*pi/sides), radius*sin(i*2*pi/sides), z)
              for z in (-depth/2, depth/2) for i in range(sides)]
    faces = [tuple(reversed(range(sides))), tuple(range(sides, 2*sides))]
    faces += [(i, (i+1) % sides, (i+1) % sides+sides, i+sides) for i in range(sides)]
    obj = part(name, coords, faces, position, material,
               min(radius*.11, depth*.25, .008) if bevel else 0, parent, 1)
    obj.rotation_euler = {'x': (0, pi/2, 0), 'y': (pi/2, 0, 0), 'z': (0, 0, 0)}[axis]
    for face in obj.data.polygons:
        face.use_smooth = len(face.vertices) == 4 and sides > 8
    return obj


def rod(name, start, end, radius, material, parent=None, sides=10):
    a, b = Vector(start), Vector(end)
    axis = b - a
    obj = cylinder(name, radius, axis.length, (a+b)*.5, material, 'z', parent, sides, False)
    obj.rotation_euler = axis.to_track_quat('Z', 'Y').to_euler()
    return obj


def label(name, text, position, size, material, *, turn=0., parent=None, tilt=pi/2):
    obj = bpy.data.objects.new(name, bpy.data.curves.new(name, 'FONT'))
    bpy.context.collection.objects.link(obj)
    font_path = Path(os.environ.get('BLENDER_CJK_FONT', 'C:/Windows/Fonts/simhei.ttf'))
    if not font_path.is_file():
        raise RuntimeError('Set BLENDER_CJK_FONT to a Chinese TrueType font.')
    curve = obj.data
    curve.font = bpy.data.fonts.load(str(font_path), check_existing=True)
    curve.body, curve.size, curve.align_x = text, size, 'CENTER'
    curve.space_character, curve.resolution_u = 1.04, 3
    obj.location, obj.rotation_euler = position, (tilt, 0, turn)
    obj.parent = parent
    curve.materials.append(material)
    obj['decal'] = True
    return obj


def profile(name, width, outline, material, radius=0., *, x=0., parent=None):
    """Extrude an anticlockwise YZ section down the vehicle's lateral axis."""
    verts = [(side * width/2, y, z) for side in (-1, 1) for y, z in outline]
    n = len(outline)
    faces = [tuple(reversed(range(n))), tuple(range(n, 2*n))]
    faces += [(i, (i+1) % n, n + (i+1) % n, n + i) for i in range(n)]
    return part(name, verts, faces, (x, 0, 0), material, radius, parent)


def cut(panel, tool, name):
    """Apply the stamping before the editable bevel and weighted normal stack."""
    cutter = panel.modifiers.new(name, 'BOOLEAN')
    cutter.operation, cutter.object = 'DIFFERENCE', tool
    bpy.context.view_layer.objects.active = panel
    bpy.ops.object.modifier_move_to_index(modifier=cutter.name, index=0)
    bpy.ops.object.modifier_apply(modifier=cutter.name)
    bpy.data.objects.remove(tool, do_unlink=True)
