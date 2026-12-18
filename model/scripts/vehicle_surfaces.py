"""Closed sheet metal stampings, curved seals, lamp lenses and turned parts."""
from math import pi, sin, cos, sqrt

import bmesh
import bpy
from mathutils import Vector

from response_parts import part, label


def smooth(obj, angle=.69):
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = e.is_manifold and e.calc_face_angle() < angle
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj


def loft(name, rings, material, *, parent=None, rounded=True, loop=False, angle=.69):
    """Join equal-count, explicit cross sections. Rings exclude the closing vertex."""
    count = len(rings[0])
    assert all(len(section)==count for section in rings)
    faces = []
    for i in range(len(rings) if loop else len(rings)-1):
        a, b = count*i, count*((i+1)%len(rings))
        for j in range(count):
            k = (j+1)%count
            faces.append((a+j,a+k,b+k,b+j))
    if not loop:
        a = (len(rings)-1)*count
        faces += [tuple(reversed(range(count))),tuple(range(a,a+count))]
    obj = part(name,[v for ring in rings for v in ring],faces,(0,0,0),material,parent=parent)
    return smooth(obj,angle if rounded else 0.)


def corner_path(points, radius=.03, n=5):
    """Quadratic corner fillets in the panel's parameter plane."""
    curve = []
    points = [Vector(p) for p in points]
    for a,b,c in zip(points[-1:]+points[:-1],points,points[1:]+points[:1]):
        r = min(radius,.46*(a-b).length,.46*(c-b).length)
        start,end = b+(a-b).normalized()*r,b+(c-b).normalized()*r
        for i in range(n+1):
            t = i/n
            curve.append(start*(1-t)**2 + b*2*t*(1-t) + end*t*t)
    return curve


def path(name, points, radius, material, *, closed=False, parent=None, sides=7):
    """A continuous swept cross-section avoids beads where the weatherstrip turns."""
    pts = [Vector(pt) for pt in points]
    rings,axis = [],None
    for i,center in enumerate(pts):
        prev = pts[i-1] if closed or i>0 else center
        nxt = pts[(i+1)%len(pts)] if closed or i+1<len(pts) else center
        tangent = ((center-prev).normalized() + (nxt-center).normalized()).normalized()
        if axis is None:
            axis = min((Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))),key=lambda v:abs(tangent.dot(v)))
        up = axis.cross(tangent).normalized()
        axis = tangent.cross(up).normalized()
        rings.append([center + (axis*cos(j*2*pi/sides)+up*sin(j*2*pi/sides))*radius for j in range(sides)])
    return loft(name,rings,material,parent=parent,loop=closed,angle=1.25)


def badge(name, outline, mapping, material, *, depth=.01, start=0., radius=.024, bevel=.012,
          parent=None, samples=4):
    """Convex, domed panel on a parametric surface, with a rolled perimeter."""
    boundary = corner_path(outline,radius,samples) if radius else [Vector(pt) for pt in outline]
    center = sum(boundary, Vector((0,0)))/len(boundary)
    def ring(k,d):
        return [mapping(*(center+(v-center)*k),d) for v in boundary]
    # Subdivide long edges to follow the support surface.
    expanded = []
    for a,b in zip(boundary,boundary[1:]+boundary[:1]):
        steps = int((a-b).length/.063)+1
        expanded.extend(a.lerp(b,i/steps) for i in range(steps))
    boundary=expanded
    rings = [ring(.994,start),ring(1.,start+depth*.42),ring(1.-bevel,start+depth)]
    if max((v-center).length for v in boundary)>.30:
        rings += [ring(.69,start+depth),ring(.34,start+depth)]
    count=len(boundary)
    verts = [p for section in rings for p in section]
    faces=[]
    for i in range(len(rings)-1):
        for j in range(count):
            k=(j+1)%count
            faces.append((i*count+j,i*count+k,(i+1)*count+k,(i+1)*count+j))
    for start_index,d in ((0,start),((len(rings)-1)*count,start+depth)):
        apex = len(verts)
        verts.append(mapping(*center,d))
        for j in range(count):
            faces.append((start_index+j, start_index+(j+1)%count, apex))
    return smooth(part(name,verts,faces,(0,0,0),material,parent=parent),.79)


def wrap_letters(name, text, position, size, mat, bend, *, turn=0., font=None, weight=0.):
    obj = label(name,text,position,size,mat,turn=turn)
    if font is not None:
        obj.data.font = bpy.data.fonts.load(str(font), check_existing=True)
    obj.data.offset=weight
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(obj,do_unlink=True)
    for v in mesh.vertices:
        v.co = bend(v.co.x, v.co.y)
    result = bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(result)
    result['decal']=True
    mesh.update()
    return result


def interpolate(z, pairs):
    if z <= pairs[0][0]:
        return pairs[0][1]
    for (a,va),(b,vb) in zip(pairs,pairs[1:]):
        if z<=b:
            return va+(vb-va)*(z-a)/(b-a)
    return pairs[-1][1]


NOSE = [( .33,2.431),(.397,2.486),(.476,2.53),(.583,2.55),(.682,2.538),(.757,2.518),
        (.864,2.48),(1.067,2.415),(1.119,2.38),(1.163,2.321),(1.208,2.23),
        (1.297,2.038),(1.39,1.819),(1.436,1.698),(1.464,1.59),(1.473,1.557)]
WIDTH = [(.33,.944),(.412,.987),(.554,1.008),(.95,1.017),(1.144,1.01),
         (1.19,1.007),(1.284,1.006),(1.409,.999),(1.473,.984)]


def front(x,z,d=0):
    """Front cap surface, swept farther back near the headlamps and the A-pillars."""
    w = interpolate(z,WIDTH)
    t = min(1.,abs(x)/w)
    c = max(0.,(t-.67)/.33)
    corner = .356*(1-sqrt(max(0.,1-c*c)))
    crown = .104*t**2 + corner
    crown *= 1-.63*min(1.,max(0.,(z-1.20)/.264))
    return (x,interpolate(z,NOSE) - crown + d,z)


def wind(u,v,d=0):
    half = .949-.097*v
    return (u*half,1.682-.853*v-.141*u*u*(1-.173*v)+d,1.408+.929*v+.021*u*u + d*.91)
