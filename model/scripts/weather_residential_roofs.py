"""Weather only existing residential roof surfaces. Work in each block's local axes."""
from math import cos, sin, tau
from pathlib import Path
from courtyard_mesh import mat, Batch


def _buildings(scene):
    for obj in scene.objects:
        if obj.type == 'EMPTY' and obj.name.startswith(('01_', '02_', '04_', '05_')):
            if any(o.name.startswith('Overhanging concrete cornice') for o in obj.children_recursive):
                yield obj


def extract_roof_sources(scene, cache):
    """Call on the source blend, run bake_residential_roofs.py <cache>, then weather_roofs."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    for owner in _buildings(scene):
        me = next(o.data for o in owner.children_recursive if o.name.startswith('Overhanging concrete cornice'))
        m = next(m for m in me.materials if m and m.name.startswith('屋面修订 · deck'))
        img = m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
        (cache / ('roof-old-' + owner.name[:2] + '.jpg')).write_bytes(img.packed_file.data)


def _flashing(batch, point, radius, material):
    # Open collar, coved into a low pitch pocket. Fold the upper lip into the pipe.
    x, y, z = point
    rings = []
    for excess, h in ((.126, -.002), (.116, .012), (.064, .023), (.032, .043),
                      (.017, .077), (.013, .115), (.007, .122), (-.004, .122)):
        row = []
        for j in range(32):
            t = tau*j/32
            dr = excess * (.026 * sin(t*4 + x) + .019 * cos(9*t+y))
            r = radius + excess + dr
            row.append((x+r*cos(t), y+r*sin(t), z+h+.003*h*sin(3*t)))
        rings.append(row)
    for a, b in zip(rings, rings[1:]):
        for j in range(len(a)):
            k = (j+1) % len(a)
            batch.face([a[j], a[k], b[k], b[j]], material)


def _base(batch, bounds, doors, material):
    # Build shallow coves, mitered at corners. Interrupt each at the actual stair door.
    xmin, ymin, z = bounds[0]
    xmax, ymax, _ = bounds[1]
    corners = [(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax)]
    for i, start in enumerate(corners):
        end = corners[(i+1)%4]
        axis = i % 2
        col = 1-axis
        sign = 1 if end[axis] > start[axis] else -1
        length = abs(end[axis]-start[axis])
        intervals = [(0, length)]
        for low, high in doors:
            if not (low[col]-.025 <= start[col] <= high[col]+.025):
                continue
            a, b = sorted([(p[axis]-start[axis])*sign for p in [low, high]])
            if a > .04 and b < length-.04:
                intervals = [(0, a-.025), (b+.025, length)]

        def row(t):
            pts = []
            for inset, h in ((.096, -.002), (.087, .009), (.042, .025), (.013, .057),
                             (.008, .112), (.006, .131), (-.004, .134)):
                p = list(start)
                p[axis] += sign*(t + (inset if t == length else -inset if t == 0 else 0))
                p[col] += (1 if axis else -1)*sign*inset
                # Evaluate weathered edge height in XY so the two walls meet exactly at the miter.
                s = p[0] + p[1]
                pts.append((*p, z+h*(1+.039*sin(4.9*s+xmin)+.015*sin(21*s))))
            return pts
        for a, b in intervals:
            n = max(1, round((b-a)*5))
            rows = [row(a)] + [row(a+(b-a)*j/n) for j in range(1,n)] + [row(b)]
            for r, s in zip(rows, rows[1:]):
                for j in range(len(r)-1):
                    batch.face([r[j], s[j], s[j+1], r[j+1]], material)
            if a>0:
                batch.face(rows[0]+[(*rows[0][-1][:2],z-.002)], material)
            if b<length:
                batch.face(list(reversed(rows[-1]+[(*rows[-1][-1][:2],z-.002)])), material)


def weather_roofs(scene, cache):
    cache = Path(cache)
    def surf(key, title, color):
        base='roof-'+key
        return mat('屋面风化 · '+title, color, .8, tex=cache/(base+'.jpg'),
                   normal=cache/(base+'-n.jpg'), rt=cache/(base+'-r.jpg'))

    wall = surf('wall', '水泥立面与檐下径流', '847d70')
    cap = surf('cap', '压顶砂浆旧化', '89857b')
    tar = surf('tar', '管脚与墙根防水翻边', '56544d')
    count = 0
    for building in list(_buildings(scene)):
        number = building.name[:2]
        deck = surf('deck-'+number, number+'号楼屋面沉积与旧补缝', '948e82')
        inv = building.matrix_world.inverted()
        batch = Batch()
        rooms, doors, vents, decks = [], [], 0, 0
        for obj in building.children_recursive:
            if obj.type != 'MESH' or not obj.name.startswith(('Overhanging concrete cornice', 'Parapet',
                    'Stair enclosure', 'Cap slab', 'Cap upstand', 'Vent pipe', 'Service door')):
                continue
            a = inv @ obj.matrix_world
            normal = a.to_3x3().inverted().transposed()
            me = obj.data
            coords = [a @ v.co for v in me.vertices]
            lo, hi = [tuple(f(p[i] for p in coords) for i in range(3)) for f in (min, max)]
            if obj.name.startswith('Service door'):
                doors.append((lo,hi))
                continue
            if obj.name.startswith('Vent pipe'):
                coll = obj.users_collection[0]
                for f in me.polygons:
                    centre = a @ f.center
                    if len(f.vertices)>6 and abs(centre.z-lo[2])<.001:
                        r = max((coords[j]-centre).xy.length for j in f.vertices)
                        _flashing(batch, centre, r, tar.name)
                        vents += 1
                continue
            if obj.name.startswith('Stair enclosure'):
                rooms.append((lo,hi))
            if me.users > 1:
                obj.data = me = me.copy()
            uv = me.uv_layers.active or me.uv_layers.new()
            slots = {}
            offset = .237*int(number)+.13*lo[0]+.07*lo[1]
            for f in me.polygons:
                old = me.materials[f.material_index].name
                if 'brick' in old:
                    continue
                n = (normal @ f.normal).normalized()
                # Preserve the original deck registration, including bevels.
                if old.startswith('屋面修订 · deck'):
                    new = deck
                    decks += 1
                else:
                    new = cap if abs(n.z)>.68 else wall
                    for idx in f.loop_indices:
                        x,y,z = coords[me.loops[idx].vertex_index]
                        if new == cap:
                            uv.data[idx].uv = (x/6.7+offset, y/2.6+offset)
                        else:
                            u = x if abs(n.y)>abs(n.x) else y
                            uv.data[idx].uv = (u/8.6+offset, .008+.984*(z-lo[2])/(hi[2]-lo[2]))
                if new.name not in slots:
                    slots[new.name] = len(me.materials)
                    me.materials.append(new)
                f.material_index = slots[new.name]
            me.update()
        for room in rooms:
            _base(batch, room, doors, tar.name)
        assert decks and len(rooms)==(2 if number=='05' else 1) and vents==(4 if number=='05' else 1), (number,decks,len(rooms),vents)
        ob = batch.build(number+'号楼 · 管根与机房卷材泛水', coll)
        ob.parent = building
        print('ROOF', number, 'deck polygons', decks, 'rooms', len(rooms), 'vents', vents, flush=True)
        count += 1
    assert count == 4, count
    scene.view_layers[0].update()
