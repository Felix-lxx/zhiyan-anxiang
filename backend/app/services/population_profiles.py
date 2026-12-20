"""Independent, reproducible member needs frozen with each new community world."""
from collections import Counter
from random import Random

from sqlalchemy import select

from app.models.domain import MapObject
from app.services.indoor_layout import kitchen_rooms


TRAIT_LABELS = {'mobility':'需协助行动', 'direct_contact':'需直接联系', 'sleeping':'夜间熟睡'}


def validate_placements(session, map_version, parameters):
    placed = (parameters.get('population_profile') or {}).get('placed_members', [])
    if not placed:
        return
    buildings = {item.id: item for item in session.scalars(select(MapObject).where(
        MapObject.community_version_id == map_version, MapObject.id.in_({p['building_id'] for p in placed})))
        if item.object_type.value == 'building'}
    reserved = Counter()
    for item in placed:
        building = buildings.get(item['building_id'])
        if not building or item['floor'] > int(building.properties.get('floors', 6)):
            raise ValueError('指定成员的楼栋或楼层不在当前底图。')
        if parameters.get('fire_source_type') != 'kitchen':
            if not item.get('room_key'):
                continue
            if parameters.get('fire_source_type') != 'outdoor_point':
                raise ValueError('指定户门需要有户型的室内或巡检案例。')
        prop = building.properties
        layout = kitchen_rooms({
            'id': building.id, 'x': building.geometry['x'], 'y': building.geometry['y'],
            'width': max(2, min(20, float(prop.get('width', 5)))),
            'depth': max(2, min(20, float(prop.get('depth', 3)))), 'properties': prop,
        }, max(.4, float(prop.get('stair_width', parameters.get('stair_width', 1.2)))))
        key = item.get('room_key')
        if key not in layout:
            raise ValueError('指定成员必须选择本栋该楼层的有效房间。')
        address = (building.id, item['floor'], key)
        reserved[address] += 1
        if reserved[address] > layout[key]['capacity']:
            raise ValueError('指定成员超过该房间容量。')


def assign_profiles(people, parameters):
    count = len(people)
    seed = int(parameters.get('simulation_seed', 2026))
    configured = parameters.get('population_profile')
    profile = {
        'mobility_count': 1, 'direct_contact_count': max(1, count//5),
        'sleeping_count': max(1, count//3), 'awake_preparation_seconds':8,
        'sleeping_preparation_seconds':25, 'walking_speed':1.25, 'mobility_walking_speed':.65,
    }
    profile.update(configured or {})
    placements = profile.get('placed_members', [])
    members = {}
    # Independent streams: adjusting one need does not reshuffle the other two.
    for offset, (trait, field) in enumerate((('mobility','mobility_count'),
                                           ('direct_contact','direct_contact_count'),
                                           ('sleeping','sleeping_count'))):
        fixed = {index for index, member in enumerate(placements) if member[trait]}
        indices = list(range(len(placements), count))
        Random(f'{seed}:{trait}:{offset}').shuffle(indices)
        members[trait] = fixed | set(indices[:profile[field]-len(fixed)])
    for index, person in enumerate(people):
        traits = [trait for trait in TRAIT_LABELS if index in members[trait]]
        child = index<len(placements) and placements[index]['age']<18
        mobility, sleeping = 'mobility' in traits, 'sleeping' in traits
        person.update(
            traits=traits+(['child'] if child else []), profile='mobility' if mobility else 'hearing' if 'direct_contact' in traits else 'sleeping' if sleeping else 'standard',
            profile_label=' · '.join([TRAIT_LABELS[trait] for trait in traits]+(['未成年人需陪同'] if child else [])) or '自主行动',
            vulnerable=mobility or child, notification_need='direct_contact' if 'direct_contact' in traits else 'standard',
            walking_speed=profile['mobility_walking_speed'] if mobility else profile['walking_speed'],
            preparation_seconds=profile['sleeping_preparation_seconds'] if sleeping else profile['awake_preparation_seconds'],
        )
    return {'version':1, 'configuration':profile, 'configured':bool(configured),
            'overlap_count':sum(len(person['traits'])>1 for person in people)}
