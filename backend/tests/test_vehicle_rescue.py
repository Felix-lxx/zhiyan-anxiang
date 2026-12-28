from types import SimpleNamespace

from app.services.fire_environment import EnvironmentTimeline
from app.services.vehicle_dispatch import plan_vehicle, vehicle_runtime, fleet
from app.services.vehicle_rescue import action_plan
from app.services.vehicle_traffic import TrafficTimeline, protect_plan
from test_exercise_world import exercise


def test_water_effect_expiry_failure_and_stop():
    world = {"parameters": {}}
    spray = {"sequence": 1, "elapsed_seconds": 20, "event_type": "vehicle.action_started", "payload": {"action_id": "water", "action": "spray", "duration_seconds": 45}}
    baseline = EnvironmentTimeline(world, [])
    wet = EnvironmentTimeline(world, [spray])
    assert wet.at(30)[0]["intensity"] < baseline.at(30)[0]["intensity"]
    assert wet.at(30)[0]["smoke_radius"] < baseline.at(30)[0]["smoke_radius"]
    assert wet.at(65)[0]["intensity"] == 0 and not wet.at(65)[1]["water_suppression"]
    assert wet.at(80)[0]["intensity"] == 0
    for kind in ["inject.hydrant_failure", "vehicle.action_stopped"]:
        stop = {"sequence": 2, "elapsed_seconds": 22, "event_type": kind, "payload": {"action_id": "water"}}
        interrupted = EnvironmentTimeline(world, [spray, stop])
        assert not interrupted.at(23)[1]["water_suppression"]
        assert interrupted.at(30)[0]["intensity"] > interrupted.at(22)[0]["intensity"]


def test_corridor_interlock_waits_then_releases_without_teleport():
    world = {"road_network": {"nodes": [{"id": "a", "name": "入口", "x": 0, "y": 0, "is_exit": True}, {"id": "b", "name": "现场", "x": 12, "y": 0, "is_exit": False}],
                              "edges": [{"id": "ab", "start_node_id": "a", "end_node_id": "b", "width_meters": 4, "status": "open", "live_occupancy": 2}]}}
    vehicle = fleet(world)[0]
    same_node = protect_plan(plan_vehicle(world["road_network"], vehicle, "a"), {"vehicles": [vehicle], "road_network": world["road_network"]}, vehicle["id"])
    assert not same_node["can_apply"] and "已经在该节点" in same_node["notice"]
    plan = protect_plan(plan_vehicle(world["road_network"], vehicle, "b"), {"vehicles": [vehicle], "road_network": world["road_network"]}, vehicle["id"])
    assert plan["hold_for_pedestrians"] and plan["yielding_people"] == 2
    dispatch = SimpleNamespace(id="mission", sequence=1, elapsed_seconds=0, event_type="vehicle.dispatched", payload={**plan, "vehicle_id": vehicle["id"]})
    assert vehicle_runtime(world, [dispatch], 10)[0]["x"] == 0
    assert vehicle_runtime(world, [dispatch], 10)[0]["state"] == "yielding"
    release = SimpleNamespace(id="go", sequence=2, elapsed_seconds=10, event_type="vehicle.traffic_released", payload={"vehicle_id": vehicle["id"], "mission_id": "mission", "planned_duration_seconds": plan["planned_duration_seconds"]})
    traffic = TrafficTimeline([vars(dispatch), vars(release)])
    assert traffic.at(9) == {"ab": vehicle["id"]}
    assert traffic.at(15) == {}
    moving = vehicle_runtime(world, [dispatch, release], 11)[0]
    assert moving["state"] == "moving" and 0 < moving["x"] < 12


