"""Versioned, anonymous community training inputs and event-derived notices.

Profiles are reproducible teaching assumptions, never surveyed resident data.
Broadcast coverage and a human receipt are deliberately different facts.
"""
from copy import deepcopy
from uuid import NAMESPACE_URL, uuid5


def freeze_community(world):
    params = world['parameters']
    if params.get('community_profile') != 'night_shift':
        return
    people = world['residents']
    from app.services.population_profiles import assign_profiles
    population = assign_profiles(people, params)
    houses, buildings = {}, {b['id']: b for b in world['objects']}
    dwellings = {item['kitchen_zone_id']: item
                 for item in (world.get('residential_units') or {}).get('dwellings', [])}
    zone_names = {node['id']: node['name'] for node in world.get('spatial_network', {}).get('nodes', [])}
    for index, person in enumerate(people):
        building = buildings[person['building_id']]
        zone = person.get('start_zone_id', '')
        side = ('东' if zone.endswith(':east') else '西') if world['parameters'].get('fire_source_type') == 'kitchen' else ('东' if person['y'] >= building['y'] else '西')
        key = (person.get('start_zone_id') if world['parameters'].get('fire_source_type') == 'kitchen'
               else f"{building['id']}:{person['floor']}:{side}")
        dwelling = dwellings.get(zone)
        if dwelling:
            key = dwelling['id']
        house_id = str(uuid5(NAMESPACE_URL, 'zhiyan-household:' + key))
        house = houses.setdefault(house_id, {'id': house_id, 'building_id': building['id'],
            'building_name': building['name'], 'floor': person['floor'],
            'label': f"{building['name']} · {person['floor']}层{side}侧训练户",
            'resident_ids': [], 'source': 'simulation'})
        if building.get('properties', {}).get('room_layout'):
            house['label'] = zone_names.get(zone, house['label'])+'训练户'
        if dwelling:
            house.update({field: dwelling[field] for field in (
                'unit_number', 'apartment_number', 'entrance_node_id', 'entrance_zone_id',
                'door_id', 'kitchen_door_id', 'kitchen_zone_id', 'label')})
            house['dwelling_id'] = dwelling['id']
            person['household_entrance_node_id'] = dwelling['entrance_node_id']
        house['resident_ids'].append(person['id'])
        person.update(household_id=house_id, household_label=house['label'])
    origin = world['robot_origin']
    world['response_staff'] = [{'id': f'escort-{i+1}', 'name': f'夜班值守员 {i+1}',
        'role':'物业/网格员', 'available':True, 'source':'simulation', 'origin':deepcopy(origin)}
        for i in range(int(params.get('duty_staff_count', 4)))]
    world['community_training'] = {'version':6, 'source':'simulation', 'population':population,
        'label':'社区夜班模拟画像', 'seed':int(params.get('simulation_seed', 2026)),
        'households':list(houses.values()), 'environment_model':'causal_training_v2',
        'visit_smoke_limit':.15,
        'release_policy': {'mode':params.get('building_release_mode', 'shared_corridor'),
                           'density_limit':55, 'version':2}}


def project_community(world, events, people):
    model = world.get('community_training')
    if not model:
        return None
    residents = {p['id']:p for p in people}
    houses = []
    for house in model['households']:
        sent, received, channels, at, evidence = False, False, [], None, ''
        outcome = None
        for event in events:
            payload = event.payload
            if event.event_type == 'robot.broadcast_completed' and (
                payload.get('building_id') is None or payload['building_id'] == house['building_id']
            ):
                sent = True
                if 'broadcast' not in channels: channels.append('broadcast')
            if payload.get('household_id') != house['id']:
                continue
            if event.event_type == 'participant.household_notified':
                sent = True
                outcome = payload.get('contact_outcome') or 'sent'
                if payload['channel'] not in channels: channels.append(payload['channel'])
                at, evidence = event.elapsed_seconds, payload.get('message', '')
            if event.event_type == 'participant.household_confirmed':
                outcome = 'received'
                received, at, evidence = True, event.elapsed_seconds, payload.get('message', '')
        members = [residents[pid] for pid in house['resident_ids'] if pid in residents]
        houses.append({**house, 'notification_state':'confirmed' if received else 'sent' if sent else 'unnotified',
            'channels':channels, 'last_report_at':at, 'evidence':evidence, 'contact_outcome':outcome,
            'direct_contact_required':any(p.get('notification_need') == 'direct_contact' for p in members),
            'arrived':sum(p.get('status')=='evacuated' for p in members),
            'priority':sum(p['vulnerable'] for p in members),
            'priority_remaining':sum(p['vulnerable'] and p.get('status')!='evacuated' for p in members),
            'assistance_pending':sum(p['vulnerable'] and not p.get('assisted') and p.get('status')!='evacuated' for p in members),
            'members':[{'id':p['id'], 'label':p['label'], 'traits':p.get('traits', []),
                        'profile_label':p.get('profile_label','自主行动'),
                        'walking_speed':p.get('walking_speed'), 'preparation_seconds':p.get('preparation_seconds'),
                        'needs_assistance':bool(p.get('vulnerable')), 'status':p.get('status','waiting')}
                       for p in members],
            'profiles':list(dict.fromkeys(p.get('profile_label', '') for p in members))})
    return {**model, 'households':houses, 'summary':{
        'total':len(houses), 'confirmed':sum(h['notification_state']=='confirmed' for h in houses),
        'unnotified':sum(h['notification_state']=='unnotified' for h in houses),
        'awaiting_confirmation':sum(h['notification_state']=='sent' for h in houses),
        'direct_contact_pending':sum(h['direct_contact_required'] and h['notification_state']!='confirmed' for h in houses),
        'assistance_pending':sum(h['assistance_pending'] for h in houses)},
        'notice':'模拟画像；广播仅表示覆盖。收到通知由现场回执确认，不代表传感器或定位核验。'}


def validate_notice(world, events, payload):
    from fastapi import HTTPException
    if payload.action == 'household_notified' and payload.contact_outcome == 'received':
        raise HTTPException(422, '确认收到须单独提交收到回执，不能用通知记录代替。')
    if payload.action == 'household_confirmed' and payload.contact_outcome not in {None, 'received'}:
        raise HTTPException(422, '无人应答不能确认收到通知。')
    if payload.role not in {'物业/网格员', '居民代表', '应急指挥人员'}:
        raise HTTPException(403, '当前角色不能提交住户通知回执。')
    house = next((h for h in (world.get('community_training') or {}).get('households', [])
                  if h['id']==payload.household_id), None)
    if house is None:
        raise HTTPException(422, '请选择本场冻结的训练住户。')
    if not payload.channel or len(payload.message.strip()) < 6:
        raise HTTPException(422, '请选择通知方式并填写至少六个字的现场回执。')
    view = project_community(world, events, world['residents'])
    item = next(h for h in view['households'] if h['id']==house['id'])
    if payload.action == 'household_confirmed':
        if payload.channel not in item['channels']:
            raise HTTPException(409, '尚无该方式的通知记录，请先完成通知再确认收到。')
        if item['direct_contact_required'] and payload.channel=='broadcast':
            raise HTTPException(409, '本户有需直接联系的居民，请电话或敲门核实后回执。')
