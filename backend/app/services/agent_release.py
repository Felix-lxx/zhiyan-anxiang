"""Deterministic building release waves shared by planning and execution."""
from copy import deepcopy
from app.services.water_resources import source_available, spray_targets


def staged_release(groups, population, resource_steps, spray_id, water_source_id=None, *, release_policy=None, routes=None):
    """Freeze either assembly-serial or live-corridor release dependencies.

    One building is one wave: a building-wide broadcast must not release half
    a nominal batch early. New conditional worlds wait for accepted departure,
    then recheck corridor load; legacy worlds still wait for assembly arrival.
    Escort capacity is independently enforced by compile_graph.
    """
    waves = {}
    for group in groups:
        for resident_id in group['resident_ids']:
            building_id = population[resident_id].get('building_id') or 'outdoor'
            waves.setdefault(building_id, []).append((group, resident_id))
    result, robot = [], deepcopy(resource_steps)
    # Use the same building order as the robot route/battery preview. Changing
    # that order would invalidate the planned segments and arrival estimates.
    order = [step.get('building_id') for step in robot if step.get('arguments', {}).get('command') == 'move']
    waves = {key: waves[key] for key in dict.fromkeys([*order, *waves]) if key in waves}
    previous = []
    conditional = bool(release_policy and release_policy.get('mode') == 'shared_corridor')
    for wave_index, (building_id, members) in enumerate(waves.items()):
        wave_spray_id = spray_id
        if wave_index:
            wave_spray_id = f"{members[0][0]['id']}-suppression-{wave_index + 1}"
            robot.append({'id': wave_spray_id, 'label': f'第 {wave_index + 1} 批放行前核对并接续喷水',
                'kind': 'vehicle.command', 'arguments': {'command':'spray','vehicle_id':'firetruck-1',
                    **({'water_source_id': water_source_id} if water_source_id else {})},
                'depends_on': [] if conditional else list(previous),
                **({'release_after':list(previous)} if conditional else {}),
                'resident_ids': [], 'route_edge_ids': []})
            if conditional and release_policy.get('version', 1) >= 2:
                robot[-1].update(release_gate=deepcopy(release_policy),
                    route_edge_ids=sorted({eid for prior in result if prior['id'] in previous
                                           for eid in prior.get('route_edge_ids', [])}))
        wave_groups = {}
        for group, resident_id in members:
            key = group['id']
            if key not in wave_groups:
                copy = deepcopy(group)
                copy.update(id=f"{key}-wave-{wave_index + 1}", resident_ids=[],
                            release_wave=wave_index + 1, building_id=building_id,
                            release_condition='active_suppression',
                            release_water_source_id=water_source_id,
                            depends_on=[*group.get('depends_on', []), *([] if conditional else previous), *([wave_spray_id] if wave_spray_id else [])])
                wave_groups[key] = copy
            wave_groups[key]['resident_ids'].append(resident_id)
        if conditional:
            for group in wave_groups.values():
                group.update(release_after=list(previous), release_gate=deepcopy(release_policy))
                if routes is not None:
                    group['route_edge_ids'] = sorted({eid for pid in group['resident_ids']
                        for eid in routes[group['exit']][pid].get('route_edge_ids', [])})
        broadcast = next((step for step in robot if step.get('building_id') == building_id
                          and step.get('arguments', {}).get('command') == 'broadcast'), None)
        for step in robot:
            if step.get('building_id') == building_id and step.get('arguments', {}).get('command') == 'move':
                # Travel may overlap the previous building's evacuation. Keep
                # the original preceding broadcast dependency so the same robot
                # cannot leave before it has finished its current announcement.
                # The next broadcast, rather than travel, owns the release gate.
                step['depends_on'] = list(dict.fromkeys([
                    *step.get('depends_on', []),
                    *([spray_id] if not wave_index and spray_id else [])]))
        if broadcast:
            broadcast['depends_on'] = list(dict.fromkeys([
                *broadcast.get('depends_on', []), *([] if conditional else previous),
                *([wave_spray_id] if wave_spray_id else [])]))
            if conditional:
                broadcast.update(release_after=list(previous), release_gate=deepcopy(release_policy),
                    release_condition='active_suppression', release_water_source_id=water_source_id,
                    gate_resident_ids=[pid for group in wave_groups.values() for pid in group['resident_ids']],
                    route_edge_ids=sorted({eid for group in wave_groups.values() for eid in group.get('route_edge_ids', [])}))
        for group in wave_groups.values():
            group['label'] = f"第 {wave_index + 1} 批 · {group['label'].rsplit(' · ', 1)[0]} · {len(group['resident_ids'])} 人"
            if broadcast:
                group['depends_on'].append(broadcast['id'])
            result.append(group)
        previous = [group['id'] for group in wave_groups.values()]
    return result, robot


def hazard_cleared(data):
    fire = data['simulation'].get('fire', {})
    return fire.get('intensity', float('inf')) <= 0 and fire.get('smoke_radius', float('inf')) <= 0


def suppression_blocker(data, water_source_id=None):
    if hazard_cleared(data):
        return None
    environment = data['simulation'].get('environment', {})
    vehicle = next((item for item in data['simulation'].get('vehicles', [])
                    if item.get('id') == 'firetruck-1'), {})
    if not source_available(environment, (vehicle.get('service') or {}).get('water_source')):
        return '供水不可用，暂停后续放行，请选择备用水源并重新比较撤离方案。'
    if (vehicle.get('service') or {}).get('action') != 'spray':
        return '当前未持续有效喷水，暂停后续放行，请检查消防车或调整方案。'
    active_source = (vehicle['service'].get('water_source') or {}).get('id')
    if water_source_id and active_source != water_source_id:
        return '当前供水与已批准方案不一致，请重新比较并确认水源后放行。'
    if not environment.get('water_suppression'):
        return '供水或喷水作用尚未生效，暂停后续放行，请核对水源与处置回执。'
    _, others = spray_targets(data['simulation'].get('fire', {}), vehicle['service'])
    if others:
        return f'另有 {others} 处火情未受喷水压制，暂停后续放行，请核对火点和撤离路线。'
    return None