def test_spraying_is_a_timed_command_with_real_environment_and_replay(exercise):
    client, headers, _, root, _, _, clock, tick, start = exercise
    state = start()["simulation"]
    vehicle = state["vehicles"][0]
    plans = [plan_vehicle(state["road_network"], vehicle, n["id"]) for n in state["road_network"]["nodes"]
             if action_plan(state["world"], state, {**vehicle, "x": n["x"], "y": n["y"]}, "spray")["can_apply"]]
    route = next(p for p in plans if p["can_apply"])
    sent = client.post(root + '/vehicles', headers=headers, json={"vehicle_id": vehicle["id"], "command": "dispatch", "target_node_id": route["target_node_id"]})
    assert sent.status_code == 200, sent.text
    arrived = tick(clock["t"] + route["planned_duration_seconds"] + 1)
    before = arrived["simulation"]["fire"]
    request = {"command_id": "spray-once-001", "kind": "vehicle.command", "arguments": {"vehicle_id": vehicle["id"], "command": "spray"}}
    begun = client.post(root + '/commands', headers=headers, json=request)
    assert begun.status_code == 200, begun.text
    assert begun.json()["commands"][0]["status"] == "executing"
    retry = client.post(root + '/commands', headers=headers, json=request).json()
    assert retry["latest_event_sequence"] == begun.json()["latest_event_sequence"]
    at = clock["t"]
    midway = tick(at + 10)
    assert midway["simulation"]["fire"]["intensity"] < before["intensity"]
    assert midway["simulation"]["fire"]["smoke_radius"] < before["smoke_radius"]
    assert midway["commands"][0]["status"] == "executing"
    finished = tick(at + 46)
    assert finished["commands"][0]["status"] == "completed"
    assert finished["simulation"]["vehicles"][0]["service"] is None
    assert len([e for e in finished["events"] if e["event_type"] == "vehicle.action_completed"]) == 1
    historical = client.get(root + f'/replay?at_seconds={at + 10}', headers=headers).json()
    assert historical["simulation"]["fire"] == midway["simulation"]["fire"]
    assert historical["simulation"]["vehicles"][0]["service"]["status"] == "executing"


def test_patient_must_be_counted_loaded_driven_and_handed_over(exercise):
    client, headers, _, root, public, code, clock, tick, start = exercise
    state = start()
    # Restore the scenario's restricted south corridor before the training route.
    for edge in state["simulation"]["road_network"]["edges"]:
        if edge["status"] != "open":
            response = client.post(root + '/roads/' + edge["id"] + '/reopen', headers=headers)
            assert response.status_code == 200, response.text
    person = next(p for p in state["simulation"]["residents"] if p["vulnerable"])
    ambulance = state["simulation"]["vehicles"][1]
    load = {"command_id": "medical-load-001", "kind": "vehicle.command", "arguments": {"vehicle_id": ambulance["id"], "command": "load", "resident_id": person["id"]}}
    assert client.post(root + '/commands', headers=headers, json=load).status_code == 409
    assert client.post(root + '/residents', headers=headers, json={"resident_ids": [person["id"]], "exit": "south", "action": "evacuate"}).status_code == 200
    arrived = tick(clock["t"] + 500)
    resident = next(p for p in arrived["simulation"]["residents"] if p["id"] == person["id"])
    assert resident["status"] == "evacuated"
    member = client.post(public + '/join?code=' + code, json={"role": "居民代表", "display_name": "清点员"}).json()
    counted = client.post(public + '/actions?code=' + code, json={"role": "居民代表", "action": "resident_counted", "message": "已核验集合点居民身份", "participant_token": member["token"], "resident_ids": [person["id"]]})
    assert counted.status_code == 200, counted.text
    load["command_id"] = "medical-load-002"
    begun = client.post(root + '/commands', headers=headers, json=load)
    assert begun.status_code == 200, begun.text
    service = begun.json()["simulation"]["vehicles"][1]["service"]
    assert service["approach_seconds"] > 0
    assert begun.json()["commands"][0]["status"] == "executing"
    at = clock["t"]
    pickup = tick(at + service["approach_seconds"] + 1)
    picked = next(p for p in pickup["simulation"]["residents"] if p["id"] == person["id"])
    assert picked["medical_transfer"]["phase"] == "loading"
    assert (picked["x"], picked["y"]) != (resident["x"], resident["y"])
    boarding = tick(at + service["duration_seconds"] - 4)
    boarding_person = next(p for p in boarding["simulation"]["residents"] if p["id"] == person["id"])
    assert boarding_person["medical_transfer"]["phase"] == "boarding"
    assert service["loading_position"] and service["boarding_position"]
    assert boarding_person["height"] > 0
    loaded = tick(at + service["duration_seconds"] + 1)
    ambulance = loaded["simulation"]["vehicles"][1]
    assert ambulance["passenger"]["id"] == person["id"]
    assert not ambulance["service_options"]["handover"]["can_apply"]
    other = next(n for n in loaded["simulation"]["road_network"]["nodes"] if n["is_exit"] and n["id"] != ambulance["passenger"]["pickup_node_id"])
    route = client.post(root + '/vehicles', headers=headers, json={"vehicle_id": ambulance["id"], "command": "dispatch", "target_node_id": other["id"]})
    assert route.status_code == 200, route.text
    remaining = route.json()["simulation"]["vehicles"][1]["remaining_seconds"]
    moved = tick(clock["t"] + remaining + 1)
    assert moved["simulation"]["vehicles"][1]["service_options"]["handover"]["can_apply"]
    handover = client.post(root + '/commands', headers=headers, json={"command_id": "handover-001", "kind": "vehicle.command", "arguments": {"vehicle_id": ambulance["id"], "command": "handover"}})
    assert handover.status_code == 200, handover.text
    assert handover.json()["commands"][0]["status"] == "executing"
    done = tick(clock["t"] + 9)
    assert done["commands"][0]["status"] == "completed"
    assert done["simulation"]["vehicles"][1]["passenger"] is None
    assert done["simulation"]["medical_transfers"][0]["phase"] == "delivered"
    assert done["simulation"]["summary"]["evacuated"] == loaded["simulation"]["summary"]["evacuated"]


