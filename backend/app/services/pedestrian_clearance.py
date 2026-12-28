"""Walking clearance in the frozen exercise model, independent of road closures.

The fire front and the smoke field have different meanings. A person may take
a smoky route at a cost, but cannot enter an active flame. Only walkers already
caught inside a newly placed or spreading flame may move outwards through it.
"""
from collections import defaultdict
from dataclasses import dataclass
import math

from app.services.navigation_geometry import clear_segment


BODY_RADIUS = .26
CURVE_MARGIN = .025
GRID = 10
EXTERIOR = {'outdoor', 'assembly'}
BODY_HEIGHT = 1.85
FLOOR_TOLERANCE = .25


@dataclass(frozen=True, slots=True)
class Flame:
    x: float
    y: float
    z: float
    radius: float
    building: str | None

    def contains(self, p):
        return (p[2]-FLOOR_TOLERANCE <= self.z <= p[2]+BODY_HEIGHT
                and (p[0]-self.x)**2 + (p[1]-self.y)**2 < self.radius**2)

    def permits(self, path):
        """Check entire straight spans, not just vertices or step endpoints."""
        rr = self.radius ** 2
        for a, b in zip(path, path[1:]):
            x, y = a[0]-self.x, a[1]-self.y
            dx, dy = b[0]-a[0], b[1]-a[1]
            # On stairs a plan-view intersection can occur on a different
            # storey. Clip the span to where a standing walker overlaps the fire.
            lo, hi = 0., 1.
            dz = b[2]-a[2]
            if abs(dz) > 1e-9:
                t0 = (self.z-BODY_HEIGHT-a[2])/dz
                t1 = (self.z+FLOOR_TOLERANCE-a[2])/dz
                lo, hi = max(0., min(t0,t1)), min(1., max(t0,t1))
                if hi < lo:
                    continue
            elif not a[2]-FLOOR_TOLERANCE <= self.z <= a[2]+BODY_HEIGHT:
                continue
            dot = x*dx + y*dy
            if not lo and dot >= -1e-10:
                # Moving away from the fire. This also allows escape from a
                # point engulfed after a walker entered the segment.
                continue
            t = max(lo, min(hi, -dot / max(1e-12, dx*dx+dy*dy)))
            if (x+dx*t)**2 + (y+dy*t)**2 < rr:
                return False
        return True


def _cells(left, top, right, bottom):
    for x in range(math.floor(left/GRID), math.floor(right/GRID)+1):
        for y in range(math.floor(top/GRID), math.floor(bottom/GRID)+1):
            yield x, y


def _point(p):
    return p['x'], p['y'], p.get('height', 0.)


def _count(edge):
    return 1 if edge['status'] == 'restricted' else max(1, int(edge['width_meters']/.8))


def lane_offset(lane, count):
    return (lane - (count-1)/2)*.55


def _lane(a, b, amplitude):
    """Sample the simulator's sine-shaped lane with sub-centimetre chord error."""
    dx, dy = b[0]-a[0], b[1]-a[1]
    horizontal = math.hypot(dx, dy)
    if not amplitude or horizontal <= .01:
        return (a, b)
    steps = max(2, math.ceil(math.pi*math.sqrt(abs(amplitude)/.08)))
    result = [a]
    for i in range(1, steps):
        t = i/steps
        shift = amplitude*math.sin(math.pi*t)/horizontal
        result.append((a[0]+dx*t-dy*shift, a[1]+dy*t+dx*shift, a[2]+(b[2]-a[2])*t))
    result.append(b)
    return tuple(result)


