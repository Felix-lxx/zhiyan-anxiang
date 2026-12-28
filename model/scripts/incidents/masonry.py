"""Construct closed, chipped masonry and slab sections around the exact GLB openings."""
import numpy as np
import shapely as sh
from scipy.spatial import cKDTree

from rig_mesh import RigidMesh, decode

PLASTER = "Section · cement"
CORE = "Section · aggregate"
STEEL = "Section · rebar"


def split_surface(bounds, anchors, random, budget, radius):
    """A shared rough edge on both sides of each crack, with a clear area
    around the original openings. Retain a single support for each casing."""
    xmin, ymin, xmax, ymax = bounds
    seeds = []
    reserved = []
    for hole in anchors:
        a, b, c, d = hole.bounds
        seeds.append([(a+c)/2+random.uniform(-.17, .17), (b+d)/2+random.uniform(-.11, .11)])
        reserved.append(hole.buffer(.093, join_style="mitre"))
    keep = sh.union_all(reserved)
    for _ in range(450):
        if len(seeds) >= budget:
            break
        p = random.uniform([xmin+.22, ymin+.22], [xmax-.22, ymax-.22])
        if keep.distance(sh.Point(p)) < .32 or any(np.linalg.norm(p-s) < radius for s in seeds):
            continue
        seeds.append(p)
    tiles = sh.voronoi_polygons(sh.MultiPoint(seeds), extend_to=sh.box(xmin-2, ymin-2, xmax+2, ymax+2),
                                ordered=True)
    perimeter = sh.box(*bounds)
    phase = random.random() * 10
    # Two shears preserve the shared boundary. Short angular facets model
    # spalling through brick and mortar rather than a laser-straight saw cut.
    def jagged(p):
        x, y = p[:, 0], p[:, 1]
        x = x + .126*np.sin(y*3.7+phase) + .054*np.cos(11.31*y) + .023*np.sin(29.5*y)
        y = y + .138*np.sin(x*3.3+phase) + .047*np.sin(12.3*x) + .025*np.cos(x*19.)
        return np.column_stack([x, y])

    pieces = []
    for i, tile in enumerate(tiles.geoms):
        poly = sh.transform(tile.segmentize(.148), jagged).buffer(0)
        poly = poly.difference(keep)
        if i < len(reserved):
            poly = poly.union(reserved[i])
        poly = sh.set_precision(poly.intersection(perimeter), .0001)
        pieces.append(poly)
    return pieces


def triangles(surface):
    if surface.is_empty:
        return np.empty((0, 3, 2))
    faces = sh.get_parts(sh.constrained_delaunay_triangles(surface))
    return sh.get_coordinates(faces).reshape(-1, 4, 2)[:, :3]


def skin(mesh, name, tri, bone, tone, projection, direction):
    """Add flat faces, respecting normals on both sunlit and shadow sides."""
    p = np.array(tri).reshape(-1, 3, 3)
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    flip = n @ direction < 0 if direction is not None else np.zeros(len(p), dtype=bool)
    p[flip] = p[flip, ::-1]
    n[flip] *= -1
    verts = p.reshape(-1, 3)
    uv = projection(verts)
    colors = np.repeat(np.broadcast_to(tone, (len(p), 3)), 3, axis=0)
    mesh.add(name, np.column_stack((verts, np.repeat(n, 3, axis=0), uv)),
             np.arange(len(verts)).reshape(-1, 3), bone, colors)


def lift(v, axes, distance):
    result = np.zeros((*v.shape[:-1], 3))
    result[..., list(axes)] = v
    result[..., 3-sum(axes)] = distance
    return result


