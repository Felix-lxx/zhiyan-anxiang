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


def outdoor_connector(start, targets, obstacles, clearance=.22):
    """Shortest visible walkway to a road node, retaining corners around buildings.

    Used at scene freeze only. No direct fallback if the entrance is enclosed.
    """
    if not targets:
        return None
    points = [tuple(start)]
    for box in obstacles:
        dx, dy = box["width"]/2+clearance+.02, box["depth"]/2+clearance+.02
        points.extend((box["x"]+sx*dx, box["y"]+sy*dy) for sx, sy in ((-1,-1),(-1,1),(1,-1),(1,1)))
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
            if other == index or not clear_segment(points[index], point, obstacles, clearance):
                continue
            candidate = cost + math.dist(points[index], point)
            if candidate < costs.get(other, math.inf):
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
