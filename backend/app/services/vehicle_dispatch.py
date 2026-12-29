"""Deterministic vehicle journeys, reconstructed from persisted dispatch events.

Targets are road nodes; connectors may only follow the current road segment.
Widths and speeds below are scenario parameters, not fire-code certification.
"""
from copy import deepcopy
import heapq
import math
from app.services.navigation_geometry import clear_segment, road_access_nodes
from app.services.mobility_geometry import half_length, heading_between, body_width
from app.services.vehicle_trajectory import rounded_trajectory
from app.services.vehicle_motion import VEHICLE_TRACE_POINTS, record_vehicle_motion
from app.services.motion_trace import record_motion


def fleet(world: dict | None) -> list[dict]:
    roads = (world or {}).get("road_network", {})
    nodes = road_access_nodes(roads) if roads.get('access_version') == 1 else roads.get("nodes", [])
    if not nodes:
        return []
    exits = sorted((n for n in nodes if n.get("is_exit")), key=lambda n: (n["y"], n["id"])) or nodes[:1]
    vehicles = []
    for index, (key, name, kind, width, speed) in enumerate([
        ("firetruck-1", "消防车 F-01", "firetruck", 3.5, 2.4),
        ("ambulance-1", "救护车 A-01", "ambulance", 2.8, 2.8),
    ]):
        origin = exits[min(index, len(exits) - 1)]
        adjacent = sorted((e for e in (world or {}).get("road_network", {}).get("edges", [])
                           if origin["id"] in (e["start_node_id"], e["end_node_id"])
                           and e.get("status") != "blocked"), key=lambda e: e["id"])
        next_id = next((e["end_node_id"] if e["start_node_id"] == origin["id"] else e["start_node_id"]
                        for e in adjacent), None)
        inward = next((n for n in nodes if n["id"] == next_id), origin)
        vehicles.append({"id": key, "name": name, "kind": kind, "minimum_width": width, "speed": speed,
                         "heading_radians": heading_between(origin, inward) or 0.,
                         "x": origin["x"], "y": origin["y"], "state": "idle", "reason": f"在{origin['name']}待命，选择道路节点安排到场。",
                         "target_node_id": None, "target_name": "", "mission_id": None, "current_edge_id": None,
                         "route_points": [], "route_edge_ids": [], "progress": 0, "remaining_seconds": None, "missions": []})
    return vehicles


