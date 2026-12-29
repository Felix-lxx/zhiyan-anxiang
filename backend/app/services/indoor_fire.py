"""Deterministic compartment smoke model on the frozen pedestrian topology."""
from bisect import bisect_right
from collections import OrderedDict
from copy import deepcopy
from app.services.indoor_layout import door_portal, CORRIDOR_CLEAR_WIDTH


def attach_indoor_environment(world):
    source = world['fire_source']; building_id = source['location']['object_id']
    building = next(obj for obj in world['objects'] if obj['id'] == building_id)
    graph = world['spatial_network']
    zones = []
    for node in graph['nodes']:
        if node.get('building_id') != building_id or node['kind'] not in {'room', 'entry_hall', 'corridor', 'stairs', 'door'}:
            continue
        width = building['width'] * (.4 if node['kind'] == 'room' else .18 if node['kind'] == 'stairs' else .7)
        depth = building['depth'] * (.4 if node['kind'] == 'room' else .7 if node['kind'] == 'stairs' else .16)
        if node['kind'] == 'corridor':
            depth = max(depth, CORRIDOR_CLEAR_WIDTH)
        zones.append({**node, 'width': node.get('width', width), 'depth': node.get('depth', depth)})
    ids = {zone['id'] for zone in zones}
    links, doors = [], []
    for edge in graph['edges']:
        if edge['start_node_id'] not in ids or edge['end_node_id'] not in ids:
            continue
        links.append({'id': edge['id'], 'a': edge['start_node_id'], 'b': edge['end_node_id']})
        if edge['kind'] == 'room':
            room = next(zone for zone in zones if zone['id'] == edge['start_node_id'])
            hall = next(zone for zone in zones if zone['id'] == edge['end_node_id'])
            doors.append({'id': edge['id'], 'label': room['name'] + '房门', 'room_id': room['id'], 'floor': room['floor'],
                          'portal': door_portal(room, hall, room.get('door_aperture_width', edge['width_meters'])),
                          'state': world['parameters'].get('room_door_state', 'open') if room['id'] == source['location']['node_id'] else 'open'})
    dwellings = [item for item in (world.get('residential_units') or {}).get('dwellings', []) if item['building_id']==building_id]
    for dwelling in dwellings:
        door = next(item for item in doors if item['id']==dwelling['door_id'])
        door.update(kind='apartment_entry', label=dwelling['label']+'入户门', dwelling_id=dwelling['id'],
                    protected_zone_ids=[dwelling['kitchen_zone_id'], dwelling['entrance_zone_id']])
        kitchen_door = next(item for item in doors if item['id']==dwelling['kitchen_door_id'])
        kitchen_door.update(kind='kitchen', label=dwelling['label']+'厨房门', dwelling_id=dwelling['id'])
    world['indoor_environment'] = {'model_version': 1, 'geometry_revision': 3, 'building_id': building_id, 'source_zone_id': source['location']['node_id'],
                                 'action_basis': 'task_action_report' if world.get('task_workflow_version', 1) >= 2 else 'task_evidence',
                                 'zones': zones, 'links': links, 'doors': doors,
                                 'dwellings': dwellings,
                                 'node_zones':{node['id']:node.get('zone_id',node['id']) for node in graph['nodes'] if node.get('building_id')==building_id}}
    for task in world['tasks']:
        if task['kind'] in {'gas_off', 'containment'}:
            task.update(target=source['name'], target_position=deepcopy(source['position']), target_node_id=source['location']['node_id'],
                        responsible_role='物业/网格员', duration_seconds=8)


