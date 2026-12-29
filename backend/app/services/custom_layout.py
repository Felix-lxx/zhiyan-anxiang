"""Bind map edits to a community version, including walkable, addressable people.

All additions are made to a new frozen world or an isolated projection. Nothing
here edits the community map, a scene version or the drill.created evidence.
"""
from math import cos, sin, sqrt, pi, floor
from pydantic import ValidationError

from app.schemas.map_director import CustomDrillParameters, MapPlacement
from app.services.fire_sources import InvalidFireSource
from app.services.navigation_geometry import (
    assembly_approaches, assembly_exits, assembly_standing_points, building_obstacles,
    clear_segment, outdoor_connector, street_approach,
)
from app.services.patrol_world import read_patrol_map


def exercise_map(session, version_id):
    """Preview exactly the public approaches used to reserve scenery at start."""
    from app.services.spatial_world import add_spatial_layout

    site = read_patrol_map(session, version_id, room_centers=True)
    site['community_version_id'] = version_id
    buildings = [o for o in site['objects'] if o['type'] == 'building']
    if not buildings or not site['nodes']:
        return site
    # No private floor plan, transient person paths, or training state in this view.
    lots = [dict(o, floors=1) for o in site['objects']]
    home = min((o for o in lots if o['type']=='building'), key=lambda o:(o['name'],o['id']))
    projection = add_spatial_layout(dict(objects=lots, residents=[], parameters={},
        road_network={'nodes':site['nodes'], 'edges':site['edges']}), home, preview_assembly=True)
    entries = {o['id']:o['entry'] for o in lots if o.get('entry')}
    for obj in buildings:
        if obj['id'] in entries:
            obj['entry'] = entries[obj['id']]
    site['walkways'] = [edge for edge in projection['spatial_network']['edges']
                        if edge['id'].startswith('space:') and edge['kind'] in ('outdoor','assembly')]
    return site


def resolve_target(p, site):
    objects = site['objects']
    building = next((o for o in objects if o['id'] == p.object_id), None)
    edges = {e['id'] for e in site['edges']}
    if set(p.edge_ids) - edges:
        raise InvalidFireSource('所选道路不属于当前社区，请更新底图后重选。')
    if p.object_id and not building:
        raise InvalidFireSource('地图上的对象已变化，请重新选点。')
    if p.kind == 'collapse' and (not building or building['type'] != 'building'):
        raise InvalidFireSource('需要选择一栋住宅楼。')
    if p.fire_type == 'debris' and building:
        raise InvalidFireSource('路面堆积物起火请在室外选点，不要绑定楼栋或设施。')
    if p.fire_type == 'charging' and (not building or building['type'] != 'charging_shed'):
        raise InvalidFireSource('充电棚火灾请点选当前小区的充电棚。')
    if p.fire_type == 'kitchen':
        if not building or building['type'] != 'building':
            raise InvalidFireSource('厨房火灾请点选住宅楼和楼层。')
        # Custom room tables may only identify units. Constrain the room
        # selection when the plan actually identifies one or more kitchens.
        kitchens = [r['key'] for r in building.get('rooms', []) if '厨' in r['label']
                    or 'kitchen' in r['key'].lower() or 'kitchen' in r['label'].lower()]
        if kitchens and p.room_key and p.room_key not in kitchens:
            raise InvalidFireSource('厨房火灾请选择当前楼栋的厨房，或清除房间选择后重试。')
        if kitchens and not p.room_key:
            p = p.model_copy(update={'room_key': kitchens[0]})
    if building:
        if building['type'] == 'building':
            if p.floor > building.get('floors', 1):
                raise InvalidFireSource(f"{building['name']}只有 {building['floors']} 层。")
            if p.room_key and not any(r['key'] == p.room_key for r in building.get('rooms', [])):
                raise InvalidFireSource(f"所选房间不在{building['name']}的户型中。")
        elif p.kind == 'elder' or p.room_key:
            raise InvalidFireSource('楼层和房间仅适用于住宅楼。')
        p = p.model_copy(update={'x': building['x'], 'y': building['y']})
    elif p.fire_type and not clear_segment((p.x, p.y), (p.x, p.y), building_obstacles(site)):
        raise InvalidFireSource('火点位于住宅内，请点选楼栋和楼层。')
    elif p.kind == 'elder':
        if not clear_segment((p.x, p.y), (p.x, p.y), building_obstacles(site), .22):
            raise InvalidFireSource('该点紧贴楼体。请点楼选择楼层，或稍微向外移动。')
    return p