def test_live_walkers_clear_reserved_corridor_before_vehicle_moves(exercise):
    client, headers, _, root, _, _, clock, tick, start = exercise
    data = start()
    assigned = client.post(root + '/residents', headers=headers, json={"resident_ids": [p["id"] for p in data["simulation"]["residents"]], "exit": "north", "action": "evacuate"})
    assert assigned.status_code == 200, assigned.text
    candidate = None
    for _ in range(12):
        state = tick(clock["t"] + 10)["simulation"]
        for vehicle in state["vehicles"]:
            for node in state["road_network"]["nodes"]:
                plan = protect_plan(plan_vehicle(state["road_network"], vehicle, node["id"]), state, vehicle["id"])
                if plan["can_apply"] and plan["hold_for_pedestrians"]:
                    candidate = (vehicle, node, plan)
                    break
            if candidate: break
        if candidate: break
    assert candidate, "Example community must expose at least one occupied vehicle corridor"
    vehicle, node, plan = candidate
    result = client.post(root + '/vehicles', headers=headers, json={"vehicle_id": vehicle["id"], "command": "dispatch", "target_node_id": node["id"]})
    assert result.status_code == 200, result.text
    initial = next(v for v in result.json()["simulation"]["vehicles"] if v["id"] == vehicle["id"])
    assert initial["state"] == "yielding"
    occupied_ids = {p["id"] for p in result.json()["simulation"]["residents"] if p.get("current_edge_id") in plan["route_edge_ids"]}
    for _ in range(25):
        current = tick(clock["t"] + 2)["simulation"]
        controlled = next(v for v in current["vehicles"] if v["id"] == vehicle["id"])
        on_roads = {p["id"] for p in current["residents"] if p.get("current_edge_id") in plan["route_edge_ids"]}
        assert on_roads.issubset(occupied_ids), "New pedestrians cannot enter a reserved corridor"
        if controlled["state"] != "yielding":
            assert controlled["state"] == "moving" and not on_roads
            break
        assert (controlled["x"], controlled["y"]) == (initial["x"], initial["y"])
    else:
        raise AssertionError("Vehicle was not released after pedestrians cleared")