class PedestrianClearance:
    """Index candidate edges once, then invalidate A* only on access changes."""

    def __init__(self, world, history, nodes, edges, obstacles):
        self.world = world
        self.nodes = nodes
        self.edges = edges
        self.obstacles = obstacles
        self.buildings = {o['id'] for o in world.get('objects', []) if o['type']=='building'}
        self.ignitions = {e['payload']['hazard_id']: e['payload'] for e in history
                          if e['event_type']=='fire.ignited' and e['payload'].get('hazard_id')}
        self.cells = defaultdict(list)
        self.exterior = set()
        self.bends = {}
        self.lanes = {}
        self.single_file = set()
        self.active = ()
        self.near = {}
        self.choices = {}
        self.blocked = set()
        for eid, edge in edges.items():
            start, end = edge['start_node_id'], edge['end_node_id']
            if edge['kind'] in EXTERIOR:
                self.exterior.update((start, end))
            a, b = nodes[start], nodes[end]
            half = edge['width_meters']/2
            for cell in _cells(min(a['x'],b['x'])-half, min(a['y'],b['y'])-half,
                               max(a['x'],b['x'])+half, max(a['y'],b['y'])+half):
                self.cells[cell].append(eid)

    def _fronts(self, fire):
        if not fire.get('intensity'):
            return
        fixed = self.world.get('fire_source') or {}
        indoor = self.world.get('indoor_environment')
        entries = fire.get('sources') or (fire,)
        for source in entries:
            if source['intensity'] <= 0:
                continue
            info = self.ignitions.get(source.get('hazard_id'), {})
            if info.get('reason') == 'map' or 'flame_radius' in source:
                # Match IncidentVisuals. Neither burn_radius nor the smoke halo
                # describes active flame after a successful suppression.
                pos = source.get('burn_center') or source['origin']
                radius = source.get('flame_radius', .7) + .49
                building = info.get('object_id') if info.get('source') == 'fire' else None
                building = building if building in self.buildings else None
            else:
                # A kitchen's walking node is the approach to the stove.
                # Collision belongs at the actual burner, on that storey only.
                location = fixed.get('location') or {}
                building = location.get('object_id') if indoor else None
                if indoor and not building:
                    building = self.nodes.get(indoor.get('source_zone_id'), {}).get('building_id')
                pos = source.get('origin') or _point(self.world['fire_origin'])
                if fixed.get('ignition_position') and (indoor or not source.get('origin')):
                    pos = _point(fixed['ignition_position'])
                # The outdoor emitter spans .73 m plus half its largest
                # 1.35 m sprite. Keep this envelope stable on a single walk.
                radius = .215 if indoor else 1.4
            yield Flame(pos[0], pos[1], pos[2] if len(pos)>2 else 0.,
                        radius+BODY_RADIUS+CURVE_MARGIN, building)

    def _applies(self, flame, edge):
        a, b = self.nodes[edge['start_node_id']], self.nodes[edge['end_node_id']]
        if flame.building:
            if edge['kind'] in EXTERIOR or flame.building not in (a.get('building_id'), b.get('building_id')):
                return False
        elif edge['kind'] not in EXTERIOR and not (
                edge['kind']=='door' and (a['id'] in self.exterior or b['id'] in self.exterior)):
            return False
        low, high = sorted((a.get('height', 0), b.get('height', 0)))
        if flame.z < low-FLOOR_TOLERANCE or flame.z > high+BODY_HEIGHT:
            return False
        r = flame.radius + edge['width_meters']/2
        return (min(a['x'], b['x'])-r <= flame.x <= max(a['x'], b['x'])+r and
                min(a['y'], b['y'])-r <= flame.y <= max(a['y'], b['y'])+r)

    def _path(self, edge, amplitude):
        key = edge['id'], amplitude
        if key not in self.bends:
            self.bends[key] = _lane(_point(self.nodes[edge['start_node_id']]),
                                    _point(self.nodes[edge['end_node_id']]), amplitude)
        return self.bends[key]

    def _base(self, edge):
        count = _count(edge)
        key = edge['id'], count
        if key not in self.lanes:
            indexes = sorted(range(count), key=lambda lane: abs(lane_offset(lane, count)))
            # The centre line has already passed the graph's building check.
            # On wide roads, an outer lane can still bend through a facade.
            if count > 1 and edge['kind'] in EXTERIOR and self.obstacles:
                def clear(lane):
                    offset = lane_offset(lane, count)
                    if not offset:
                        return True
                    path = self._path(edge, offset)
                    return all(clear_segment(a, b, self.obstacles, .22+CURVE_MARGIN)
                               for a, b in zip(path, path[1:]))
                indexes = [i for i in indexes if clear(i)]
            if not indexes:
                # An even lane count has no centre lane. A narrow unobstructed
                # centre line must still admit walkers in single file.
                self.single_file.add(key)
                indexes = [0]
            self.lanes[key] = tuple(indexes)
        return self.lanes[key]

    def offset(self, edge, lane):
        count = _count(edge)
        return 0. if (edge['id'], count) in self.single_file else lane_offset(lane, count)

    def available(self, eid, start):
        lanes = self.choices.get((eid, start))
        edge = self.edges[eid]
        if lanes is None:
            lanes = self._base(edge)
        # On wide streets keep the centre free when possible and separate
        # opposing flows. Narrow connectors and stairs use the shortest lane.
        if edge['kind']=='outdoor' and len(lanes)>1 and edge['length'] >= edge['width_meters']:
            return sorted(lanes, reverse=start == edge['start_node_id'])
        return lanes

    def sync(self, fire, *, force=False):
        fronts = tuple(self._fronts(fire))
        if fronts == self.active and not force:
            return
        self.active = fronts
        nearby = defaultdict(list)
        for flame in fronts:
            r = flame.radius
            candidates = set()
            for cell in _cells(flame.x-r, flame.y-r, flame.x+r, flame.y+r):
                candidates.update(self.cells.get(cell, ()))
            for eid in candidates:
                if self._applies(flame, self.edges[eid]):
                    nearby[eid].append(flame)
        self.near = dict(nearby)
        self.blocked = set()
        self.choices.clear()
        for eid, flames in nearby.items():
            edge = self.edges[eid]
            for start in (edge['start_node_id'], edge['end_node_id']):
                permitted = []
                for lane in self._base(edge):
                    path = self._path(edge, self.offset(edge, lane))
                    if start == edge['end_node_id']:
                        path = path[::-1]
                    if all(f.permits(path) for f in flames):
                        permitted.append(lane)
                if not permitted:
                    self.blocked.add((eid, start))
                self.choices[eid, start] = tuple(permitted)

    def _remaining(self, actor, retreat):
        edge = self.edges[actor['edge_id']]
        path = self._path(edge, actor['lane_offset'])
        if actor['edge_from'] != edge['start_node_id']:
            path = path[::-1]
        part = (len(path)-1) * actor['edge_progress']/edge['length']
        return (_point(actor), *(path[:math.ceil(part)][::-1] if retreat else path[math.floor(part)+1:]))

    def motion(self, actor, retreat):
        """Evaluate *both* remaining legs of an occupied lane after an ignition."""
        flames = self.near.get(actor.get('edge_id'))
        if not flames:
            return None
        forward = self._remaining(actor, False)
        if not retreat and all(f.permits(forward) for f in flames):
            return 'escaping' if any(f.contains(forward[0]) for f in flames) else None
        back = self._remaining(actor, True)
        if not all(f.permits(back) for f in flames):
            return 'waiting'
        return None if retreat else 'retreating'

    def together(self, helper, person):
        """Keep an escort's trailing motion on the safe side of a new fire."""
        if not self.near:
            return True
        path = helper.get('escort_trail') or [_point(helper), _point(person)]
        for eid in (person.get('edge_id'), helper.get('edge_id'), helper.get('trail_edge')):
            if not all(f.permits(path) for f in self.near.get(eid, ())):
                return False
        return True

    def walk_path(self, actor, path, retreat):
        """Only add bends when a straight route preview would cross a flame."""
        if not self.near:
            return None
        points = [_point(actor)]
        start = actor['node_id']
        if actor.get('edge_id'):
            segment = self._remaining(actor, retreat)
            points.extend(segment[1:])
            start = actor['edge_from'] if retreat else actor['edge_to']
        for eid, end in path or ():
            edge = self.edges[eid]
            if eid in self.near and self.available(eid, start):
                lane = self.available(eid, start)[0]
                arc = self._path(edge, self.offset(edge, lane))
                if start != edge['start_node_id']:
                    arc = arc[::-1]
                points.extend(arc[1:])
            else:
                points.append(_point(self.nodes[end]))
            start = end
        if len(points) > 1 + len(path or ()) + bool(actor.get('edge_id')):
            return [dict(zip(('x','y','height'), p)) for p in points]
        return None