def plan_vehicle(network: dict, vehicle: dict, target_id: str) -> dict:
    nodes = {n["id"]: n for n in network.get("nodes", [])}
    edges = {e["id"]: e for e in network.get("edges", [])}
    start = {"x": vehicle["x"], "y": vehicle["y"]}
    result = {"route_points": [start], "route_edge_ids": [], "route_distance": 0, "planned_duration_seconds": None,
              "can_apply": False, "target_node_id": target_id, "target_name": nodes.get(target_id, {}).get("name", "未知节点"), "risk_score": 0}
    if target_id not in nodes:
        return {**result, "notice": "目标节点不属于本场冻结路网。"}
    def distance(a, b):
        return math.hypot(a["x"] - b["x"], a["y"] - b["y"])
    body_half_length = half_length(vehicle)
    obstacles = network.get('vehicle_obstacles', network.get("obstacles", []))
    fixtures = [item for item in obstacles if item.get('kind') == 'fire_hydrant']
    structures = [item for item in obstacles if item.get('kind') != 'fire_hydrant']
    turn_radius = math.hypot(body_half_length, vehicle["minimum_width"] / 2) + .3
    fixture_clearance = body_width(vehicle) / 2 + .05
    fixture_turn_radius = math.hypot(body_half_length, body_width(vehicle) / 2) + .08

    def turning_space(point):
        return (clear_segment(point, point, structures, turn_radius)
                and clear_segment(point, point, fixtures, fixture_turn_radius))

    def turn_allowed(a, b, c):
        first, second = heading_between(a, b), heading_between(b, c)
        if first is None or second is None or math.cos(second - first) >= .995:
            return True
        return turning_space((b["x"], b["y"]))

    def departure_allowed(target):
        heading = vehicle.get("heading_radians")
        direction = heading_between(start, target)
        return (heading is None or direction is None or math.cos(direction - heading) >= .995
                or turning_space((start["x"], start["y"])))

    def drive_clear(a, b):
        length = max(.0001, distance(a, b))
        # Extend the swept centerline by the authored half-length. Width alone
        # misses a fire engine's nose/rear overhang near the end of a segment.
        dx, dy = (b["x"]-a["x"])/length*body_half_length, (b["y"]-a["y"])/length*body_half_length
        rear, front = (a["x"]-dx, a["y"]-dy), (b["x"]+dx, b["y"]+dy)
        return (clear_segment(rear, front, structures, vehicle['minimum_width']/2)
                and clear_segment(rear, front, fixtures, fixture_clearance))

    def allowed(edge):
        a, b = nodes.get(edge["start_node_id"]), nodes.get(edge["end_node_id"])
        return (a is not None and b is not None and edge["status"] != "blocked"
                and edge["width_meters"] >= vehicle["minimum_width"] and drive_clear(a, b))
    graph = {key: [] for key in nodes}
    for edge in edges.values():
        a, b = edge["start_node_id"], edge["end_node_id"]
        if a not in nodes or b not in nodes or not allowed(edge):
            continue
        length = distance(nodes[a], nodes[b])
        cost = length * (1 + max(0, edge.get("risk_score", 0)) / 100 + max(0, edge.get("density_percent", 0)) / 100)
        graph[a].append((b, cost, edge["id"]))
        graph[b].append((a, cost, edge["id"]))
    # Exact node or the current physical segment only: no nearest-node teleport.
    current_id = vehicle.get("current_edge_id")
    current = edges.get(current_id)
    # A visually intersecting street without a shared junction cannot become
    # a turn just because its node happens to coincide with a stopped vehicle.
    anchors = ([current['start_node_id'], current['end_node_id']] if current
               else [] if current_id else nodes)
    seeds = [(key, 0., None) for key in anchors if key in nodes and distance(start, nodes[key]) < .03]
    if not seeds:
        if not current or not allowed(current):
            return {**result, "notice": "车辆所在路段受阻，保持原位；恢复该路段后可重新规划。"}
        a, b = (nodes[key] for key in anchors)
        dx, dy = b['x'] - a['x'], b['y'] - a['y']
        ratio = ((start['x'] - a['x'])*dx + (start['y'] - a['y'])*dy) / max(1e-9, dx*dx + dy*dy)
        ratio = max(0., min(1., ratio))
        lateral = math.hypot(start['x']-a['x']-ratio*dx, start['y']-a['y']-ratio*dy)
        if lateral > (current['width_meters'] - body_width(vehicle)) / 2 + .001:
            return {**result, "notice": "车辆位置不在当前道路内，请核对道路节点后重新调度。"}
        seeds = [(key, distance(start, nodes[key]), current["id"]) for key in anchors
                 if drive_clear(start, nodes[key])]
    # A node reached from different roads has different legal outgoing turns.
    # Keep the incoming node in the search state rather than rejecting the
    # shortest route afterwards and overlooking a feasible detour.
    costs, previous, frontier = {}, {}, []
    for key, cost, edge_id in seeds:
        if not departure_allowed(nodes[key]):
            continue
        state = ("", key)
        costs[state] = cost; previous[state] = (None, edge_id)
        heapq.heappush(frontier, (cost, state))
    final = None
    while frontier:
        cost, state = heapq.heappop(frontier)
        incoming, key = state
        if cost > costs[state]:
            continue
        if key == target_id:
            final = state
            break
        for neighbor, weight, edge_id in graph[key]:
            if neighbor == incoming or not turn_allowed(nodes[incoming] if incoming else start, nodes[key], nodes[neighbor]):
                continue
            if not incoming and distance(start, nodes[key]) < .03 and not departure_allowed(nodes[neighbor]):
                continue
            following = (key, neighbor)
            if cost + weight < costs.get(following, math.inf):
                costs[following] = cost + weight; previous[following] = (state, edge_id)
                heapq.heappush(frontier, (cost + weight, following))
    if final is None:
        return {**result, "notice": f"没有同时满足 {vehicle['minimum_width']} 米通行宽度、车身转角净距、楼体与消防设施避让的路线，请检查地图道路或改选目标。"}
    chain, state = [], final
    while state is not None:
        parent, edge_id = previous[state]
        key = state[1]
        chain.append({"x": nodes[key]["x"], "y": nodes[key]["y"], "node_id": key, "edge_id": edge_id})
        state = parent
    points = [start]
    for point in reversed(chain):
        if distance(points[-1], point) > .001:
            points.append(point)
    route_edges = list(dict.fromkeys(point["edge_id"] for point in points[1:] if point.get("edge_id")))
    points = rounded_trajectory(points, vehicle, edges, obstacles)
    length = sum(distance(a, b) for a, b in zip(points, points[1:]))
    risk = max((edges[key].get("risk_score", 0) for key in route_edges), default=0)
    traffic = max((edges[key].get("density_percent", 0) for key in route_edges), default=0)
    seconds = math.ceil(length / vehicle["speed"] * (1 + max(0, traffic) / 100))
    return {**result, "route_points": points, "route_edge_ids": route_edges, "route_distance": round(length, 2),
            "planned_duration_seconds": seconds, "can_apply": True, "risk_score": risk,
            "notice": "按场景道路宽度、封锁及拥堵规划；到达目标节点后形成到场证据。"}


