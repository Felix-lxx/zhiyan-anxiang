"""Shared plan-time building geometry in frozen scene coordinates."""
import heapq
import math


def building_obstacles(world):
    return [{key: obj[key] for key in ("x", "y", "width", "depth")}
            for obj in world.get("objects", []) if obj.get("type") == "building"]


def clear_segment(start, end, obstacles, clearance=0.):
    """Test the whole segment against expanded footprints, not just its endpoints."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    for box in obstacles:
        lo, hi = 0., 1.
        left, right = box["x"] - box["width"] / 2 - clearance, box["x"] + box["width"] / 2 + clearance
        top, bottom = box["y"] - box["depth"] / 2 - clearance, box["y"] + box["depth"] / 2 + clearance
        for p, q in ((-dx, start[0]-left), (dx, right-start[0]), (-dy, start[1]-top), (dy, bottom-start[1])):
            if abs(p) < 1e-9:
                if q < 0:
                    break
            elif p < 0:
                lo = max(lo, q/p)
            else:
                hi = min(hi, q/p)
            if lo > hi:
                break
        else:
            return False
    return True


def road_access_nodes(roads):
    """A point left on the editor canvas is not a street or a usable exit.

    Keep blocked links in the topology. A closure may strand the entrance or
    be reopened later; it must never create a new shortcut to a farther road.
    """
    attached = {node_id for edge in roads['edges']
                for node_id in (edge['start_node_id'], edge['end_node_id'])}
    return [node for node in roads['nodes'] if node['id'] in attached]


def assembly_exits(roads, *, preview=False):
    """Resolve the same two evacuation directions in the editor and the drill."""
    nodes = roads['nodes'] if preview and not roads['edges'] else road_access_nodes(roads)
    gates = sorted((n for n in nodes if n.get('is_exit')),
                   key=lambda n: (n['y'], n['x'], n['id']))
    return {'north': gates[0], 'south': gates[-1]} if gates else {}


def _crosses_street(a, b, segments):
    """An approach stops at the first street rather than cutting across it."""
    def side(p, q, r):
        return (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0])

    for c, d in segments:
        if side(a, b, c)*side(a, b, d) < -1e-9 and side(c, d, a)*side(c, d, b) < -1e-9:
            return True
    return False


def _street_segments(roads):
    points = {node['id']: (node['x'], node['y']) for node in roads['nodes']}
    return [(points[e['start_node_id']], points[e['end_node_id']]) for e in roads['edges']
            if e['start_node_id'] in points and e['end_node_id'] in points]


def street_approach(start, roads, obstacles):
    """Join one real junction without leaving the site or bypassing a road."""
    # An unfinished map may preview a doorstep before any roads are drawn.
    # Such a preview still has no routable exit or vehicle spawn.
    targets = road_access_nodes(roads) if roads['edges'] else roads['nodes']
    return outdoor_connector(start, targets, obstacles, clearance=.26, streets=_street_segments(roads))


def assembly_approaches(roads, gates, objects):
    """Attach each designated assembly area to its nearest exit, never to a road shortcut."""
    exits = {gate['id']: gate for gate in gates.values()}
    if not exits:
        return {}
    nearest = {}
    for marker in objects:
        if marker['type'] != 'assembly_point':
            continue
        def distance(point):
            return math.hypot(marker['x']-point['x'], marker['y']-point['y'])
        gate = min(exits.values(), key=distance)
        # More than one marker may be registered on the same side. Resolve the
        # active one deterministically even if database query order changes.
        key = (distance(gate), marker['id'])
        if gate['id'] not in nearest or key < nearest[gate['id']][0]:
            nearest[gate['id']] = key, marker
    obstacles = [obj for obj in objects if obj['type'] in ('building', 'charging_shed')]
    segments = _street_segments(roads)
    result = {}
    for gate_id, (_, marker) in nearest.items():
        gate = exits[gate_id]
        path = outdoor_connector((gate['x'], gate['y']), [marker], obstacles, clearance=.26, streets=segments)
        result[gate_id] = marker, path[0] if path else None
    return result


def assembly_standing_points(center, obstacles, occupied=()):
    """Reserve nearby visible positions around a placed marker, including at map edges."""
    taken = set(occupied)
    origin = center['x'], center['y']
    for radius in range(1, 119):
        offsets = [(i, side) for side in (-radius, radius) for i in range(-radius, radius+1)]
        offsets += [(side, i) for side in (-radius, radius) for i in range(1-radius, radius)]
        for dx, dy in sorted(offsets, key=lambda p: abs(p[0])+abs(p[1])):
            point = round(origin[0]+dx*.85, 4), round(origin[1]+dy*.85, 4)
            if (point not in taken and all(.5 <= c <= 99.5 for c in point)
                    and clear_segment(origin, point, obstacles, .26)):
                yield point
    from app.services.fire_sources import InvalidFireSource
    raise InvalidFireSource(f'“{center["name"]}”附近可用空地不足，请移动集合点。')


def outdoor_connector(start, targets, obstacles, clearance=.22, *, streets=None):
    """Shortest visible walkway to a road node, retaining corners around buildings.

    Used at scene freeze only. No direct fallback if the entrance is enclosed.
    """
    if not targets or (streets is not None and not all(0 <= v <= 100 for v in start)):
        return None
    points = [tuple(start)]
    for box in obstacles:
        dx, dy = box["width"]/2+clearance+.02, box["depth"]/2+clearance+.02
        for sx, sy in ((-1,-1),(-1,1),(1,-1),(1,1)):
            corner = box["x"]+sx*dx, box["y"]+sy*dy
            if streets is None or all(0 <= v <= 100 for v in corner):
                points.append(corner)
    first_target = len(points)
    points.extend((p["x"], p["y"]) for p in targets)
    costs, previous, queue = {0: 0.}, {}, [(0., 0)]
    while queue:
        cost, index = heapq.heappop(queue)
        if cost > costs[index]:
            continue
        if index >= first_target:
            chain, cursor = [], index
            while cursor:
                chain.append(points[cursor]); cursor = previous[cursor]
            return list(reversed(chain)), targets[index-first_target]
        for other, point in enumerate(points):
            if other == index:
                continue
            candidate = cost + math.dist(points[index], point)
            if (candidate < costs.get(other, math.inf)
                    and clear_segment(points[index], point, obstacles, clearance)
                    and not (streets and _crosses_street(points[index], point, streets))):
                costs[other], previous[other] = candidate, index
                heapq.heappush(queue, (candidate, other))
    return None


def connector_anchors(network, nodes, start, target, first, last):
    """A first/last metre outside the graph cannot act as a bypass of an unavailable lane.

    A patrol already on that lane may only clear it back to its recorded approach
    junction. The planner must still find an open route to the requested end.
    """
    radius = network['actor_clearance']
    retreat = None
    closures = []
    for edge in network['edges']:
        if edge['status']!='blocked' and edge['width_meters']>=radius*2:
            continue
        a,b = nodes.get(edge['start_node_id']),nodes.get(edge['end_node_id'])
        if not a or not b:
            continue
        dx,dy = b['x']-a['x'],b['y']-a['y']
        length=math.hypot(dx,dy)
        if length < 1e-6:
            continue
        dx,dy=dx/length,dy/length
        def local(p):
            x,y=p[0]-a['x'],p[1]-a['y']
            return x*dx+y*dy,y*dx-x*dy
        half = max(radius,edge['width_meters']/2)
        u,v = local(start)
        inside = .012<u<length-.012 and abs(v)<=half
        if inside:
            prior=network.get('approach_node_id')
            if prior not in (a['id'],b['id']):
                return None
            if retreat and retreat!=prior:
                return None
            retreat=prior
        u,v=local(target)
        if .012<u<length-.012 and abs(v)<=half:
            return None
        closures.append((a,b,dx,dy,length,half,inside))
    if retreat:
        first=nodes[retreat]
        if not clear_segment(start,(first['x'],first['y']),network.get('obstacles',[]),radius):
            return None
    for a,b,dx,dy,length,half,inside in closures:
        # Intersect the whole access leg with the lane in its local coordinates.
        # Exclude junction aprons shared with open edges.
        inset=min(half,length*.18)
        lane=[{'x':length/2,'y':0.,'width':length-2*inset,'depth':2*half}]
        def local(p):
            x,y=p[0]-a['x'],p[1]-a['y']
            return x*dx+y*dy,y*dx-x*dy
        for p, junction, backtracking in ((start,first,inside),(target,last,False)):
            if not backtracking and not clear_segment(local(p),local((junction['x'],junction['y'])),lane):
                return None
    return first,last