def test_clock_cut_records_arrival_and_finished_service_without_scheduler_tick(exercise):
    """A pause or end can win the race against the next periodic engine tick."""
    client, headers, _, root, _, _, clock, _, start = exercise
    scene = start()['simulation']
    truck = scene['vehicles'][0]
    options = (plan_vehicle(scene['road_network'], truck, n['id']) for n in scene['road_network']['nodes']
               if action_plan(scene['world'], scene, {**truck, 'x': n['x'], 'y': n['y']}, 'spray')['can_apply'])
    route = next(plan for plan in options if plan['can_apply'])
    sent = client.post(root + '/vehicles', headers=headers, json={
        'vehicle_id': truck['id'], 'command': 'dispatch', 'target_node_id': route['target_node_id']})
    assert sent.status_code == 200, sent.text
    clock['t'] += route['planned_duration_seconds'] + 1
    paused = client.patch(root + '/state', headers=headers, json={'action': 'pause'}).json()
    assert sum(e['event_type'] == 'vehicle.arrived' for e in paused['events']) == 1
    assert client.patch(root + '/state', headers=headers, json={'action': 'resume'}).is_success
    response = client.post(root + '/commands', headers=headers, json={
        'command_id': 'spray-cut-001', 'kind': 'vehicle.command',
        'arguments': {'vehicle_id': truck['id'], 'command': 'spray'}})
    assert response.is_success
    clock['t'] = response.json()['simulation']['vehicles'][0]['service']['ends_at_seconds']
    frozen = client.patch(root + '/state', headers=headers, json={'action': 'end'}).json()
    assert frozen['simulation']['vehicles'][0]['service'] is None
    assert sum(e['event_type'] == 'vehicle.action_completed' for e in frozen['events']) == 1
    assert sum(e['event_type'] == 'vehicle.arrived' for e in frozen['events']) == 1
    assert frozen['events'][0]['event_type'] == 'drill.ended'


def test_service_receipt_selects_requested_action_even_when_arrival_is_settled_first(exercise):
    client, headers, _, root, _, _, clock, _, start = exercise
    scene = start()['simulation']
    truck = scene['vehicles'][0]
    plans = [plan_vehicle(scene['road_network'], truck, n['id']) for n in scene['road_network']['nodes']
             if action_plan(scene['world'], scene, {**truck, 'x': n['x'], 'y': n['y']}, 'spray')['can_apply']]
    route = next(plan for plan in plans if plan['can_apply'])
    assert client.post(root + '/vehicles', headers=headers, json={
        'vehicle_id': truck['id'], 'command': 'dispatch', 'target_node_id': route['target_node_id']}).is_success
    clock['t'] += route['planned_duration_seconds'] + 1
    response = client.post(root + '/commands', headers=headers, json={
        'command_id': 'service-wins-001', 'kind': 'vehicle.command',
        'arguments': {'vehicle_id': truck['id'], 'command': 'spray'}})
    assert response.is_success
    events = response.json()['events']
    receipt = next(e for e in events if e['event_type'] == 'command.accepted')
    action = next(e for e in events if e['event_type'] == 'vehicle.action_started')
    arrived = next(e for e in events if e['event_type'] == 'vehicle.arrived')
    assert arrived['sequence'] < action['sequence'] < receipt['sequence']
    assert receipt['message'] == action['message']
    assert response.json()['commands'][0]['status'] == 'executing'


