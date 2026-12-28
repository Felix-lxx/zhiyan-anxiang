"""Frozen outdoor patrol geography and operator-facing scene validation."""

from math import dist

from sqlalchemy import select

from app.models.domain import MapObject, RoadEdge, RoadNode
from app.schemas.scene import CustomPatrolParameters
from app.services.fire_sources import InvalidFireSource
from app.services.patrol_visibility import Occluder


class InsufficientObservations(InvalidFireSource):
    """A valid training location with too few consecutive observations."""


BOUNDS = (100, 100)
VERSION = 'patrol_v2'


def effective_edges(edges, parameters):
    """Resolve road overrides once by ID. Never lift a surveyed hard closure implicitly."""
    blocked = set(parameters.get('initial_blocked_edge_ids', []))
    named = [e for e in edges if '南门' in e['name'] and '通道' in e['name']]
    if not named:
        named = [e for e in edges if '南' in e['name'] and ('出口' in e['name'] or '消防' in e['name'])]
    south = {e['id'] for e in named}
    result = []
    for edge in edges:
        status = edge['status']
        if status == 'blocked' or edge['id'] in blocked:
            status = 'blocked'
        elif edge['id'] in south:
            status = parameters.get('south_lane_status', status)
        result.append({**edge, 'status': status})
    return result


def read_patrol_map(session, version_id, *, room_centers=False):
    objects = []
    for obj in session.scalars(select(MapObject).where(MapObject.community_version_id == version_id).order_by(MapObject.id)):
        objects.append({'id': obj.id, 'name': obj.name, 'type': obj.object_type.value, 'x': float(obj.geometry['x']),
                        'y': float(obj.geometry['y']), 'width': max(2, min(20, float(obj.properties.get('width', 5)))),
                        'depth': max(2, min(20, float(obj.properties.get('depth', 3)))), 'floors': int(obj.properties.get('floors', 6))})
    nodes = [{'id': node.id, 'name': node.name, 'x': node.x, 'y': node.y, 'is_exit': node.is_exit}
             for node in session.scalars(select(RoadNode).where(RoadNode.community_version_id == version_id).order_by(RoadNode.id))]
    edges = [{'id': edge.id, 'name': edge.name, 'start_node_id': edge.start_node_id,
              'end_node_id': edge.end_node_id, 'status': edge.status.value, 'width_meters': edge.width_meters}
             for edge in session.scalars(select(RoadEdge).where(RoadEdge.community_version_id == version_id).order_by(RoadEdge.id))]
    from app.services.indoor_layout import kitchen_rooms
    for obj in objects:
        if obj['type']=='building':
            building = session.get(MapObject,obj['id'])
            try:
                rooms = kitchen_rooms({**obj,'properties':building.properties}, max(.4,float(building.properties.get('stair_width',1.2))))
                obj['rooms'] = [{'key':k,'label':r['label'],
                                 **({'x':r['x'],'y':r['y']} if room_centers else {})}
                                for k,r in rooms.items()]
            except (ValueError,TypeError,KeyError):
                obj['rooms'] = []
    return {'bounds_m': BOUNDS, 'objects': objects, 'nodes': nodes, 'edges': edges}


def occluders(objects):
    return tuple(Occluder(obj['id'], obj['x'] - obj['width']/2, obj['y'] - obj['depth']/2,
        obj['x'] + obj['width']/2, obj['y'] + obj['depth']/2,
        max(2.6, obj['floors']*1.92) if obj['type'] == 'building' else 2.6)
        for obj in objects if obj['type'] in {'building', 'charging_shed', 'micro_fire_station'})


def _hazards(config, site):
    walls = occluders(site['objects'])
    result = []
    for index, spec in enumerate([config,*config.additional_hazards],1):
        if spec.latent_s >= spec.detection_deadline_s:
            raise InvalidFireSource('潜伏时间必须短于对应的起火倒计时。')
        item = {'id': f'hazard-{index}', 'type': spec.hazard_type, 'latent_s':spec.latent_s,
                'deadline_s':spec.detection_deadline_s, 'response_window_s':config.response_window_s}
        if spec.hazard_type in {'charging_shed','kitchen'}:
            indoor = spec.hazard_type=='kitchen'
            kind = 'building' if indoor else 'charging_shed'
            obj = next((o for o in site['objects'] if o['id']==config.hazard_object_id and o['type']==kind),None)
            if not obj:
                raise InvalidFireSource('请在当前底图选择有效的报警设施。')
            # The visible panel is outside the facade. The hazard itself never
            # becomes a navigation waypoint or a line-of-sight target.
            side = (obj['x'],obj['y']+obj['depth']/2+.3)
            item.update(target=[*side,1.2],origin=[obj['x'],obj['y'],0.],
                        source='building_panel' if indoor else 'shed_perimeter',
                        location={'object_id':obj['id'],'label':obj['name']},
                        accuracy='楼门报警面板，仅定位楼栋，室内地址由核查或起火事件揭示' if indoor else '棚外告警灯，仅定位充电棚')
            if indoor:
                item['location'].update(floor=config.hazard_floor,room=config.hazard_room)
        else:
            if not spec.ground_point:
                raise InvalidFireSource('请选择室外地面上的隐患位置。')
            point = spec.ground_point
            item.update(target=[point.x,point.y,1.0],origin=[point.x,point.y,0.],
                        source='simulated_outdoor_signal',accuracy='冻结底图地面坐标')
        x,y = item['target'][:2]
        if not (0<=x<=100 and 0<=y<=100) or any(wall.contains_ground(x,y) for wall in walls):
            raise InvalidFireSource('隐患或告警面板位于实体建筑、充电棚、消防站内部或底图外，请重新选择。')
        if any(dist(other['target'][:2],(x,y))<.01 for other in result):
            raise InvalidFireSource('多个隐患不能共用同一个采样点。')
        result.append(item)
    return result