def validate_escape_routes(site, routes, *, workshop=False):
    exits = assembly_exits(site)
    gates = {gate['id'] for gate in exits.values()}
    if not gates:
        raise InvalidFireSource('请在社区地图将疏散出口节点连接到道路，再安排居民撤离。')
    for marker, path in assembly_approaches(site, exits, site['objects']).values():
        if not path:
            raise InvalidFireSource(f'“{marker["name"]}”无法从就近出口到达，请将集合点移到出口附近的空地。')
    if not routes and not workshop:
        return
    buildings = {o['id']: o for o in site['objects'] if o['type'] == 'building'}
    nodes = {n['id']: n for n in site['nodes']}
    obstacles = building_obstacles(site)
    # Check the underlying map, not temporary closures injected by the trainer.
    # A blocked approach is a valid scenario and needs live replanning.
    adjacent = {key: set() for key in nodes}
    for edge in site['edges']:
        a, b = edge['start_node_id'], edge['end_node_id']
        # Match the pedestrian graph. Vehicle clearance is assessed separately
        # for each vehicle type when planning its dispatch.
        if clear_segment((nodes[a]['x'], nodes[a]['y']), (nodes[b]['x'], nodes[b]['y']), obstacles, .22):
            adjacent[a].add(b)
            adjacent[b].add(a)
        elif workshop:
            raise InvalidFireSource(f'“{edge["name"]}”与住宅楼重叠，请调整道路或楼栋位置。')
    reachable = {}
    for gate in gates:
        reached, pending = {gate}, [gate]
        while pending:
            more = adjacent[pending.pop()] - reached
            pending.extend(more)
            reached.update(more)
        reachable[gate] = reached
    for route in routes:
        if route.exit_node_id not in gates:
            raise InvalidFireSource('疏散出口已变化，请重新选择接入路网的北侧或南侧出口。')
        if route.building_id is not None and route.building_id not in buildings:
            raise InvalidFireSource('疏散路线对应的住宅楼已变化，请重新选择楼栋。')
        for key in route.via_node_ids:
            if key not in nodes or nodes[key]['is_exit']:
                raise InvalidFireSource('请从当前社区选择道路途经点，出口只作为终点。')
            if key not in reachable[route.exit_node_id]:
                raise InvalidFireSource(f'途经点“{nodes[key]["name"]}”与指定出口不连通，请调整路线。')
    if workshop:
        preferred = {route.building_id: route.exit_node_id for route in routes}
        walk_obstacles = obstacles + [o for o in site['objects'] if o['type'] == 'charging_shed']
        for house in buildings.values():
            door = (house['x'], house['y']+house['depth']/2+.3)
            access = street_approach(door, site, walk_obstacles)
            if not access and len(walk_obstacles) > len(obstacles):
                access = street_approach(door, site, obstacles)
            chosen = preferred.get(house['id'], preferred.get(None))
            destinations = [chosen] if chosen else gates
            if not access or not any(access[1]['id'] in reachable[key] for key in destinations):
                raise InvalidFireSource(f'“{house["name"]}”无法经道路到达疏散出口，请连接路网或调整疏散路线。')
        return reachable


