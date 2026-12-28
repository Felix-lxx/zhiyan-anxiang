"""Small, metre-based mesh batches for the outdoor exercise. Blender 5.x."""
from math import tau, sin, cos, sqrt
from pathlib import Path
from collections import defaultdict

import bpy
import bmesh
from mathutils import Vector as V, Euler, Matrix
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[3]
SURFACES = ROOT / "frontend/public/assets/surfaces"


def contact_shading(group, distance, samples=18):
    """Bake short-range contact between rubble pieces to GLB vertex colours.

    All incident geometry is already in group coordinates. This keeps the
    bake independent of the studio rig, the sun and the viewing direction.
    The .blend studio uses Cycles' own occlusion for the rendered previews.
    """
    vertices, faces = [], []
    for obj in group.objects:
        mesh = obj.data
        offset = len(vertices)
        vertices.extend(obj.matrix_world @ point.co for point in mesh.vertices)
        faces.extend(tuple(i+offset for i in poly.vertices) for poly in mesh.polygons)
    extent = max(max(abs(v.x),abs(v.y)) for v in vertices) + distance
    floor = len(vertices)
    vertices.extend([(-extent,-extent,0), (extent,-extent,0), (extent,extent,0), (-extent,extent,0)])
    faces.append((floor, floor+1, floor+2, floor+3))
    bvh = BVHTree.FromPolygons(vertices, faces)
    probes = []
    for j in range(samples):
        radius = sqrt((j+.5)/samples)
        theta = j*2.39996323
        probes.append(V((radius*cos(theta),radius*sin(theta),sqrt(1-radius**2))))
    for obj in group.objects:
        mesh = obj.data
        layer = mesh.color_attributes.new(name='Contact', type='BYTE_COLOR', domain='CORNER')
        mesh.color_attributes.active_color = layer
        offset = distance*.006
        normal_matrix = obj.matrix_world.to_3x3().inverted().transposed()
        for face in mesh.polygons:
            normal = (normal_matrix @ face.normal).normalized()
            if normal.length_squared < .1:
                for i in face.loop_indices:
                    layer.data[i].color = (1,1,1,1)
                continue
            centre = obj.matrix_world @ face.center
            orientation = normal.to_track_quat('Z','Y')
            rays = [orientation @ p for p in probes]
            for i in face.loop_indices:
                point = obj.matrix_world @ mesh.vertices[mesh.loops[i].vertex_index].co
                origin = point.lerp(centre,.085)+normal*offset
                blockage = 0
                for ray in rays:
                    hit = bvh.ray_cast(origin,ray,distance)[3]
                    if hit is not None:
                        blockage += 1-hit/distance
                shade = .19+.81*(1-blockage/samples)**1.73
                layer.data[i].color = (shade,shade,shade,1)


def material(name, rgb, rough=.76, metal=0, surface=None, metres=2.5):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1)
    mat["tile_m"] = metres
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bs = nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*rgb, 1)
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    if surface:
        def texture(kind, y):
            n = nodes.new('ShaderNodeTexImage')
            n.image = bpy.data.images.load(str(SURFACES / f"{surface}_{kind}_1k.jpg"), check_existing=True)
            if kind != "diff":
                n.image.colorspace_settings.name = "Non-Color"
            n.location = (-910, y)
            return n.outputs[0]
        color = texture('diff', 360)
        if min(rgb) < .999:
            tint = nodes.new('ShaderNodeMixRGB')
            tint.blend_type = 'MULTIPLY'
            tint.location = (-485, 350)
            tint.inputs[0].default_value = 1.0
            tint.inputs[2].default_value = (*rgb, 1)
            links.new(color, tint.inputs[1])
            color = tint.outputs[0]
        links.new(color, bs.inputs['Base Color'])
        normal = nodes.new('ShaderNodeNormalMap')
        normal.location = (-450, -135)
        normal.inputs['Strength'].default_value = .68
        links.new(texture("nor_gl", -120), normal.inputs['Color'])
        links.new(normal.outputs[0], bs.inputs['Normal'])
    return mat


