"""Timed on-scene actions and patient custody, derived from the event ledger."""
from copy import deepcopy
import math
from app.services.drill_simulation import clear_segment
from app.services.vehicle_dispatch import plan_vehicle, vehicle_runtime
from app.services.water_resources import connection_options, spray_targets

ACTION_LABELS = {"spray": "喷水压制", "load": "接近并上车", "handover": "出口医疗移交"}


def project_rescue_state(world, events, elapsed, simulation):
    """One read-only projection for configuration preview, live drills and branches."""
    state = rescue_projection(world, events, elapsed, vehicle_runtime(world, events, elapsed), simulation)
    state["rescue_projection_version"] = 1
    state["navigation_geometry_version"] = 1
    for vehicle in state["vehicles"]:
        if vehicle["state"] == "yielding":
            occupants = [p for p in state["residents"] if p.get("current_edge_id") in vehicle["route_edge_ids"]]
            helpers = [h for h in state.get("helpers", []) if h.get("edge_id") in vehicle["route_edge_ids"]]
            vehicle["waiting_people"] = len(occupants) + len(helpers)
            names = "、".join(p["label"] for p in occupants[:3])
            vehicle["reason"] = f"通道内还有 {vehicle['waiting_people']} 人" + (f"（{names}）" if names else "") + "；入口已暂停放行，清空后自动出发。"
            if any(p["status"] == "missing" for p in occupants):
                vehicle["reason"] += "其中有失联人员，请先安排搜索会合，或取消行程后改选目标。"
        vehicle["service_options"] = {action: action_plan(world, state, vehicle, action) for action in (["spray"] if vehicle["kind"] == "firetruck" else ["handover"])}
    state["transfer_candidates"] = [{"id": p["id"], "label": p["label"], "exit": p.get("exit"), "eligible": bool(p.get("counted")),
                                     "reason": "已核验，可以接运" if p.get("counted") else "先在集合点完成清点"}
                                    for p in state["residents"] if p["status"] == "evacuated" and not p.get("medical_transfer") and (p["vulnerable"] or p.get("smoke_exposure", 0) > 5)]
    return state