def validate_layout(session, version_id, params, *, workshop=False):
    try:
        config = CustomDrillParameters.model_validate(params)
    except ValidationError as exc:
        raise InvalidFireSource(exc.errors()[0]['msg'].removeprefix('Value error, ')) from exc
    site = read_patrol_map(session, version_id)
    if not any(o['type'] == 'building' for o in site['objects']):
        raise InvalidFireSource('请先在社区底图放一栋住宅楼。')
    reachable = validate_escape_routes(site, config.escape_routes, workshop=workshop)
    config.placements = [resolve_target(p, site) for p in config.placements]
    if workshop:
        elders = [p for p in config.placements if p.kind == 'elder']
        # A trainer can start with an empty community and add people on the live map.
        default = next((r.exit_node_id for r in config.escape_routes if r.building_id is None), None)
        destinations = [default] if default else reachable
        for elder in elders:
            if elder.object_id:
                continue
            access = street_approach((elder.x, elder.y), site, building_obstacles(site))
            if not access or not any(access[1]['id'] in reachable[key] for key in destinations):
                raise InvalidFireSource('室外老人所在位置无法到达疏散出口，请调整位置或连接道路。')
    object_ids = {obj['id'] for obj in site['objects']}
    for task in config.inspection_tasks:
        if task.object_id and task.object_id not in object_ids:
            raise InvalidFireSource(f'巡检任务「{task.title}」的目标不在当前底图，请重新选择。')
    return config.model_dump()


def frozen_site(world):
    rooms = {}
    for node in world['spatial_network']['nodes']:
        if node.get('room_key') and node.get('floor') == 1:
            rooms.setdefault(node.get('building_id'), []).append({
                'key': node['room_key'], 'label': node['name'].split('层')[-1]})
    return {
        'objects': [{**o, 'rooms': rooms.get(o['id'], [])} for o in world['objects']],
        'edges': world['road_network']['edges'], 'nodes': world['road_network']['nodes'],
    }


def address(world, p):
    obj = next((o for o in world['objects'] if o['id'] == p.object_id), None)
    if obj and obj['type'] == 'building' and p.kind in {'elder', 'fire'}:
        nodes = world['spatial_network']['nodes']
        target = next((n for n in nodes if n.get('building_id') == obj['id'] and n.get('floor') == p.floor
                       and (n.get('room_key') == p.room_key if p.room_key else ':hall:' in n['id'])), None)
        if not target:
            raise InvalidFireSource('找不到这一层的通道或房间，请重新选择楼层。')
        label = f"{obj['name']} · {p.floor}层" if p.fire_type == 'kitchen' and not p.room_key else target['name']
        return label, [target['x'], target['y'], target['height']], target
    if obj:
        return obj['name'], [obj['x'], obj['y'], 0], None
    if p.edge_ids:
        names = [e['name'] for e in world['road_network']['edges'] if e['id'] in p.edge_ids]
        return '、'.join(names[:2]) + (f'等 {len(names)} 段' if len(names) > 2 else ''), [p.x, p.y, 0], None
    return f'室外 ({p.x:g}, {p.y:g})', [p.x, p.y, 0], None


def _link(graph, a, b, kind, width=1.2):
    def position(n):
        return {k: n.get(k, 0.) for k in ('x', 'y', 'height')}
    graph['edges'].append(dict(id=f"map:{a['id']}:{b['id']}", name='人员接入通道',
                               start_node_id=a['id'], end_node_id=b['id'], kind=kind,
                               status='open', width_meters=width, start=position(a), end=position(b)))


def _node(graph, key, title, point, kind, building_id=None, floor=0, **attributes):
    node = dict(id=key, name=title, x=point[0], y=point[1], height=point[2] if len(point) > 2 else 0.,
                kind=kind, building_id=building_id, floor=floor, is_exit=False, map_access=True, **attributes)
    graph['nodes'].append(node)
    return node


