"""Frozen outdoor patrol geography and operator-facing scene validation."""

from math import dist

from sqlalchemy import select

from app.models.domain import MapObject, RoadEdge, RoadNode
from app.schemas.scene import CustomPatrolParameters
from app.services.fire_sources import InvalidFireSource
from app.services.patrol_visibility import Occluder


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


def read_patrol_map(session, version_id):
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
    return {'bounds_m': BOUNDS, 'objects': objects, 'nodes': nodes, 'edges': edges}


def occluders(objects):
    return tuple(Occluder(obj['id'], obj['x'] - obj['width']/2, obj['y'] - obj['depth']/2,
        obj['x'] + obj['width']/2, obj['y'] + obj['depth']/2,
        max(2.6, obj['floors']*1.92) if obj['type'] == 'building' else 2.6)
        for obj in objects if obj['type'] in {'building', 'charging_shed', 'micro_fire_station'})


def validate_patrol_location(session, version_id, values):
    config = CustomPatrolParameters.model_validate(values)
    site = read_patrol_map(session, version_id)
    point = config.ground_point.x, config.ground_point.y
    walls = occluders(site['objects'])
    if any(wall.contains_ground(*point) for wall in walls):
        raise InvalidFireSource('请选择实体建筑、充电棚或消防站占地之外的室外地面。')
    if not any(obj['type'] == 'building' for obj in site['objects']):
        raise InvalidFireSource('巡检底图缺少住宅楼，无法冻结参演人员的站位。')
    nodes = {node['id'] for node in site['nodes']}
    edges = {edge['id'] for edge in site['edges']}
    waypoints = config.patrol.waypoint_node_ids
    if not nodes or not edges:
        raise InvalidFireSource('请先为该底图配置巡检可用的路网。')
    if ((config.patrol.start_node_id and config.patrol.start_node_id not in nodes) or set(waypoints) - nodes
            or set(config.initial_blocked_edge_ids) - edges):
        raise InvalidFireSource('起点、巡检点或封禁路段不属于该场景底图。')
    if len(set(waypoints)) != len(waypoints):
        raise InvalidFireSource('自定巡检点不能重复。')
    if not config.allow_missed_detection:
        from app.services.patrol_runtime import build_route, ground_pose, settings_for
        from app.services.patrol_visibility import observation
        survey = freeze_patrol(config, site)
        detector = settings_for(survey)
        route = build_route(survey, survey['edges'], survey['origin_node_id'])
        target = (*point, 1.0)
        def observable(at):
            pose, heading = ground_pose(route, at)
            return observation(pose, target, heading, walls, radius_m=detector.radius_m,
                               fov_deg=detector.fov_deg, signal_present=True)['hit']
        if not any(observable(at)
            for at in range(0, detector.deadline_s + 1, detector.sample_period_s)):
            raise InvalidFireSource('在当前时限和巡线下没有可观测采样位。确认用于漏检训练后可继续。')
    return config, site


def freeze_patrol(config, site):
    params = config.patrol.model_dump()
    nodes = site['nodes']
    station = next((item for item in site['objects'] if item['type'] == 'micro_fire_station'), None)
    station_point = (station['x'], station['y']) if station else (50., 50.)
    edges = effective_edges(site['edges'], config.model_dump())
    start_node = params.pop('start_node_id') or min(nodes, key=lambda node: (dist((node['x'], node['y']), station_point), node['id']))['id']
    return {'version': VERSION, 'bounds_m': BOUNDS, 'detector': {**params, 'deadline_s': config.detection_deadline_s},
            'seed': config.simulation_seed, 'origin_node_id': start_node, 'nodes': nodes, 'edges': edges,
            'solids': [vars(wall) for wall in occluders(site['objects'])],
            'hazard': {'id': 'hazard-1', 'target': [config.ground_point.x, config.ground_point.y, 1.0],
                       'source': 'simulated_outdoor_signal'}}