def test_water_target_preserves_ignition_height_and_nearest_live_hazard(monkeypatch):
    from app.services import vehicle_rescue
    source = dict(id='w', name='北水源', x=0., y=0., hose_length=3., connection_position={},
                  hose_points=[], can_connect=True)
    monkeypatch.setattr(vehicle_rescue, 'connection_options', lambda *_: [source])
    world = dict(schema_version=3, objects=[], fire_origin=dict(x=0., y=1.),
                 fire_source={'ignition_position': dict(x=8., y=2., height=1.1)})
    vehicle = dict(kind='firetruck', state='arrived', x=0., y=0.)
    fire = dict(intensity=85)
    fixed = action_plan(world, {'fire': fire}, vehicle, 'spray')
    assert fixed['target'] == world['fire_source']['ignition_position']
    fire['sources'] = [
        dict(hazard_id='out', origin=[1., 0., .2], intensity=0),
        dict(hazard_id='far', origin=[12., 5., 0.], intensity=85),
        dict(hazard_id='near', origin=[4., 5., 2.35], intensity=22),
    ]
    plan = action_plan(world, {'fire': fire}, vehicle, 'spray')
    assert plan['hazard_id'] == 'near' and plan['target'] == dict(x=4., y=5., height=2.35)
    world['map_incidents'] = [dict(id='near', location='西侧树冠')]
    fire['sources'][2]['burn_center'] = [5.2, 5., 2.35]
    drift = action_plan(world, {'fire': fire}, vehicle, 'spray')
    assert drift['target'] == dict(x=5.2, y=5., height=2.35)
    assert drift['target_label'] == '西侧树冠'
    assert plan['target']['x'] == 4.
    fire['sources'][2]['intensity'] = 0
    assert action_plan(world, {'fire': fire}, vehicle, 'spray')['hazard_id'] == 'far'
    assert plan['hazard_id'] == 'near'
    world['indoor_environment'] = {'kitchen': True}
    assert not action_plan(world, {'fire': fire}, vehicle, 'spray')['can_apply']


def test_secondary_fire_water_receipt_cooling_and_independent_release():
    from app.services.agent_release import suppression_blocker
    from app.services.vehicle_rescue import rescue_projection
    from app.services.water_resources import effective_spray, spray_targets

    # Two simultaneously burning sources. The truck is assigned to the second.
    world = {'parameters': {}, 'ignition_mode': 'map'}
    truck = {'id': 'firetruck-1'}
    events = [
        dict(sequence=i, elapsed_seconds=0, event_type='fire.ignited',
             payload={'origin': [i * 10, 1, 0], 'hazard_id': name, 'reason': 'map', 'task_id': name})
        for i, name in enumerate(['shed', 'tree'], 1)
    ]
    events.append(dict(sequence=3, elapsed_seconds=1, event_type='vehicle.action_started',
                       payload={'vehicle_id': truck['id'], 'action_id': 'jet', 'action': 'spray',
                                'duration_seconds': 45, 'hazard_id': 'tree'}))
    events.append(dict(sequence=4, elapsed_seconds=19, event_type='task.completed',
                       payload={'task_id': 'shed'}))
    timeline = EnvironmentTimeline(world, events)

    def at(seconds):
        fire, env = timeline.at(seconds)
        return rescue_projection(world, [SimpleNamespace(**e) for e in events], seconds, [truck],
                                 {'fire': fire, 'environment': env, 'residents': []})

    spraying = at(4)
    first, second = spraying['fire']['sources']
    assert first['intensity'] > 18 > second['intensity'] > 0
    vehicle = spraying['vehicles'][0]
    assert effective_spray(spraying, vehicle)
    assert not vehicle['service'].get('cooling')
    assert '另有 1 处' in suppression_blocker({'simulation': spraying})
    cooling = at(12)
    service = cooling['vehicles'][0]['service']
    assert service['hazard_id'] == 'tree' and service['cooling'] and service['other_fires'] == 1
    assert '停止喷水' in service['reason'] and service['remaining_seconds'] == 34
    assert cooling['fire']['intensity'] > 0 and cooling['fire']['sources'][1]['intensity'] == 0
    assert '另有 1 处' in suppression_blocker({'simulation': cooling})
    after = at(20)
    assert after['vehicles'][0]['service']['other_fires'] == 0
    assert suppression_blocker({'simulation': after}) is None
    assert not at(46)['environment']['water_suppression']
    assert spray_targets(cooling['fire'], {})[0]['hazard_id'] == 'shed'
    assert spray_targets(cooling['fire'], {'hazard_id': 'missing'}) == ({}, 1)
    assert spray_targets({'intensity': 0}, {}) == ({'intensity': 0}, 0)