def _outdoor_access(world, start, key, name):
    graph = world['spatial_network']
    roads = world['road_network']
    obstacles = building_obstacles(world)
    access = (street_approach(start[:2], roads, obstacles) if roads.get('access_version') == 1
              else outdoor_connector(start[:2], roads['nodes'], obstacles))
    origin = _node(graph, key, name, start, 'outdoor')
    if access:
        chain, end = access
        previous = origin
        for i, corner in enumerate(chain[:-1]):
            waypoint = _node(graph, f'{key}:walk:{i}', '室外步道', corner, 'outdoor')
            _link(graph, previous, waypoint, 'outdoor')
            previous = waypoint
        _link(graph, previous, end, 'outdoor')
    return origin


class _Occupied:
    """Check only adjacent cells when reserving a standing or assembly spot."""
    def __init__(self, gap):
        self.gap = gap
        self.cells = {}

    def put(self, x, y):
        key = (floor(x/self.gap), floor(y/self.gap))
        self.cells.setdefault(key, []).append((x,y))

    def free(self, x, y):
        a, b = floor(x/self.gap), floor(y/self.gap)
        for i in range(a-1, a+2):
            for j in range(b-1, b+2):
                if any((x-u)**2+(y-v)**2 <= self.gap**2 for u,v in self.cells.get((i,j), ())):
                    return False
        return True


def _assembly_slots(graph, nodes, direction, hub, objects):
    center = nodes[hub]
    if center.get('assembly_point_id'):
        occupied = ((nodes[key]['x'], nodes[key]['y']) for key in graph['berths'][direction].values())
        obstacles = [obj for obj in objects if obj['type'] in ('building', 'charging_shed')]
        yield from assembly_standing_points(center, obstacles, occupied)
        return
    occupied = _Occupied(.67)
    for node_id in graph['berths'][direction].values():
        occupied.put(nodes[node_id]['x'], nodes[node_id]['y'])
    # Keep existing positions fixed. Extend in strips along the boundary when
    # the first eight columns fill, including at either corner of a custom map.
    for block in range(15):
        for row in range(117):
            y = center['y']+(row+1)*.85*(1 if direction == 'north' else -1)
            if not .5 <= y <= 99.5:
                break
            for col in range(8):
                x = center['x']+(col-3.5+block*8*(1 if center['x'] < 50 else -1))*.85
                if .5 <= x <= 99.5 and occupied.free(x, y):
                    occupied.put(x, y)
                    yield x,y
    # An exit can be at either edge on an edited community.
    for row in range(117):
        for col in range(117):
            x,y = .6+col*.85,.6+row*.85
            if occupied.free(x, y):
                occupied.put(x, y)
                yield x,y


def standing_points(world, p, people):
    """Reserve against people physically present at the instant of placement."""
    _, xyz, room = address(world, p)
    obstacles = building_obstacles(world)
    positions = _Occupied(.31 if room else .48)
    for person in people:
        if abs((person.get('height') or 0)-xyz[2])<.15:
            positions.put(person['x'],person['y'])
    points = []
    for i in range(p.count):
        point = xyz[:]
        for k in range(i, i + (104 if room else min(1800, 100 + 3*len(people)))):
            if room:
                # Scan the floor without clamping multiple points onto a corner.
                dx = ((k*.754877666+.5)%1-.5)*max(.5,room.get('width',1.5)-.4)
                dy = ((k*.569840291+.5)%1-.5)*max(.5,room.get('depth',1.5)-.4)
            else:
                angle, radius = k * pi * (3 - sqrt(5)), .57 * sqrt(k)
                dx, dy = cos(angle)*radius, sin(angle)*radius
            x, y = round(xyz[0]+dx, 3), round(xyz[1]+dy, 3)
            if 0 <= x <= 100 and 0 <= y <= 100 and positions.free(x,y) and (room or clear_segment((x,y),(x,y),obstacles,.22)):
                point = [x,y,xyz[2]]
                break
            # In an overcrowded room use the remaining interior rather than
            # moving the residents into a neighbouring room or through a wall.
            if room and k==i+103:
                point = [x,y,xyz[2]]
        positions.put(point[0],point[1])
        points.append(point)
    return points