def rescue_projection(world, events, elapsed, vehicles, simulation):
    vehicles = deepcopy(vehicles)
    history = sorted((e for e in events if e.elapsed_seconds <= elapsed), key=lambda e: (e.elapsed_seconds, e.sequence))
    ends = {e.payload.get("action_id"): e for e in history if e.event_type in {"vehicle.action_completed", "vehicle.action_stopped"}}
    actions, transfers = [], {}
    fleet = {v["id"]: v for v in vehicles}
    for vehicle in vehicles: vehicle.update(service=None, passenger=None, rescue_actions=[])
    for event in history:
        if event.event_type != "vehicle.action_started": continue
        data = event.payload; vehicle = fleet.get(data["vehicle_id"])
        if not vehicle: continue
        end = ends.get(data["action_id"])
        duration = data["duration_seconds"]
        stop_at = end.elapsed_seconds if end else elapsed
        progress = min(1., max(0., (stop_at - event.elapsed_seconds) / max(1, duration)))
        status = "completed" if end and end.event_type.endswith("completed") else "cancelled" if end else "executing"
        action = {**deepcopy(data), "id": data["action_id"], "label": ACTION_LABELS[data["action"]], "status": status, "progress": progress,
                  "starts_at_seconds": event.elapsed_seconds, "ends_at_seconds": event.elapsed_seconds + duration,
                  "remaining_seconds": max(0, event.elapsed_seconds + duration - elapsed) if not end else 0,
                  "reason": end.message if end else f"{ACTION_LABELS[data['action']]}进行中"}
        if not end and data['action'] == 'spray' and action['remaining_seconds'] > 0:
            target, others = spray_targets(simulation.get('fire', {}), action)
            if target.get('intensity') == 0:
                action.update(cooling=True, other_fires=others,
                              reason=f'另有 {others} 处火情，可停止喷水后重新部署。' if others else '目标火点已压制，正在冷却。')
        actions.append(action); vehicle["rescue_actions"].append(action)
        if not end: vehicle["service"] = action
        if data["action"] == "load" and status != "cancelled":
            phase = "onboard" if status == "completed" else "pickup" if elapsed - event.elapsed_seconds < data.get("approach_seconds", 0) else "loading"
            if status == 'executing' and data.get('loading_position') and elapsed >= event.elapsed_seconds+duration-8:
                phase='boarding'
            if status == "executing":
                action["reason"] = "担架组正前往集合点接人" if phase == "pickup" else "正在车边完成装载交接" if elapsed >= action["ends_at_seconds"] - 8 else "担架组正沿集合通道返回救护车"
            transfers[data["resident_id"]] = {"phase": phase, "vehicle_id": vehicle["id"],
                                              "resident_id": data["resident_id"], "label": data["resident_label"], "action": action}
            if status == "completed":
                vehicle["passenger"] = {"id": data["resident_id"], "label": data["resident_label"], "pickup_node_id": data["pickup_node_id"]}
        elif data["action"] == "handover" and status != "cancelled":
            transfers[data["resident_id"]] = {"phase": "delivered" if status == "completed" else "handing_over", "vehicle_id": vehicle["id"], "resident_id": data["resident_id"],
                                              "label": data["resident_label"], "position": data["position"], "action": action}
            if status == "completed": vehicle["passenger"] = None
    # The walker checkpoint remains untouched; custody is a presentation projection
    # over residents already evacuated and counted at the assembly point.
    residents = []
    for resident in simulation["residents"]:
        transfer = transfers.get(resident["id"])
        if not transfer: residents.append(resident); continue
        person = {**resident, "medical_transfer": {k: v for k, v in transfer.items() if k != "action"}, "node_id": None, "current_edge_id": None}
        vehicle = fleet[transfer["vehicle_id"]]
        if transfer["phase"] == "pickup":
            person.update(node_id=resident.get("node_id"), behavior="在集合点等待担架组到达", last_location="集合点接运位置")
        elif transfer["phase"] == "loading":
            action = transfer["action"]
            approach = action.get("approach_seconds", 0)
            person.update(point_on_route(action["pickup_points"], min(1., max(0., (elapsed - action["starts_at_seconds"] - approach) / max(1, action["duration_seconds"] - approach - 8)))))
            person.update(route_points=action["pickup_points"], behavior="担架组沿集合通道接近救护车，上车后再安排出口", last_location="集合点至救护车接运通道")
        elif transfer['phase'] == 'boarding':
            action=transfer['action'];stage=action['loading_position']
            progress=min(1.,max(0.,(elapsed-action['ends_at_seconds']+8)/8))
            person.update(point_on_route([stage,action['boarding_position']],progress))
            person.update(height=progress*.14,behavior='担架底架收折，沿装载方向进入救护车',last_location='救护车装载交接区')
        elif transfer["phase"] == "onboard":
            person.update(x=vehicle["x"], y=vehicle["y"], height=0, route_points=vehicle["route_points"], behavior="已在救护车内，等待出口医疗移交", last_location=vehicle["name"])
        elif transfer["phase"] == "handing_over":
            points = [{"x": vehicle["x"], "y": vehicle["y"]}, transfer["position"]]
            person.update(point_on_route(points, transfer["action"]["progress"]))
            person.update(route_points=points, behavior="正在出口卸载并办理医疗移交", last_location="出口医疗接应点")
        else:
            person.update(**transfer["position"], height=0, route_points=[], behavior="已完成出口医疗移交", last_location="出口医疗接应点")
        residents.append(person)
    for vehicle in vehicles:
        vehicle["rescue_action_count"] = len(vehicle["rescue_actions"])
        vehicle["rescue_actions"] = vehicle["rescue_actions"][-6:]
    return {**simulation, "vehicles": vehicles, "residents": residents, "rescue_actions": actions,
            "medical_transfers": [{k: v for k, v in t.items() if k != "action"} for t in transfers.values()]}