def split_faces(mesh, name, original, axes, cells, bones):
    """Intersect each mapped triangle in its own plane and preserve its UVs
    and normals through barycentric interpolation (including the rear render)."""
    search = sh.STRtree(cells)
    for tri in original:
        flat = tri[:, axes]
        x, y = flat[1] - flat[0]
        u, v = flat[2] - flat[0]
        if abs(x*v-y*u) < 1.e-9:
            continue
        basis = np.linalg.inv(np.column_stack((flat, np.ones(3)))) @ tri
        face = sh.Polygon(flat)
        for i in search.query(face):
            clip = face.intersection(cells[i])
            if clip.area <= 1.e-8:
                continue
            cut = triangles(clip).reshape(-1, 2)
            if not len(cut):
                continue
            vertices = np.column_stack((cut, np.ones(len(cut)))) @ basis
            indices = np.arange(len(cut)).reshape(-1, 3)
            a, b, c = vertices[indices[0], :3]
            if (np.cross(b-a, c-a) @ tri[0, 3:6]) < 0:
                indices = indices[:, ::-1]
            mesh.add(name, vertices, indices, bones[i])


def panel(mesh, shape, axes, distance, depth, tag, random, outer=True):
    """Extrude the polygon, including window reveals. The joint controls the
    surface, aggregate, jambs and rear face as a single rigid piece."""
    dimension = 3-sum(axes)
    out = np.eye(3)[dimension] * np.sign(depth)
    border = np.array(shape.convex_hull.simplify(.105).exterior.coords)[:-1]
    rim = lift(border, axes, distance)
    hull = np.vstack((rim, rim-out*abs(depth)))
    bone = mesh.body(tag, hull, area=shape.area, normal=out.tolist(), depth=abs(depth))
    cap = triangles(shape)
    def uv(p):
        return p[:, axes] * .29
    shade = random.uniform(.69, .96)
    if outer:
        skin(mesh, PLASTER, lift(cap, axes, distance), bone, shade, uv, out)
    skin(mesh, PLASTER, lift(cap, axes, distance-depth), bone,
         shade*(.45 if tag == "wall" else .57), uv, -out)
    for poly in sh.get_parts(shape):
        if poly.geom_type != "Polygon":
            continue
        for line in [poly.exterior, *poly.interiors]:
            p = lift(np.array(line.coords), axes, distance)
            inside = p - out*abs(depth)
            # The rough central core recedes by a different amount at each
            # edge, exposing a rim of pale plaster against the dark masonry.
            centre = hull.mean(axis=0)
            grain = random.uniform(.004, .026, (len(p), 1))
            grain[-1] = grain[0]
            lip = p - out*min(.022, abs(depth)*.17)
            middle = p*.51 + inside*.49
            middle += (centre-middle) * grain
            def edge_uv(pos):
                return np.column_stack(((pos[:, axes[0]] + pos[:, axes[1]])*.74,
                                        pos[:, dimension]*2.5))
            for start, end, tint in [(p, lip, [.82, .77, .69]), (lip, middle, [.53, .35, .25]),
                                     (middle, inside, [.40, .27, .19])]:
                t = np.vstack((np.stack((start[:-1], start[1:], end[:-1]), 1),
                               np.stack((end[:-1], start[1:], end[1:]), 1)))
                color = tint if tag == "wall" else [.50, .46, .42]
                noise = random.uniform(.54, 1., (len(t)//2, 1))
                skin(mesh, CORE, t, bone, color*np.vstack((noise, noise)), edge_uv, None)
    return bone


def casing(mesh, material, triangles_in, axes, side, rng, windows, bays):
    flat = triangles_in[:, :, axes]
    plane = sh.union_all(sh.polygons(flat))
    wall = max(sh.get_parts(plane), key=lambda p: p.area)
    holes = [sh.Polygon(ring) for ring in wall.interiors if sh.Polygon(ring).area > .19]
    holes.sort(key=lambda h: (round(h.centroid.y, 1), h.centroid.x))
    cells = split_surface(wall.bounds, holes, rng, round(wall.envelope.area/5.2), 1.43)
    distance = triangles_in[:, :, 3-sum(axes)].mean()
    bones = []
    for i, cell in enumerate(cells):
        face = cell.intersection(plane)
        if face.area < .001:
            raise ValueError(f"{material}: empty cell {i}")
        bone = panel(mesh, face, axes, distance, side*.256, "wall", rng, outer=False)
        bones.append(bone)
        bays.append((mesh.bodies[bone]["centre"], bone))
        if i < len(holes):
            windows.append((lift(np.array(holes[i].centroid.coords)[0], axes, distance), bone))
    split_faces(mesh, material, triangles_in, axes, cells, bones)


def attachments(mesh, source, random):
    """Separate the compressors from their brackets and the stair enclosure
    from its supporting roof. They have their own mass and collision hulls."""
    verts, faces = source["Detail • enamel"]
    pts = verts[faces, :3].mean(axis=1)
    anchors = []
    for p in pts:
        if all(np.linalg.norm(np.mean(group, axis=0)-p) > 1.11 for group in anchors):
            anchors.append([])
        min(anchors, key=lambda g: np.linalg.norm(np.mean(g, axis=0)-p) if g else 1.11).append(p)
    axes = np.array([[a, b, c] for a in (-1., 1.) for b in (-1., 1.) for c in (-1., 1.)])
    compressors = []
    for group in anchors:
        p = np.mean(group, 0)
        side = abs(p[2]) < 1.5
        normal = np.zeros(3)
        normal[0 if side else 2] = np.sign(p[0 if side else 2])
        centre = p-normal*.146
        half = [.146, .32, .44] if side else [.44, .32, .146]
        bone = mesh.body("air", centre + axes*half, normal=normal.tolist(), area=.22)
        compressors.append((centre, bone))
    # Rooftop stairwell walls, side walls and cap remain substantial, but
    # separate from one another when the deck folds.
    huts = []
    v, _ = next(group for key, group in source.items() if key.endswith(" hut"))
    for sign in ([-1, 1] if np.ptp(v[:, 0]) > 6 else [0]):
        points = v[v[:, 0]*sign > 0, :3] if sign else v[:, :3]
        lo, hi = points.min(axis=0), points.max(axis=0)
        mid, half = (lo+hi)/2, (hi-lo)/2
        for axis, side in [(0, -1), (0, 1), (2, -1), (2, 1), (1, 1)]:
            out = np.eye(3)[axis] * side
            span = half.copy()
            span[axis] = .115
            centre = mid + out*(half[axis]-.115)
            bone = mesh.body("hut", centre+axes*span, normal=out.tolist(), area=3.6)
            huts.append((centre, bone))
    return compressors, huts


def detail_mesh(mesh, source, windows, bays, rooftop, air, huts, half):
    """Fixtures stay with their host, never interpolate across different joints.
    The few long pipes and copings are physically cut before binding."""
    def nearest(groups):
        points, owners = zip(*groups)
        tree = cKDTree(points)
        bone = np.array(owners)
        return lambda c: (tree.query(c)[0], bone[tree.query(c)[1]])
    window, house, deck, cooler, hatch = map(nearest, [windows, bays, rooftop, air, huts])
    for name, (vertices, index) in source.items():
        if "wall-" in name or "风化抹灰" in name or "deck" in name:
            continue
        cell = name.partition(" • ")[-1]
        air_only = cell in {"enamel", "cover", "fin", "serial", "insulation", "valve", "bracket", "wire"}
        glazing = (cell.startswith("curtain") or cell in {"glazing", "alloy", "hooding", "cement", "crossrail",
                                                         "weldscan", "steel"} or name.startswith("frame"))
        triangles_in = vertices[index]
        if not glazing and not air_only and np.ptp(triangles_in[:, :, :3], axis=1).max() > 2.14:
            triangles_in = segment(triangles_in, half)
        centre = triangles_in[:, :, :3].mean(axis=1)
        h = centre[:, 1]
        if air_only:
            owner = cooler(centre)[1]
        elif glazing:
            owner = window(centre)[1]
        else:
            owner = house(centre)[1]
            gap, unit = cooler(centre)
            access, door = hatch(centre)
            if cell in {"rubber", "iron", "castfront", "topdust"} or name.startswith(("iron", "背墙")):
                owner = np.where(gap < .83, unit, owner)
            owner = np.where(h >= 14.57, deck(centre)[1], owner)
            owner = np.where((h >= 15.17) & (access < 1.97), door, owner)
            owner = np.where(h < .078, 0, owner)
        # Deduplicate within a single body only.
        raw = np.column_stack((triangles_in.reshape(-1, 8), owner.repeat(3)))
        unique, inverse = np.unique(raw, axis=0, return_inverse=True)
        mesh.add(name, unique[:, :8], inverse.reshape(-1, 3), unique[:, 8].astype(int))


def segment(tris, half):
    """Split narrow strips and pipes before binding, avoiding long overhangs."""
    fixed = np.ptp(tris[:, :, :3], axis=1).max(axis=1) < 2.14
    out = list(tris[fixed])
    cuts = [(0, x) for x in np.arange(-half+2., half, 2.32)]
    cuts += [(1, y) for y in [3.18, 6.04, 8.87, 11.76, 14.61, 15.36, 17.21]]
    cuts += [(2, z) for z in [-2.3, .03, 2.54]]
    for tri in tris[~fixed]:
        if tri[:, 1].max() < .08:
            out.append(tri)
            continue
        polys = [list(tri)]
        for axis, value in cuts:
            if tri[:, axis].max() <= value or tri[:, axis].min() >= value:
                continue
            split = []
            for poly in polys:
                a, b = [], []
                for i, u in enumerate(poly):
                    v = poly[i-1]
                    if (u[axis] < value) != (v[axis] < value):
                        hit = v+(u-v)*((value-v[axis])/(u[axis]-v[axis]))
                        a.append(hit)
                        b.append(hit)
                    (a if u[axis] < value else b).append(u)
                split.extend(p for p in (a, b) if len(p) >= 3)
            polys = split
        for p in polys:
            out.extend([p[0], p[i-1], p[i]] for i in range(2, len(p)))
    return np.array(out)


def build(variant):
    original = decode(variant)
    rng = np.random.default_rng(6719+int(variant[-1]))
    mesh = RigidMesh()
    windows, bays, roof = [], [], []
    for name, (v, ix) in original.items():
        if "wall-" in name and name.endswith("-0"):
            half, depth = abs(v[:, 0]).max(), v[0, 2]
            casing(mesh, name, v[ix], (0, 1), 1, rng, windows, bays)
        elif "wall-" in name and name.endswith("-1"):
            for sign in (-1, 1):
                casing(mesh, name, v[ix[v[ix[:, 0], 0]*sign > 0]], (2, 1), sign, rng, windows, bays)
        elif "风化抹灰" in name:
            casing(mesh, name, v[ix], (0, 1), -1, rng, windows, bays)
    name, (v, ix) = next((k, p) for k, p in original.items() if "deck" in k)
    for level in [3.24, 6.09, 8.96, 11.85, v[:, 1].max()]:
        top = level > 14
        a, b = (abs(v[:, 0]).max(), abs(v[:, 2]).max()) if top else (half-.22, depth-.22)
        cells = split_surface((-a, -b, a, b), [], rng, round(a*b*.33)+2, 2.46)
        bones = []
        for shape in cells:
            bone = panel(mesh, shape, (0, 2), level, .26 if top else .197, "roof" if top else "floor",
                         rng, outer=not top)
            bones.append(bone)
            if top:
                roof.append((mesh.bodies[bone]["centre"], bone))
        if top:
            split_faces(mesh, name, v[ix], (0, 2), cells, bones)
    compressors, huts = attachments(mesh, original, rng)
    detail_mesh(mesh, original, windows, bays, roof, compressors, huts, half)
    return mesh