def add_people(world, p, group, *, live=False, points=None):
    """Append private starting positions and assembly berths without moving old residents."""
    label, _, room = address(world, p)
    graph = world['spatial_network']
    node_by_id = {n['id']: n for n in graph['nodes']}
    existing = len(world['residents'])
    slots = {k:_assembly_slots(graph, node_by_id, k, v, world['objects']) for k,v in graph['destinations'].items()}
    members = []
    for i, point in enumerate(points or standing_points(world, p, world['residents'])):
        pid = f'elder-{group}-{i+1}'
        name = f'老人 {existing+i+1:02d}'
        if room:
            start = _node(graph, 'start:'+pid, label+' · '+name, point, 'room_berth',
                          p.object_id, p.floor, zone_id=room['id'])
            _link(graph, start, room, 'room', .9)
        else:
            start = _outdoor_access(world, point, 'start:'+pid, label+' · '+name)
        person = dict(id=pid, label=name, age=p.age, vulnerable=p.needs_escort,
                      traits=['elder', 'mobility'] if p.needs_escort else ['elder'],
                      map_group=group, needs_escort=p.needs_escort, live_placement=live,
                      floor=p.floor if room else 0, current_floor=p.floor if room else 0,
                      building_id=p.object_id, requested_room=p.room_key, start_node_id=start['id'],
                      start_zone_id=room['id'] if room else start['id'], x=point[0], y=point[1],
                      height=point[2], indoor_stage='room' if room else 'outdoor',
                      indoor_remaining=p.floor*6 if room else 0, preparation_seconds=3,
                      walking_speed=.68 if p.needs_escort else 1.05)
        world['residents'].append(person)
        members.append(pid)
        for direction, hub in graph['destinations'].items():
            center = node_by_id[hub]
            # Reuse the public hub and reserve a new unoccupied slot without
            # regenerating the original berth grid after a late entry.
            occupied = graph['berths'][direction]
            sx, sy = next(slots[direction])
            slot = _node(graph, f'{hub}:{pid}', center['name']+' · '+name, [sx,sy], 'assembly')
            node_by_id[slot['id']] = slot
            occupied[pid] = slot['id']
            _link(graph, center, slot, 'assembly', .8)
    return members


def freeze_layout(world):
    params = world['parameters']
    world['ignition_mode'] = 'map'
    world['map_schedule'] = []
    for i, raw in enumerate(params['placements'], 1):
        p = MapPlacement.model_validate(raw)
        key = f'plan-{i}'
        if p.kind == 'elder':
            add_people(world, p, key)
        elif p.kind != 'block':
            if p.fire_type:
                address(world, p)  # Validate the frozen floor before starting the clock.
            world['map_schedule'].append({'id': key, 'placement': raw})
    world['map_schedule'].sort(key=lambda item: item['placement']['at_s'])
    for task in world['tasks']:
        task.update(trigger='drill_start', target='全区现场')
        if task['title'] == '核查室外隐患位置与处置结果':
            task.update(title='核对现场处置和人员清点结果', deadline_seconds=600)
    objects = {obj['id']: obj for obj in world['objects']}
    for index, check in enumerate(params.get('inspection_tasks', []), 1):
        obj = objects.get(check['object_id'])
        world['tasks'].append(dict(
            id=f'inspection-{index}', kind='manual', trigger='drill_start',
            title=check['title'], target=obj['name'] if obj else '全区现场',
            target_object_id=check['object_id'], target_position=dict(obj['entry']) if obj else None,
            responsible_role='物业/网格员', deadline_seconds=check['deadline_seconds'], duration_seconds=3,
            steps=['接收巡检任务', '到位并核对现场情况', '提交巡检结果与证据'],
        ))