def point_on_route(points, fraction):
    if not points: return {}
    lengths = [math.hypot(b["x"] - a["x"], b["y"] - a["y"]) for a, b in zip(points, points[1:])]
    remaining = sum(lengths) * fraction
    for a, b, length in zip(points, points[1:], lengths):
        if remaining <= length:
            ratio = remaining / max(.0001, length)
            return {"x": a["x"] + (b["x"] - a["x"]) * ratio, "y": a["y"] + (b["y"] - a["y"]) * ratio, "height": 0}
        remaining -= length
    return {"x": points[-1]["x"], "y": points[-1]["y"], "height": 0}


def action_plan(world, state, vehicle, action, resident_id=None, water_source_id=None):
    """Return the same blockers to both UI and authoritative command validation."""
    base = {"action": action, "can_apply": False, "notice": "", "duration_seconds": 0}
    def denied(message): return {**base, "notice": message}
    if not world or world.get("schema_version", 0) < 3: return denied("请在连续空间场次中使用到场处置。")
    if vehicle["state"] not in {"idle", "arrived"}: return denied("请等待车辆停稳后执行到场处置。")
    if vehicle.get("service"): return denied("当前处置尚未结束，请先停止或等待完成。")
    if action == "spray":
        if world.get('indoor_environment'): return denied('厨房位于楼内，当前消防车仅支持室外直达喷水；请完成燃气切断与室内疏散任务。')
        if vehicle["kind"] != "firetruck": return denied("喷水任务需要消防车。")
        if state["fire"]["intensity"] <= 0: return denied("当前火势已压制，无需重复喷水。")
        base['water_sources'] = connection_options(world, state, vehicle)
        obstacles = [o for o in world["objects"] if o["type"] == "building"]
        origin = (world.get("fire_source") or {}).get("ignition_position") or world["fire_origin"]
        position = (vehicle["x"], vehicle["y"])
        def center(fire):
            return fire.get('burn_center') or fire['origin']

        candidates = [src for src in state['fire'].get('sources', []) if src['intensity'] > 0
                      and clear_segment(position, center(src)[:2], obstacles)]
        if candidates:
            source = min(candidates, key=lambda s: math.dist(position, center(s)[:2]))
            aim = center(source)
            origin = dict(x=aim[0], y=aim[1])
            if len(aim) > 2:
                origin['height'] = aim[2]
            base['hazard_id'] = source['hazard_id']
        elif state['fire'].get('sources'):
            return denied('当前火点均被楼体遮挡，请调整车辆位置或核对楼内处置任务。')
        if water_source_id and not any(item['id'] == water_source_id for item in base['water_sources']):
            return denied('所选水源不属于本场冻结场景，请重新选择。')
        water = [item for item in base['water_sources'] if item['can_connect'] and
                 (not water_source_id or item['id'] == water_source_id)]
        if not water:
            selected = next((item for item in base['water_sources'] if item['id'] == water_source_id), None)
            return denied(selected['notice'] if selected else '附近没有可用供水连接，请调整停靠位置或选择备用水源。')
        if math.dist(position, (origin["x"], origin["y"])) > 25 or not clear_segment(position, (origin["x"], origin["y"]), obstacles):
            return denied("火点超出射程或中间有楼栋遮挡，请调整停靠节点。")
        hydrant = min(water, key=lambda item: (item['hose_length'], item['id']))
        incident = next((row for row in world.get('map_incidents', [])
                         if row.get('id') == base.get('hazard_id')), None)
        fixed = world.get('fire_source') or {}
        label = (incident.get('location') if incident else None if candidates
                 else fixed.get('label') or fixed.get('name'))
        label = label or f"火点 ({origin['x']:.1f}, {origin['y']:.1f})"
        return {**base, "can_apply": True, "duration_seconds": 45, "target": origin,
                "target_label": label,
                "water_source": {k: hydrant[k] for k in ("id", "name", "x", "y")},
                'hose_points': hydrant['hose_points'], 'hose_length': hydrant['hose_length'],
                'connection_position': hydrant['connection_position'],
                "notice": f"目标 · {label}。连接{hydrant['name']}，水带约 {hydrant['hose_length']:.1f} 米，喷水 45 秒，可提前停止。"}
    if vehicle["kind"] != "ambulance": return denied("接运任务需要救护车。")
    if action == "handover":
        passenger = vehicle.get("passenger")
        if not passenger: return denied("车内没有待移交人员。")
        node = next((n for n in state["road_network"]["nodes"] if n["is_exit"] and math.dist((n["x"], n["y"]), (vehicle["x"], vehicle["y"])) < .1), None)
        if not node: return denied("请先将车内人员送到道路出口的医疗接应点。")
        if node["id"] == passenger["pickup_node_id"]:
            return denied("尚未完成转运，请先驶往另一出口的医疗接应点。")
        return {**base, "can_apply": True, "duration_seconds": 8, "resident_id": passenger["id"], "resident_label": passenger["label"], "position": {"x": vehicle["x"] + 1.5, "y": vehicle["y"]}, "notice": "完成 8 秒医疗移交后解除车内人员占用，并生成交接证据。"}
    if vehicle.get("passenger"): return denied("车内已有人员，请先完成移交。")
    person = next((p for p in state["residents"] if p["id"] == resident_id), None)
    if not person: return denied("请选择集合点已核验、需要接运的人员。")
    if person["status"] != "evacuated" or not person.get("counted"): return denied("该居民尚未到集合点完成清点，不能直接装车。")
    if person.get("medical_transfer"): return denied("该居民已在接运流程中，不能重复接运。")
    if not person["vulnerable"] and person.get("smoke_exposure", 0) <= 5: return denied("请优先选择重点人员或烟气暴露超过 5 的居民。")
    graph = state["spatial_network"]
    target = next((n for n in graph["nodes"] if n["kind"] == "outdoor" and math.dist((n["x"], n["y"]), (vehicle["x"], vehicle["y"])) < .1), None)
    if not target: return denied("请将救护车停到道路节点再接运。")
    # Use only assembly connectors, never send the stretcher through a building
    # or across a live carriageway to reach a distant ambulance.
    network = {"nodes": graph["nodes"], "edges": [e for e in graph["edges"] if e["kind"] == "assembly"],
               "obstacles": [o for o in world["objects"] if o["type"] == "building"]}
    route = plan_vehicle(network, {**person, "kind": "stretcher", "minimum_width": .8,
                                   "speed": .8, "current_edge_id": None}, target["id"])
    if not route["can_apply"]:
        return denied("集合点至车辆的接运通道不可达，请检查同侧停靠节点、通道宽度与转角。" + route["notice"])
    points=route['route_points']
    if len(points)<2:return denied('集合通道没有足够的担架装载空间。')
    last=points[-2];dx,dy=last['x']-vehicle['x'],last['y']-vehicle['y'];length=math.hypot(dx,dy)
    heading=vehicle.get('heading_radians',0.)
    lateral=abs((dx*math.cos(heading)-dy*math.sin(heading))/max(length,.0001))
    longitudinal=abs((dx*math.sin(heading)+dy*math.cos(heading))/max(length,.0001))
    body_exit=min(1.15/max(lateral,.0001),2.6/max(longitudinal,.0001))
    setback=body_exit+2.15
    # Remain on the already validated assembly polyline. No diagonal shortcut
    # to the vehicle or offset into an unvalidated building/traffic corridor.
    if length<=setback+.01:return denied('车辆附近的集合通道不足以容纳担架组，请调整停靠位置或集合点接入距离。')
    stage={**points[-1],'x':vehicle['x']+dx/length*setback,'y':vehicle['y']+dy/length*setback}
    points=[*points[:-1],stage]
    travel=max(1,math.ceil(sum(math.dist((a['x'],a['y']),(b['x'],b['y'])) for a,b in zip(points,points[1:]))/.8))
    return {**base, "can_apply": True, "duration_seconds": travel * 2 + 8, "approach_seconds": travel,
            'loading_position':stage,'boarding_position':{'x':vehicle['x'],'y':vehicle['y']},
            "resident_id": person["id"], "resident_label": person["label"], "pickup_node_id": target["id"], "pickup_points": points,
            "notice": "担架组沿集合通道到车边，再完成 8 秒装载；之后安排驶往出口并移交。"}