def _advance(vehicle: dict, at: int):
    if vehicle["state"] != "moving":
        record_motion(vehicle, at, max_points=VEHICLE_TRACE_POINTS)
        return
    duration = vehicle["planned_duration_seconds"]
    progress = min(1., max(0., (at - vehicle["starts_at_seconds"]) / max(1, duration))) if duration else 1.
    points = vehicle["route_points"]
    lengths = [math.hypot(b["x"] - a["x"], b["y"] - a["y"]) for a, b in zip(points, points[1:])]
    remaining = sum(lengths) * progress
    for index, length in enumerate(lengths):
        a, b = points[index], points[index + 1]
        if remaining <= length or index == len(lengths) - 1:
            ratio = min(1., remaining / max(.0001, length))
            vehicle.update(x=round(a["x"] + (b["x"] - a["x"]) * ratio, 4), y=round(a["y"] + (b["y"] - a["y"]) * ratio, 4), current_edge_id=b.get("edge_id"))
            heading = heading_between(a, b)
            if heading is not None:
                vehicle["heading_radians"] = heading
            break
        remaining -= length
    record_vehicle_motion(vehicle, at, points, lengths)
    vehicle.update(progress=round(progress, 4), remaining_seconds=max(0, math.ceil(duration - (at - vehicle["starts_at_seconds"]))))
    if progress >= 1:
        vehicle.update(state="arrived", reason=f"已到达{vehicle['target_name']}，可查看到场证据或安排下一目标。", current_edge_id=None)
    mission = vehicle["missions"][-1]
    mission.update(status="completed" if progress >= 1 else "executing", progress=vehicle["progress"], remaining_seconds=vehicle["remaining_seconds"])


def vehicle_runtime(world: dict | None, events: list, elapsed: int) -> list[dict]:
    vehicles = {v["id"]: v for v in fleet(world)}
    for event in sorted((e for e in events if e.elapsed_seconds <= elapsed and e.event_type.startswith("vehicle.")), key=lambda e: (e.elapsed_seconds, e.sequence)):
        data = event.payload; vehicle = vehicles.get(data.get("vehicle_id"))
        if vehicle is None:
            continue
        _advance(vehicle, event.elapsed_seconds)
        if event.event_type == "vehicle.traffic_released" and data.get("mission_id") == vehicle["mission_id"]:
            vehicle.update(state="moving", starts_at_seconds=event.elapsed_seconds, reason="路段人员已清空，车辆沿受控通道出发。")
            vehicle["missions"][-1].update(status="executing")
            continue
        if event.event_type == "vehicle.dispatched":
            vehicle["missions"].append({"id": event.id, "label": data["target_name"], "status": "executing", "progress": 0, "remaining_seconds": data["planned_duration_seconds"]})
            vehicle["mission_id"] = event.id
        elif event.event_type == "vehicle.cancelled":
            if vehicle["missions"] and data.get("mission_id") == vehicle["mission_id"]:
                vehicle["missions"][-1].update(status="cancelled", remaining_seconds=None)
                vehicle.update(state="idle", reason="行程已取消，保留当前位置。", remaining_seconds=None, route_points=[], route_edge_ids=[])
            continue
        elif event.event_type != "vehicle.replanned" or data.get("mission_id") != vehicle["mission_id"]:
            continue
        vehicle.update({key: deepcopy(data[key]) for key in ["route_points", "route_edge_ids", "route_distance", "planned_duration_seconds", "target_node_id", "target_name"]})
        vehicle.update(starts_at_seconds=event.elapsed_seconds, state="moving" if data["can_apply"] else "blocked", progress=0,
                       reason="沿规划道路前往" + data["target_name"] if data["can_apply"] else data["notice"], remaining_seconds=data["planned_duration_seconds"])
        vehicle["missions"][-1].update(status="executing" if data["can_apply"] else "blocked", progress=0, remaining_seconds=data["planned_duration_seconds"])
        if data.get("hold_for_pedestrians") and data["can_apply"]:
            vehicle.update(state="yielding", remaining_seconds=None, reason="正在等待通道内人员走出；入口暂缓放行，清空后自动出发。")
            vehicle["missions"][-1].update(status="queued", remaining_seconds=None)
        _advance(vehicle, event.elapsed_seconds)
    for vehicle in vehicles.values():
        _advance(vehicle, elapsed)
    return list(vehicles.values())
