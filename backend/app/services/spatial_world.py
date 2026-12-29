"""Schematic, explicitly versioned indoor topology; coordinates are training units.

No surveyed building or life-safety accuracy is implied by this example layout.
"""
from copy import deepcopy
import math
from app.services.navigation_geometry import (
    assembly_approaches, assembly_exits, assembly_standing_points, building_obstacles, street_approach,
)
from app.services.indoor_layout import kitchen_rooms, kitchen_stairwell, kitchen_ground_height, CORRIDOR_CLEAR_WIDTH, standing_grid


def add_spatial_layout(world: dict, home: dict, *, preview_assembly=False) -> dict:
    world["schema_version"] = 3
    world["model_notice"] = "示例户型与规则仿真，坐标为训练单位；非实测建筑、非消防安全认证。"
    roads = world["road_network"]
    from app.services.patrol_world import effective_edges
    roads['edges'] = effective_edges(roads['edges'], world['parameters'])
    # Live placements and fleet replay must use the same policy as the frozen map.
    roads['access_version'] = 1
    nodes = [{**n, "height": 0, "kind": "outdoor", "floor": 0} for n in roads["nodes"]]
    edges = deepcopy(roads["edges"])
    width = float(world["parameters"].get("stair_width", 1.2))
    buildings = [o for o in world.get("objects", []) if o.get("type") == "building"] or [home]
    obstacles = building_obstacles(world)
    roads["obstacles"] = obstacles
    # A road node serving a charger can be *inside* its canopy. A generated
    # doorstep walkway must not make the shed the only access to the street.
    # This affects pedestrians at freeze time, never the vehicle road graph.
    walk_obstacles = obstacles + [
        obj for obj in world.get('objects', ())
        if obj.get('type') == 'charging_shed' and obj.get('width') and obj.get('depth')
    ]
    active_building = home.get("id")
    kitchen = world['parameters'].get('fire_source_type') == 'kitchen'
    custom = world['parameters'].get('fire_source_type') == 'custom'
    has_layout = kitchen or custom or world['parameters'].get('patrol_indoor_layout')
    dwellings = []
    stairwells = {}
    if has_layout:
        ground = kitchen_ground_height(home, max(.4, float(home.get("properties", {}).get("stair_width", width))))
        world['spatial_units'] = {'horizontal_meters_per_unit': 1, 'height_mode': 'meters', 'floor_height_meters': 3.2, 'ground_floor_height_meters': ground}
        world['model_notice'] = '住宅示例户型，平面和高程按米冻结。仅用于教学模拟，须结合实测图纸人工复核。'
    def floor_height(floor): return round((floor-1)*3.2+ground, 4) if has_layout else floor*1.92

    def node(key, label, px, py, height=0, kind="outdoor", floor=0, **attributes):
        value = dict(id=key, name=label, x=px, y=py, height=height, kind=kind, floor=floor, is_exit=False,
                     building_id=active_building, **attributes)
        nodes.append(value)
        return key

    def link(a, b, kind, lane_width=1.5):
        edges.append(dict(id=f"space:{a}:{b}", name={"room": "房门", "corridor": "走廊", "stairs": "楼梯", "door": "楼门", "outdoor": "室外连接", "assembly": "集合通道"}[kind], start_node_id=a, end_node_id=b, width_meters=lane_width, status="open", kind=kind))

    building_ids = {b.get("id") for b in buildings}
    for person in world["residents"]:
        if person.get("building_id") not in building_ids: person["building_id"] = home.get("id")
    for building in buildings:
        active_building = building.get("id")
        prefix = "home" if active_building == home.get("id") else f"building:{active_building}"
        name = building.get("name", "住宅楼")
        x, y = building["x"], building["y"]
        w, d = building.get("width", 5), building.get("depth", 3)
        floors = max(1, building.get("floors", 1))
        stair_width = max(.4, float(building.get("properties", {}).get("stair_width", width)))
        room_geometry = None
        if has_layout:
            try:
                room_geometry = kitchen_rooms(building, stair_width)
            except ValueError:
                if (kitchen and active_building == home.get('id')) or any(
                    p.get('requested_room') and p.get('building_id') == active_building for p in world['residents']
                ):
                    raise
                # Other buildings can retain their ordinary residential topology.
        core = kitchen_stairwell(building, stair_width) if room_geometry else None
        hall_y = core['hall_y'] if core else y
        if core:
            stairwells[active_building] = core
        door = node(f"{prefix}:door", name+"楼门", x, y+d/2+.3, kind="door")
        base = node(f"{prefix}:stair:0", name+"首层楼梯出口", x if core else x-w*.3,
                    hall_y+2.85 if core else y, kind="stairs")
        foyer = node(f"{prefix}:foyer", name+"门厅", x, y+d/2-.5, kind="door")
        link(base, foyer, "door", 1.5)
        link(foyer, door, "door", 1.5)
        if roads["nodes"]:
            front = (x, y+d/2+.3)
            connector = street_approach(front, roads, walk_obstacles)
            # On maps with no alternative access, the existing canopy remains
            # a walkable shelter. Its active flame still blocks entry at runtime.
            if not connector and len(walk_obstacles) > len(obstacles):
                connector = street_approach(front, roads, obstacles)
            if connector:
                points, entry = connector
                previous = door
                for index, point in enumerate(points[:-1]):
                    waypoint = node(f"{prefix}:walkway:{index}", name+"门前通道", *point)
                    link(previous, waypoint, "outdoor", 1.2)
                    previous = waypoint
                link(previous, entry["id"], "outdoor", 1.2)
                building["entry"] = {"x": entry["x"], "y": entry["y"]}
                building["access_notice"] = "楼门经可通行路径连接路网。"
            else:
                building["access_notice"] = "楼门无法接入路网，请调整建筑或道路节点。"
        for floor in range(1, floors+1):
            hall = node(f"{prefix}:hall:{floor}", f"{name} · {floor}层走廊", x, hall_y, floor_height(floor), "corridor", floor)
            if core:
                nodes[-1].update(width=core['span'], depth=2*(hall_y-core['front']))
            if core and floor > 1:
                # Trace a real return stair: entry, first flight, flat half-landing,
                # return flight, then the public hall on the storey below.
                lane = stair_width / 2 + .12
                high, low = floor_height(floor), floor_height(floor-1)
                mid = round((high+low)/2, 4)
                turn = core['back'] + core['landing_depth']
                rear = turn - core['landing_depth']/2
                points = [(lane,core['front'],high), (lane,turn,mid), (lane,rear,mid),
                          (-lane,rear,mid), (-lane,turn,mid), (-lane,core['front'],low)]
                previous = hall
                for index, (dx, py, elevation) in enumerate(points):
                    key = f"{prefix}:stair:{floor}" + (f":{index}" if index else "")
                    current = node(key, f"{name} · {floor}层楼梯", x+dx, py, elevation,
                                   "stairs", floor-1 if elevation == low else floor)
                    nodes[-1].update(width=stair_width, depth=core['landing_depth'])
                    link(previous, current, "stairs" if index else "corridor", stair_width)
                    previous = current
                link(previous, f"{prefix}:hall:{floor-1}", "corridor", stair_width)
            else:
                landing = node(f"{prefix}:stair:{floor}", f"{name} · {floor}层楼梯",
                               x if core else x-w*.3, hall_y+1.35 if core else y+(.2*d if floor % 2 else -.2*d),
                               floor_height(floor), "stairs", floor)
                link(hall, landing, "corridor", CORRIDOR_CLEAR_WIDTH)
                link(landing, f"{prefix}:stair:{floor-1}", "stairs", stair_width)
            if room_geometry:
                for side, geometry in room_geometry.items():
                    room_id = node(f'indoor:{active_building}:{floor}:{side}', f"{name} · {floor}层{geometry['label']}",
                                   geometry['x'], geometry['y'], floor_height(floor), 'room', floor)
                    nodes[-1].update(width=geometry['width'], depth=geometry['depth'], room_key=side)
                    portal = node(f'{room_id}:entry', f'{name} · {floor}层厨房门前走廊', geometry['x'], hall_y, floor_height(floor), 'corridor', floor)
                    nodes[-1].update(width=.9, depth=max(.3, d*.1))
                    if geometry.get('entrance'):
                        next(item for item in nodes if item['id']==room_id)['door_aperture_width'] = 1.2
                        entrance = geometry['entrance']
                        address = f'{floor}0{1 if side == "west" else 2}'
                        next(item for item in nodes if item['id']==portal)['name'] = f'{name} · {address}户门外公共走廊'
                        private = node(f'{room_id}:vestibule', f'{name} · {address}户玄关',
                                       entrance['x'], entrance['y'], floor_height(floor), 'entry_hall', floor)
                        nodes[-1].update(width=entrance['width'], depth=entrance['depth'])
                        link(room_id, private, 'room', .9)
                        link(private, portal, 'room', .9)
                        dwellings.append({
                            'id': room_id+':dwelling', 'building_id': active_building,
                            'building_name': name, 'unit_number': 1, 'floor': floor,
                            'apartment_number': address, 'label': f'{name} · 1单元{address}户',
                            'kitchen_zone_id': room_id, 'entrance_zone_id': private,
                            'entrance_node_id': portal,
                            'door_id': f'space:{private}:{portal}',
                            'kitchen_door_id': f'space:{room_id}:{private}',
                        })
                    else:
                        link(room_id, portal, 'room', .9)
                    link(portal, hall, 'corridor', CORRIDOR_CLEAR_WIDTH)
        room_occupants = {}
        building_people = [p for p in world["residents"] if p.get("building_id") == active_building]
        # Reserve named rooms before allocating remaining residential capacity.
        building_people.sort(key=lambda p: (not p.get('requested_room'), 'requested_room' not in p))
        for index, person in enumerate(building_people):
            floor = max(1, min(floors, person["floor"]))
            if room_geometry and not custom:
                first_side = world['parameters'].get('fire_room', 'east')
                preferred = first_side if building.get('properties', {}).get('room_layout') or (index//floors)%2 == 0 else ('west' if first_side == 'east' else 'east')
                order = sorted(room_geometry, key=lambda key: key != preferred)
                room = person.get('requested_room')
                levels = [floor] if 'requested_room' in person else [floor, *[f for f in range(1, floors+1) if f != floor]]
                available = [(level, key) for level in levels
                             for key in ([room] if room else order)
                             if room_occupants.get(f'indoor:{active_building}:{level}:{key}', 0) < room_geometry[key]['capacity']]
                if not available:
                    raise ValueError('居民超过底图房间容量，请调整配置。')
                floor, side = available[0]
                room_id = f"indoor:{active_building}:{floor}:{side}"
                fixed = next(n for n in nodes if n['id'] == room_id)
                slot=room_occupants.get(room_id,0);room_occupants[room_id]=slot+1
                columns, rows = standing_grid(fixed['width'], fixed['depth'])
                px = fixed['x'] + (slot % columns-(columns-1)/2)*.64
                py = fixed['y'] + ((rows-1)/2-slot//columns)*.7
                berth=node(f"room-berth:{person['id']}",fixed['name']+' · '+person['label'],px,py,floor_height(floor),'room_berth',floor)
                nodes[-1]['zone_id']=room_id
                link(berth,room_id,'room',.9)
                person.update(floor=floor, current_floor=float(floor), x=px, y=py, height=floor_height(floor), start_node_id=berth,start_zone_id=room_id)
                continue
            px, py = x + w*(.12+.2*((index//floors) % 3)/2), y + (1 if index % 2 else -1)*d*.32
            room = node(f"room:{person['id']}", f"{name} · {floor}层 {person['label']} 房间", px, py, floor_height(floor), "room", floor)
            link(room, f"{prefix}:hall:{floor}", "room", .9)
            person.update(floor=floor, current_floor=float(floor), x=px, y=py, height=floor_height(floor), start_node_id=room, start_zone_id=room)
    active_building = None
    entries = {b.get("id"): b.get("entry") for b in buildings}
    for task in world.get("tasks", []):
        if task.get("target_object_id") in entries:
            task["target_position"] = deepcopy(entries[task["target_object_id"]])
    if home.get("id") in entries:
        world["broadcast_target"] = deepcopy(entries[home["id"]])
    destinations = {}
    gates = assembly_exits(roads, preview=not world.get('scene_version_id'))
    approaches = assembly_approaches(roads, gates, world.get('objects', [])) if custom or preview_assembly else {}
    for direction, exit_node in gates.items():
        previous = exit_node['id']
        marker, path = approaches.get(previous, (None, None))
        if path:
            for i, point in enumerate(path[:-1]):
                corner = node(f'assembly:{direction}:turn:{i}', '集合通道', *point, kind='assembly')
                link(previous, corner, 'assembly', 3)
                previous = corner
            dest = node(f'assembly:{direction}', marker['name'], *path[-1], kind='assembly',
                        assembly_point_id=marker['id'], exit_node_id=exit_node['id'])
        else:
            # Existing fixed scenarios and exits without designated areas retain their original positions.
            dest = node(f"assembly:{direction}", ("北" if direction == "north" else "南")+"侧集合点", exit_node["x"] + (3 if exit_node["x"] < 90 else -3), max(1, min(99, exit_node["y"]+(-4 if direction == "north" else 4))), kind="assembly")
        link(previous, dest, "assembly", 3)
        destinations[direction] = dest
    # Dedicated assembly berths keep arrived residents visible as individuals.
    berths = {}
    for direction, hub in destinations.items():
        center = next(n for n in nodes if n["id"] == hub)
        berths[direction] = {}
        positions = assembly_standing_points(center, walk_obstacles) if center.get('assembly_point_id') else None
        columns = max(8, math.ceil(math.sqrt(len(world["residents"]))))
        rows = math.ceil(len(world["residents"])/columns)
        left = max(1., min(99-(columns-1)*.85, center["x"]-(columns-1)*.85/2))
        first_y = max(1+(rows-1)*.85, min(99., center["y"]-.85)) if direction == "south" else max(1., min(99-(rows-1)*.85, center["y"]+.85))
        for i, person in enumerate(world["residents"]):
            point = next(positions) if positions else (
                left+(i%columns)*.85, first_y+(i//columns)*.85*(1 if direction == "north" else -1))
            slot = node(f"{hub}:{person['id']}", center["name"]+" · "+person["label"], *point, kind="assembly")
            link(hub, slot, "assembly", .8)
            berths[direction][person["id"]] = slot
    lookup = {n["id"]: n for n in nodes}
    for edge in edges:
        edge.setdefault("kind", "outdoor")
        edge.update(start={k: lookup[edge["start_node_id"]][k] for k in ("x", "y", "height")}, end={k: lookup[edge["end_node_id"]][k] for k in ("x", "y", "height")})
    world["spatial_network"] = {"nodes": nodes, "edges": edges, "destinations": destinations, "berths": berths, "building_id": home.get("id"), "building_ids": [b.get("id") for b in buildings], "stair_width": width}
    if has_layout:
        if stairwells:
            world['spatial_network']['stairwells'] = stairwells
        world['spatial_network']['indoor_layout_version'] = 3
        world['residential_units'] = {'version': 1, 'dwellings': dwellings}
    return world