class Shapes:
    """Batch by moving component, with one primitive per finish after export."""

    def __init__(self, name):
        self.name = name
        self.groups = defaultdict(list)
        self.part = name
        self.transform = Matrix.Identity(4)

    def frame(self, position=(0, 0, 0), rotation=(0, 0, 0)):
        self.transform = Matrix.Translation(position) @ Euler(rotation).to_matrix().to_4x4()

    def geometry(self, points, faces, finish, bevel=0):
        self.groups[self.part].append(([self.transform @ V(v) for v in points], faces, finish, bevel))

    def extrude(self, outline, z0, z1, finish, bevel=0, centre=(0, 0, 0), angles=(0, 0, 0)):
        rot, c = Euler(angles).to_matrix(), V(centre)
        n = len(outline)
        points = [c + rot @ V((x, y, z)) for z in (z0, z1) for x, y in outline]
        faces = [list(reversed(range(n))), list(range(n, 2*n))]
        faces.extend((k, (k+1) % n, (k+1) % n+n, k+n) for k in range(n))
        self.geometry(points, faces, finish, bevel)

    def box(self, c, size, finish, angles=(0, 0, 0), bevel=.009):
        x, y, z = (v/2 for v in size)
        self.extrude([(-x, -y), (x, -y), (x, y), (-x, y)], -z, z, finish, min(bevel, x*.4, y*.4, z*.4), c, angles)

    def bar(self, start, end, r, finish, r2=None, n=10):
        a, b = V(start), V(end)
        rot = (b-a).to_track_quat('Z', 'Y').to_matrix()
        circle = [rot @ V((cos(tau*i/n), sin(tau*i/n), 0)) for i in range(n)]
        points = [a+v*r for v in circle] + [b+v*(r2 if r2 is not None else r) for v in circle]
        faces = [list(reversed(range(n))), list(range(n, 2*n))]
        faces.extend((k, (k+1) % n, (k+1) % n+n, k+n) for k in range(n))
        self.geometry(points, faces, finish)

    def wire(self, path, r, finish, n=7):
        """Continuous tube along a polyline, end caps at the actual breaks."""
        points, faces = [], [list(reversed(range(n)))]
        path = [V(p) for p in path]
        u = None
        for i, c in enumerate(path):
            tangent = (path[min(len(path)-1, i+1)]-path[max(0, i-1)]).normalized()
            if u is None:
                u = tangent.orthogonal().normalized()
            v = tangent.cross(u).normalized()
            u = v.cross(tangent).normalized()
            for j in range(n):
                points.append(c + (u*cos(tau*j/n)+v*sin(tau*j/n))*r)
                if i > 0:
                    k, m = n*i+j, n*i+(j+1) % n
                    faces.append((k-n, m-n, m, k))
        faces.append(list(range(len(points)-n, len(points))))
        self.geometry(points, faces, finish)

    def finish(self):
        """Add restrained bevels where specified, then planar UVs at real-world scale."""
        group = bpy.data.collections.new(self.name + ' • asset')
        bpy.context.scene.collection.children.link(group)
        for part, parts in self.groups.items():
            finishes = []
            bm = bmesh.new()
            rounds = defaultdict(list)
            for points, faces, mat, bevel in parts:
                if mat not in finishes:
                    finishes.append(mat)
                verts = [bm.verts.new(v) for v in points]
                for indices in faces:
                    face = bm.faces.new([verts[i] for i in indices])
                    face.material_index = finishes.index(mat)
                if bevel:
                    rounds[round(bevel, 4)].extend(verts)
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            for radius, verts in rounds.items():
                if radius <= 0:
                    continue
                edges = list({e for v in verts for e in v.link_edges})
                bmesh.ops.bevel(bm, geom=verts+edges, offset=radius, segments=1, affect='EDGES', clamp_overlap=True)
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts)>4])
            bm.normal_update()
            uv = bm.loops.layers.uv.new('UVMap')
            for face in bm.faces:
                axis = max(range(3), key=lambda i: abs(face.normal[i]))
                i, j = [(1, 2), (0, 2), (0, 1)][axis]
                size = finishes[face.material_index]["tile_m"]
                for loop in face.loops:
                    co = loop.vert.co
                    loop[uv].uv = (co[i]/size, co[j]/size)
            mesh = bpy.data.meshes.new(part)
            for mat in finishes:
                mesh.materials.append(mat)
            bm.to_mesh(mesh)
            bm.free()
            obj = bpy.data.objects.new(part, mesh)
            group.objects.link(obj)
        bpy.context.view_layer.update()
        return group