def validate_patrol_location(session, version_id, values):
    config = CustomPatrolParameters.model_validate(values)
    site = read_patrol_map(session, version_id)
    if not any(obj['type']=='building' for obj in site['objects']):
        raise InvalidFireSource('巡检底图缺少住宅楼，无法冻结参演人员的站位。')
    nodes = {node['id'] for node in site['nodes']}
    edges = {edge['id'] for edge in site['edges']}
    waypoints = config.patrol.waypoint_node_ids
    if not nodes or not edges or len(nodes)<config.patrol.vehicle_count:
        raise InvalidFireSource('请先配置巡检路网，确保每辆车有独立起点。')
    if ((config.patrol.start_node_id and config.patrol.start_node_id not in nodes) or set(waypoints)-nodes
            or set(config.initial_blocked_edge_ids)-edges):
        raise InvalidFireSource('起点、巡检点或封禁路段不属于该场景底图。')
    if len(set(waypoints))!=len(waypoints) or (not waypoints and config.patrol.strategy=='itinerary'):
        raise InvalidFireSource('自定巡检点不能为空或重复。')
    if config.hazard_type=='kitchen':
        from app.services.fire_sources import resolve_fire_source
        resolve_fire_source(session,version_id,{'fire_source_type':'kitchen','fire_source_object_id':config.hazard_object_id,
                            'fire_floor':config.hazard_floor,'fire_room':config.hazard_room,'resident_count':config.resident_count})
        if config.additional_hazards:
            raise InvalidFireSource('室内分区烟气仅支持单户火源。多点训练请选择室外或充电棚。')
    survey = freeze_patrol(config,site)
    if not config.allow_missed_detection:
        from app.services.patrol_fleet import observable_hazards
        absent = set(h['id'] for h in survey['hazards'])-observable_hazards(survey)
        if absent:
            ids='、'.join(str(i) for i,h in enumerate(survey['hazards'],1) if h['id'] in absent)
            raise InsufficientObservations(f'隐患 {ids} 在当前时限和巡线下无法达到连续识别条件。可调整巡检点、量程或时限，也可确认用于漏检训练。')
    return config,site


def freeze_patrol(config,site):
    params = config.patrol.model_dump()
    nodes = site['nodes']
    station = next((o for o in site['objects'] if o['type']=='micro_fire_station'),None)
    point = (station['x'],station['y']) if station else (50.,50.)
    edges = effective_edges(site['edges'],config.model_dump())
    def xy(node):
        return (node['x'],node['y'])
    from app.services.vehicle_dispatch import fleet
    # Only automatic staging may move. An explicitly chosen first node is part of the scenario.
    standby = [xy(v) for v in fleet({'road_network': {'nodes':nodes,'edges':edges}})]
    staging = [n for n in nodes if all(dist(xy(n),p)>=4.5 for p in standby)]
    start = params.pop('start_node_id') or min(staging or nodes,key=lambda n:(dist(xy(n),point),n['id']))['id']
    starts = [start]
    # Farthest-first placement uses only public road nodes and current road access.
    accessible = {e[k] for e in edges if e['status']!='blocked' and e['width_meters']>=1.7 for k in ('start_node_id','end_node_id')}
    while len(starts)<params['vehicle_count']:
        taken = [xy(n) for n in nodes if n['id'] in starts]
        choices = [n for n in staging if n['id'] in accessible and all(dist(xy(n),p)>=2.7 for p in taken)]
        if not choices:
            raise InvalidFireSource('可通行起点不足，请减少车辆或恢复道路。')
        starts.append(max(choices,key=lambda n:(min(dist(xy(n),p) for p in taken),n['name']))['id'])
    hazards = _hazards(config,site)
    if params['waypoint_node_ids'] and params['strategy']=='coverage':
        params['strategy']='itinerary'
    return {'version':VERSION,'bounds_m':BOUNDS,
            'detector':{**params,'deadline_s':max(h['deadline_s'] for h in hazards)},
            'seed':config.simulation_seed,'origin_node_id':start,'starts':starts,'nodes':nodes,'edges':edges,
            'solids':[vars(wall) for wall in occluders(site['objects'])],
            'hazard':hazards[0],'hazards':hazards}
