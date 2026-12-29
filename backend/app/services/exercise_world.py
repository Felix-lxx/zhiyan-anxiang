"""Versioned exercise inputs, frozen in the creation event (no legacy DB rewrite)."""
from copy import deepcopy
import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import MapObject, RoadNode, RoadEdge, SceneVersion, DecisionPoint
from app.models.operations import DrillEvent
from app.models.tasks import DecisionTask
from app.services.navigation_geometry import road_access_nodes


def frozen_world(session: Session, drill) -> dict | None:
    created = session.scalar(select(DrillEvent).where(DrillEvent.drill_session_id == drill.id, DrillEvent.event_type == "drill.created").order_by(DrillEvent.sequence))
    return deepcopy(created.payload.get("world")) if created else None


def capture_world(session: Session, version: SceneVersion, parameters_override: dict | None = None) -> dict:
    from app.services.scenario_contracts import scene_contract, require_available
    from app.services.fire_sources import resolve_fire_source, fire_source_address
    contract = scene_contract(version.scene)
    require_available(contract)
    parameters = {**deepcopy(version.parameters), **deepcopy(parameters_override or {})}
    # Preview and an assessment run must freeze the same default contract.
    parameters.setdefault('training_mode', 'assessment')
    parameters['initial_time_scale'] = float(parameters.get('initial_time_scale') if parameters.get('initial_time_scale') is not None else 1)
    patrol = None
    custom = contract.code == 'outdoor_patrol' and parameters.get('fire_source_type') == 'custom'
    if custom:
        from app.services.custom_layout import validate_layout
        # The scene's editable fields are separate from the run's clock policy.
        parameters.update(validate_layout(session, version.community_version_id,
                                          {k:v for k,v in parameters.items() if k not in {'training_mode','initial_time_scale'}}))
        parameters['initial_blocked_edge_ids'] = list(dict.fromkeys(
            eid for mark in parameters['placements'] if mark['kind'] == 'block' for eid in mark['edge_ids']))
        parameters['fire_source'] = {'schema_version': 1, 'source_type': 'custom',
                                     'location': {'kind': 'ground', 'community_version_id': version.community_version_id}}
        source_object = None
    elif contract.code == 'outdoor_patrol':
        from app.services.patrol_world import freeze_patrol, validate_patrol_location
        config, site = validate_patrol_location(session, version.community_version_id, parameters)
        patrol = freeze_patrol(config, site)
        for key in ('ground_point','hazard_object_id','hazard_floor','hazard_room','additional_hazards','hazard_type','latent_s'):
            parameters.pop(key,None)
        members = (parameters.get('population_profile') or {}).get('placed_members', [])
        if config.hazard_type == 'kitchen' or any(member.get('room_key') for member in members):
            parameters['patrol_indoor_layout'] = True
        parameters['fire_source'] = {'schema_version': 1, 'source_type': 'outdoor_point',
                                     'location': {'kind': 'ground', 'community_version_id': version.community_version_id}}
        source_object = None
    else:
        source_object = resolve_fire_source(session, version.community_version_id, parameters)
        parameters["fire_source"] = fire_source_address(source_object, parameters)
    kitchen = parameters.get('fire_source_type') == 'kitchen'
    nodes = [{"id": n.id, "name": n.name, "x": n.x, "y": n.y, "is_exit": n.is_exit} for n in session.scalars(select(RoadNode).where(RoadNode.community_version_id == version.community_version_id))]
    by_id = {n["id"]: n for n in nodes}
    edges = []
    for edge in session.scalars(select(RoadEdge).where(RoadEdge.community_version_id == version.community_version_id)):
        if edge.start_node_id in by_id and edge.end_node_id in by_id:
            edges.append({"id": edge.id, "name": edge.name, "start_node_id": edge.start_node_id, "end_node_id": edge.end_node_id, "start": {k: by_id[edge.start_node_id][k] for k in ("x", "y")}, "end": {k: by_id[edge.end_node_id][k] for k in ("x", "y")}, "width_meters": edge.width_meters, "status": edge.status.value, "risk_score": 0, "blocked_by_event": False})
    entrances = road_access_nodes({'nodes': nodes, 'edges': edges})
    objects = []
    for obj in session.scalars(select(MapObject).where(MapObject.community_version_id == version.community_version_id).order_by(MapObject.created_at)):
        x, y = float(obj.geometry.get("x", 50)), float(obj.geometry.get("y", 50))
        entry = min(entrances, key=lambda n: math.dist((x, y), (n["x"], n["y"]))) if entrances else {"x": x, "y": y}
        objects.append({"id": obj.id, "name": obj.name, "type": obj.object_type.value, "x": x, "y": y, "entry": {"x": entry["x"], "y": entry["y"]}, "width": max(2, min(20, float(obj.properties.get("width", 5)))), "depth": max(2, min(20, float(obj.properties.get("depth", 3)))), "floors": max(1, min(20, int(obj.properties.get("floors", 6)))), "properties": deepcopy(obj.properties)})
    if custom:
        source = {'name': '等待地图事件', 'x': 50., 'y': 50., 'entry': {'x': 50., 'y': 50.}}
    elif patrol:
        origin = by_id[patrol['origin_node_id']]
        px, py = origin['x'], origin['y']
        source = {'name': '室外巡检隐患', 'x': px, 'y': py, 'entry': {'x': px, 'y': py}}
    else:
        source = next(o for o in objects if o["id"] == source_object.id)
    fire_source = {**parameters["fire_source"], "name": source["name"],
                   "position": {"x": source["x"], "y": source["y"]},
                   "access_position": deepcopy(source["entry"])}
    if kitchen:
        from app.services.indoor_layout import kitchen_rooms, kitchen_ground_height
        floor, side = parameters['fire_floor'], parameters['fire_room']
        width = max(.4, float(source.get('properties', {}).get('stair_width', parameters.get('stair_width', 1.2))))
        room = kitchen_rooms(source, width)[side]
        fire_source.update(name=f"{source['name']} · {floor}层{room['label']}",
                           position={'x': room['x'], 'y': room['y'], 'height': round((floor-1)*3.2+kitchen_ground_height(source, width),4)})
    buildings = [o for o in objects if o["type"] == "building"]
    home = min(buildings, key=lambda obj: (obj['name'], obj['id'])) if patrol else (
        source if kitchen else min(buildings, key=lambda o: math.dist((source["x"], source["y"]), (o["x"], o["y"]))) if buildings else source)
    station = source if patrol else next((o for o in objects if o["type"] == "micro_fire_station"), home)
    count = max(0 if custom else 1, min(1000, int(parameters.get("resident_count", 18))))
    residents = [{"id": f"resident-{i + 1}", "label": f"居民 {i + 1:02d}", "vulnerable": i in {2, 7, 14}, "building_id": home.get("id"), "x": home["entry"]["x"] + (i % 5 - 2) * .28, "y": home["entry"]["y"] + ((i // 5) % 12 - 5.5) * .25} for i in range(count)]
    tasks = []
    # An explicitly schematic indoor model. Only newly created worlds opt in;
    # existing frozen worlds retain their original replay behaviour.
    for i, resident in enumerate(residents):
        if custom:
            resident['vulnerable'] = False
        building = home if kitchen else buildings[i % len(buildings)] if buildings else home
        floor = (parameters['fire_floor'] - 1 + i) % building['floors'] + 1 if kitchen else (i // max(1, len(buildings))) % building.get("floors", 1) + 1
        resident.update(building_id=building.get("id"), floor=floor, indoor_stage="room", current_floor=float(floor),
                        indoor_remaining=float(floor * 6), preparation_seconds=3 + i % 7)
    placements = (parameters.get('population_profile') or {}).get('placed_members', [])
    if placements:
        from app.services.population_profiles import validate_placements
        validate_placements(session, version.community_version_id, parameters)
        for resident, placement in zip(residents, placements):
            floor = placement['floor']
            resident.update(building_id=placement['building_id'], floor=floor, current_floor=float(floor),
                            indoor_remaining=float(floor * 6), requested_room=placement.get('room_key'),
                            age=placement['age'], lives_alone=placement.get('lives_alone', False))
            if placement['age'] < 18:
                resident['label'] = resident['label'].replace('居民','未成年人')
            elif placement['age'] >= 60:
                resident['label'] = resident['label'].replace('居民', '老人')
    for task in session.scalars(select(DecisionTask).where(DecisionTask.scene_version_id == version.id).order_by(DecisionTask.created_at)):
        point = session.get(DecisionPoint, task.decision_point_id)
        from app.services.scenario_tasks import resolved_kind
        kind = resolved_kind(task, kitchen)
        target = source if patrol or kind in {'power_off', 'gas_off', 'containment'} else home
        tasks.append({"id": task.id, "title": task.title, "target": source["name"] if kind == "power_off" else task.target, "kind": kind, "responsible_role": "应急指挥人员" if kind == "broadcast" else "物业/网格员" if kind in {"power_off", "escort"} else point.responsible_role if point else "物业/网格员", "deadline_seconds": task.deadline_seconds, "duration_seconds": 8 if kind == "power_off" else 3, "target_object_id": target.get("id"), "target_position": target["entry"], "trigger": "alarm_confirmed", "steps": ["接收任务并核对目标", "到达目标位置（演练回执）", "完成处置并提交文字证据"]})
    # Teaching budgets are frozen only for new runs. Published deadlines and
    # assessment/history keep their original values.
    if parameters.get('training_mode') == 'teaching':
        budgets = {'gas_off': 300, 'power_off': 240, 'containment': 420, 'broadcast': 360, 'escort': 600}
        for task in tasks:
            task['assessment_deadline_seconds'] = task['deadline_seconds']
            task['deadline_seconds'] = max(task['deadline_seconds'], budgets.get(task['kind'], 300))
    from app.services.spatial_world import add_spatial_layout
    from app.services.response_staff import roster
    # Freeze identifiable resource slots along with the world, not on each command.
    response_staff = roster({"robot_origin": station["entry"]})
    if custom:
        response_staff = [{**response_staff[0], 'id': f'escort-{i+1}', 'name': f'模拟值守员 {i+1}'}
                          for i in range(parameters['duty_staff_count'])]
    world = add_spatial_layout({"scenario_contract": contract.payload(), "response_staff": response_staff, "scene_version_id": version.id, "community_version_id": version.community_version_id, "parameters": parameters, "objects": objects, "residents": residents, "fire_source": fire_source, "fire_origin": deepcopy(fire_source["position"]), "robot_origin": station["entry"], "inspection_target": deepcopy(fire_source["access_position"]), "broadcast_target": home["entry"], "tasks": tasks, "road_network": {"nodes": nodes, "edges": edges}}, home)
    if patrol:
        world.update(patrol=patrol, ignition_mode='patrol_timeout')
        patrol['edges'] = deepcopy(world['road_network']['edges'])
        for task in tasks:
            task.update(trigger='hazard_check',hazard_id='hazard-1')
        if tasks:
            from uuid import uuid4
            for index,hazard in enumerate(patrol['hazards'][1:],2):
                tasks.append({**tasks[0], 'id':str(uuid4()), 'hazard_id':hazard['id'],
                              'title':f'核查隐患 {index} 及处置结果'})
        if config.hazard_type == 'kitchen':
            from app.services.indoor_fire import attach_indoor_environment
            from app.services.kitchen_equipment import attach_kitchen_equipment
            obj = session.get(MapObject,config.hazard_object_id)
            address = fire_source_address(obj,{'fire_source_type':'kitchen','fire_floor':config.hazard_floor,
                                               'fire_room':config.hazard_room})
            zone = next((n for n in world['spatial_network']['nodes'] if n['id']==address['location']['node_id']),None)
            if not zone:
                from app.services.fire_sources import InvalidFireSource
                raise InvalidFireSource('指定室内分区尚未建模。')
            private = {**world,'fire_source':{**address,'name':zone['name'],
                       'position':{k:zone[k] for k in ('x','y','height')},'access_position':dict(station['entry'])}}
            attach_indoor_environment(private)
            attach_kitchen_equipment(private)
            patrol['indoor_environment'] = private['indoor_environment']
            patrol['fire_source'] = private['fire_source']
            position = private['fire_source'].get('ignition_position') or private['fire_source']['position']
            patrol['hazard']['origin'] = [position['x'],position['y'],position.get('height',zone['height'])]
            tasks[0]['title'] = '核查楼门告警及室内处置结果'
        elif config.hazard_type=='charging_shed':
            tasks[0]['title'] = '核查车棚告警及处置结果'
    if custom:
        from app.services.custom_layout import freeze_layout
        freeze_layout(world)
    from app.services.community_training import freeze_community
    freeze_community(world)
    from app.services.task_workflow import freeze_workflow
    freeze_workflow(world)
    from app.services.water_resources import freeze_resources, vehicle_obstacles
    world['water_resources'] = freeze_resources(world)
    world['road_network']['vehicle_obstacles'] = vehicle_obstacles(world)
    if not kitchen and not custom:
        # This case models an exterior plume, not infiltration into apartments.
        # Freeze that domain explicitly; old worlds keep the radial model.
        world['outdoor_smoke_domain'] = 'exterior_v1'
    if kitchen:
        from app.services.indoor_fire import attach_indoor_environment
        world['fire_source']['access_position']=deepcopy(home['entry'])
        world['inspection_target']=deepcopy(home['entry'])
        attach_indoor_environment(world)
        from app.services.kitchen_equipment import attach_kitchen_equipment
        attach_kitchen_equipment(world)
    # Keep the movement policy with the frozen topology. Replaying older worlds
    # must not silently change who arrived or which evidence was valid.
    world['pedestrian_fire_avoidance_version'] = 1
    from app.services.training_journey import build_briefing
    from app.services.scoring_reference import build_scoring_reference
    world['scoring_reference'] = build_scoring_reference(world)
    world['scoring_policy'] = {'version': 5, 'clock': 'simulation_seconds',
                               'initial_time_scale': parameters.get('initial_time_scale')}
    world['training_briefing'] = build_briefing(world)
    from app.services.model_manifest import freeze_model_manifest
    freeze_model_manifest(world)
    return world


def projected_tasks(world: dict, events: list, elapsed: int, simulation: dict, robot: dict | None) -> list[dict]:
    from app.services.task_staff import acceptance_blockers
    from app.services.task_workflow import requires_action_report, task_start_times
    starts = task_start_times(world['tasks'], events)
    result = []
    for source in world["tasks"]:
        hid = source.get('hazard_id')
        confirmed = starts[source['id']]
        if source.get('trigger') == 'hazard_check' and confirmed is not None:
            survey = simulation.get('patrol') or {}
            location = next((h['target_xy_m'] for h in survey.get('hazards',[]) if h['id']==hid),survey.get('target_xy_m'))
            if location:
                source = {**source, 'target_position': {'x': location[0], 'y': location[1]}}
        history = [e for e in events if e.payload.get("task_id") == source["id"]]
        released = max((e.sequence for e in history if e.event_type=='task.released'), default=0)
        history = [e for e in history if e.sequence > released]
        assigned = next((e for e in reversed(history) if e.event_type == "task.assigned"), None)
        accepted = next((e for e in history if e.event_type == "task.accepted"), None)
        arrived = next((e for e in history if e.event_type == "task.arrived"), None)
        done = next((e for e in history if e.event_type == "task.completed"), None)
        reported = next((e for e in history if e.event_type == 'task.action_reported'), None)
        report_required = requires_action_report(world, source)
        remaining = source['deadline_seconds'] if confirmed is None else source['deadline_seconds'] - max(0, elapsed - confirmed)
        state = "completed" if done else "waiting" if confirmed is None else "verifying" if arrived else "executing" if accepted else "pending"
        blockers = []
        if source['kind'] == 'containment' and not any(door['room_id'] == world.get('indoor_environment', {}).get('source_zone_id') and door['state'] == 'closed' for door in simulation.get('environment', {}).get('indoor', {}).get('doors', [])):
            blockers.append('请先在室内门控中确认起火房间无人并关闭房门')
        if source["kind"] == "broadcast" and not any(e.event_type == "robot.broadcast_completed" and math.dist((e.payload.get("x", -100), e.payload.get("y", -100)), (source["target_position"]["x"], source["target_position"]["y"])) <= 3 for e in events):
            blockers.append("请先指派机器人到此入口并完成广播")
        if source["kind"] == "escort" and any(p["vulnerable"] and (p["status"] != "evacuated" or not p.get("assisted")) for p in simulation["residents"]):
            blockers.append("重点人员尚未全部在护送下到达集合点")
        if not arrived:
            blockers.append("请先接收任务并回执到位")
        elif elapsed - arrived.elapsed_seconds < source["duration_seconds"]:
            blockers.append(f"处置还需 {source['duration_seconds'] - (elapsed - arrived.elapsed_seconds)} 秒")
        can_report = bool(report_required and arrived and not blockers and not reported and not done)
        if report_required and not reported and not done:
            blockers.append('请先报告现场动作完成，再提交核验证据')
        owner = accepted or assigned
        staff_id = accepted.payload.get('staff_id') if accepted else None
        source = {**source, 'staff_id':staff_id,
                  'staff_name':next((s['name'] for s in world.get('response_staff', []) if s['id']==staff_id), None)}
        source['acceptance_blockers'] = acceptance_blockers(world, source, simulation['residents'])
        source['can_accept'] = state == 'pending' and not source['acceptance_blockers']
        operation_elapsed = max(0, (done.elapsed_seconds if done else elapsed) - arrived.elapsed_seconds) if arrived else 0
        operation = {'mode': 'arrival_receipt', 'duration_seconds': source['duration_seconds'],
                     'elapsed_seconds': min(source['duration_seconds'], operation_elapsed),
                     'remaining_seconds': max(0, source['duration_seconds']-operation_elapsed),
                     'phase': 'verified' if done else 'working' if arrived and operation_elapsed < source['duration_seconds'] else 'awaiting_evidence' if arrived else 'awaiting_arrival'}
        action_event = next((e for e in events if source['kind'] == 'broadcast' and e.event_type == 'robot.broadcast_completed'
            and math.dist((e.payload.get('x', -100), e.payload.get('y', -100)), (source['target_position']['x'], source['target_position']['y'])) <= 3), None)
        result.append({**source, "status": state, "overdue": confirmed is not None and remaining < 0 and not done, "remaining_seconds": max(0, remaining), "assignee": owner.actor if owner else None, "assignee_id": owner.payload.get("participant_id") if owner else None, "assignment_locked": accepted is not None, "blockers": blockers, "can_submit": bool(arrived and not blockers and not done), "evidence": done.payload.get("evidence") if done else None, "completed_at": done.elapsed_seconds if done else None,
                       'verification_ready': bool(arrived and not blockers and not done), 'operation': operation,
                       'action_report_required': report_required, 'can_report': can_report,
                       'action_reported_at': reported.elapsed_seconds if reported else None,
                       'action_report_evidence': reported.payload.get('evidence') if reported else None,
                       'action_completed_at': reported.elapsed_seconds if reported else action_event.elapsed_seconds if action_event else None,
                       'deadline_at_seconds': confirmed + source['deadline_seconds'] if confirmed is not None else None,
                       'completed_on_time': done.elapsed_seconds <= confirmed + source['deadline_seconds'] if done and confirmed is not None else None})
    return result