class KitchenSmokeTimeline:
    def __init__(self, world, events, base_at, *, fire_knots=None):
        self.world, self.model, self.base_at = world, world['indoor_environment'], base_at
        self.fire_knots = fire_knots
        self.now = 0.; self.index = 0
        self.density = {zone['id']: 0. for zone in self.model['zones']}
        self.density[self.model['source_zone_id']] = 0. if world.get('ignition_mode')=='patrol_timeout' else .08
        self.doors = {door['id']: door['state'] for door in self.model['doors']}
        self.changes = sorted((event for event in events if event['event_type'] == 'indoor.door_changed'), key=lambda event: (event['elapsed_seconds'], event['sequence']))
        self.frames = OrderedDict()

    def restore_density(self, now, density):
        """Restore unrounded values only after the caller verified the event prefix."""
        if (isinstance(density, dict) and density.keys() == self.density.keys()
                and all(type(value) in (int, float) and 0 <= value <= 1 for value in density.values())):
            self.now = now
            self.density = density.copy()
            # at(now) applies the door log through now, including same-tick additions.

    def _steady_steps(self, end, intensity):
        """Count identical half-second steps before a change in the fire curve."""
        # Only the built-in curve guarantees monotone intensity between knots.
        # Keep an arbitrary source function on the ordinary integration path.
        if self.fire_knots is None:
            return 0
        following = bisect_right(self.fire_knots, self.now)
        if following < len(self.fire_knots):
            end = min(end, self.fire_knots[following])
        steps = int((end - self.now) * 2)
        if steps < 2 or self.base_at(self.now + (steps - 1) * .5)[0]['intensity'] != intensity:
            return 0
        return steps

    def at(self, elapsed):
        elapsed = max(0., float(elapsed))
        if elapsed in self.frames: return self.frames[elapsed]
        if elapsed < self.now:
            return KitchenSmokeTimeline(self.world, self.changes, self.base_at, fire_knots=self.fire_knots).at(elapsed)
        while True:
            while self.index < len(self.changes) and self.changes[self.index]['elapsed_seconds'] <= self.now:
                data = self.changes[self.index]['payload']
                if data.get('door_id') in self.doors: self.doors[data['door_id']] = data['state']
                self.index += 1
            if self.now >= elapsed: break
            boundary = self.changes[self.index]['elapsed_seconds'] if self.index < len(self.changes) else elapsed
            dt = min(.5, elapsed-self.now, boundary-self.now)
            if dt <= 0: continue
            changes = {key: -value * .003 * dt for key, value in self.density.items()}
            fire, _ = self.base_at(self.now)
            changes[self.model['source_zone_id']] += .0003 * fire['intensity'] * dt
            for link in self.model['links']:
                permeability = .02 if self.doors.get(link['id']) == 'closed' else 1.
                flux = (self.density[link['a']]-self.density[link['b']]) * .08 * permeability * dt
                changes[link['a']] -= flux; changes[link['b']] += flux
            updated = {key: max(0., min(1., value+changes[key])) for key, value in self.density.items()}
            # A restored multi-day drill may request millions of identical
            # frames. Only skip an exact fixed point, never a rounded match.
            # Door changes and fractional remainders still run normally.
            if dt == .5 and self.now * 2 == int(self.now * 2) and updated == self.density:
                steps = self._steady_steps(min(elapsed, boundary), fire['intensity'])
                if steps:
                    dt = steps * .5
            self.density = updated
            self.now += dt
        zones = [{**zone, 'smoke_density': round(self.density[zone['id']], 4),
                  'visibility': round(100*(1-self.density[zone['id']])),
                  'temperature': round(22+self.density[zone['id']]*180, 1)} for zone in self.model['zones']]
        result = {'model_version': 1, 'geometry_revision': self.model.get('geometry_revision', 1), 'building_id': self.model['building_id'], 'source_zone_id': self.model['source_zone_id'],
                  'source_label': self.world['fire_source']['name'], 'zones': zones,
                  'doors': [{**door, 'state': self.doors[door['id']]} for door in self.model['doors']]}
        result['density_by_node']={node_id:self.density.get(zone_id,0) for node_id,zone_id in self.model['node_zones'].items()}
        for key in ('equipment_layout_version', 'equipment_layouts', 'equipment_notice', 'dwellings'):
            if key in self.model:
                result[key] = self.model[key]
        from app.services.kitchen_equipment import equipment_state
        result['devices'] = equipment_state(self.model, self.base_at(elapsed)[1].get('gas_off', False))
        self.frames[elapsed] = result
        while len(self.frames) > 128: self.frames.popitem(last=False)
        return result


def zone_density(environment, node_id=None, edge=None, progress=.5):
    zones = environment.get('indoor', {}).get('density_by_node', {})
    if edge:
        return zones.get(edge['start_node_id'], 0)*(1-progress) + zones.get(edge['end_node_id'], 0)*progress
    return zones.get(node_id, 0)
