"""One event-derived environmental curve for live, forecast and replay."""
from bisect import bisect_right
from math import hypot
from app.services.model_manifest import causal_environment


def _heat_seconds(intensity, rate, duration):
    """Integral of the same clamped piecewise linear heat used by _base_at."""
    end = max(0., min(100., intensity + duration * rate))
    ramp = min(duration, abs((end - intensity) / rate)) if rate else 0.
    return (ramp * (intensity + end) * .5 + (duration - ramp) * end) / 100


def _drift(name):
    dx, dy = int('西' in name) - int('东' in name), int('北' in name) - int('南' in name)
    length = hypot(dx, dy)
    return (dx / length, dy / length) if length else (.34, -.24)


class EnvironmentTimeline:
    def __init__(self, world, events):
        self.kitchen = bool(world.get('indoor_environment'))
        self.causal = causal_environment(world)
        self.indoor = None
        self.times, self.knots = [], []
        self.burn_integrals = [0.]
        self.drift = _drift(world['parameters'].get('wind_direction') or '')
        self.buildings = {o['id'] for o in world.get('objects', ()) if o.get('type') == 'building'}
        failed = world["parameters"].get("hydrant_status") in {"faulty", "failed"}
        resources = world.get('water_resources')
        sources = {item['id']: dict(item) for item in resources['sources']} if resources else None
        primary_id = resources['primary_id'] if resources else None
        self.primary_id = primary_id
        if sources is not None:
            failed = sources.get(primary_id, {}).get('state') == 'failed'
        delayed = world.get('ignition_mode') in {'patrol_timeout', 'map'}
        self.ignitions = sorted((e for e in events if delayed and e['event_type']=='fire.ignited' and
                                 e['payload'].get('origin')),key=lambda e:(e['elapsed_seconds'],e['sequence']))
        self.secondary = []
        if len(self.ignitions)>1:
            common = [e for e in events if e['event_type']!='fire.ignited']
            for source in self.ignitions[1:]:
                # A spray assigned to one origin cannot extinguish another fire.
                linked = [e for e in common if e['payload'].get('action')!='spray' or
                          e['payload'].get('hazard_id')==source['payload']['hazard_id']]
                self.secondary.append(EnvironmentTimeline(world,[*linked,source]))
            primary = self.ignitions[0]['payload']['hazard_id']
            events = [e for e in common if e['payload'].get('action') != 'spray' or
                      e['payload'].get('hazard_id') in (None, primary)] + [self.ignitions[0]]
        task_id = self.ignitions[0]['payload'].get('task_id') if self.ignitions else None
        self.power_breaks = [(e['elapsed_seconds'], e['payload']['task_id']) for e in events
                             if e['event_type'] == 'map.incident' and e['payload']['kind'] == 'burnout'
                             and e['payload']['break_type'] == 'power']
        self.resolved = {e['payload'].get('task_id'): e['elapsed_seconds'] for e in events
                         if e['event_type'] == 'task.completed'}
        resource, power, intensity, smoke, previous = False, False, 0. if delayed else 18., 0. if delayed else 7., 0.
        electric_off, gas_off = False, False
        active = {}
        changes = []
        for event in events:
            kind, data, at = event["event_type"], event["payload"], event["elapsed_seconds"]
            if delayed and kind == 'fire.ignited':
                changes.append((at, event['sequence'], kind, data))
            if kind in {"inject.hydrant_failure", "participant.resource_ready", "task.completed", "task.action_reported", "vehicle.action_stopped", "vehicle.action_started"}:
                changes.append((at, event["sequence"], kind, data))
            if kind == "vehicle.action_started" and data.get("action") == "spray":
                changes.append((at + data["duration_seconds"], -1, "spray.expired", data))
        def rates():
            water = (any(sources.get(source_id, {}).get('state') == 'available' for source_id in active.values())
                     if sources is not None else bool(active) and not failed) and not self.kitchen
            growth = (.82 * (.45 if gas_off else 1) if self.kitchen else .82 * (.7 if electric_off else 1)) if self.causal else (1.15 if failed else .82) * (.55 if resource else 1) * (.35 if power else 1)
            return (-3.2 if water else growth if intensity > 0 else 0), (-.35 if water else .34 * growth / .82 if intensity > 0 else -.15), water
        def knot(at):
            rate, smoke_rate, water = rates()
            self.times.append(at)
            self.knots.append((intensity, smoke, rate, smoke_rate, failed, resource, power, water,
                               [dict(item) for item in sources.values()] if sources is not None else None,
                               electric_off, gas_off))
        knot(0.)
        for at, _, kind, data in sorted(changes, key=lambda item: (item[0], item[1])):
            rate, smoke_rate, _ = rates()
            self.burn_integrals.append(self.burn_integrals[-1] + _heat_seconds(intensity, rate, at - previous))
            intensity = max(0., min(100., intensity + (at - previous) * rate))
            smoke = max(0., min(48., smoke + (at - previous) * smoke_rate))
            previous = at
            if kind == 'fire.ignited':
                intensity, smoke = float(data.get('intensity', 18.)), 7.
            elif task_id and kind == 'task.completed' and data.get('task_id') == task_id:
                intensity = 0.
            elif kind == "inject.hydrant_failure":
                if sources is None:
                    failed = True
                else:
                    source_id = data.get('hydrant_id') or primary_id
                    if source_id in sources:
                        sources[source_id]['state'] = 'failed'
                    failed = sources.get(primary_id, {}).get('state') == 'failed'
            elif kind == "participant.resource_ready": resource = True
            elif (kind == 'task.action_reported' or kind == 'task.completed' and world.get('task_workflow_version', 1) < 2) and data.get("kind") in {"power_off", "gas_off"}:
                power = True
                if data['kind'] == 'power_off': electric_off = True
                if data['kind'] == 'gas_off': gas_off = True
            elif kind == "vehicle.action_started" and data.get("action") == "spray":
                active[data['action_id']] = (data.get('water_source') or {}).get('id') or primary_id
            elif kind in {"vehicle.action_stopped", "spray.expired"}: active.pop(data.get("action_id"), None)
            knot(at)
        if self.kitchen:
            from app.services.indoor_fire import KitchenSmokeTimeline
            self.indoor = KitchenSmokeTimeline(world, events, self._base_at, fire_knots=self.times)

    def _base_at(self, elapsed):
        index = max(0, bisect_right(self.times, elapsed) - 1)
        intensity, smoke, rate, smoke_rate, failed, resource, power, water, sources, electric_off, gas_off = self.knots[index]
        delta = max(0, elapsed - self.times[index])
        intensity = max(0., min(100., intensity + delta * rate))
        smoke = max(0., min(48., smoke + delta * smoke_rate))
        return ({"intensity": round(intensity, 1), "smoke_radius": round(smoke, 2), "temperature": round(34 + intensity * 3.8, 1)},
                {"east_hydrant": "failed" if failed else "available", "resource_ready": resource, "power_off": electric_off if self.causal else power and not self.kitchen, "water_suppression": water,
                 **({'hydrants': [dict(item) for item in sources], 'primary_hydrant_id': self.primary_id} if sources is not None else {}),
                 **({'gas_off':gas_off if self.causal else power} if self.kitchen else {}),
                 'model':'causal_training_v2' if self.causal else 'legacy_training_v1'})

    def _footprint(self, elapsed, event, intensity):
        """Exercise-scale approximation, not a physical fire or structural forecast.

        Heat accumulated before suppression leaves a scar. Active flame recedes
        during suppression. A replay obtains the same footprint at any seek time.
        """
        i = max(0, bisect_right(self.times, elapsed) - 1)
        initial, _, rate = self.knots[i][:3]
        heat = self.burn_integrals[i] + _heat_seconds(initial, rate, elapsed - self.times[i])
        data = event['payload']
        tree = data.get('source') == 'tree_fire'
        blast = data.get('source') == 'explosion'
        indoor = data.get('object_id') in self.buildings and data.get('source') == 'fire'
        base = 1.7 if blast else .95 if tree else .58
        radius = min(3.8 if indoor else 13., base + .265 * heat ** .92)
        flame = radius * min(1., intensity / max(12, data.get('intensity', 18)))
        x, y, z = data['origin']
        shift = 0. if indoor else max(0., radius - base) * .46
        dx, dy = self.drift
        return dict(flame_radius=round(flame, 3), burn_radius=round(radius, 3),
                    burn_center=[round(x + shift * dx, 3), round(y + shift * dy, 3), z],
                    heat_seconds=round(heat, 3))

    def at(self, elapsed):
        fire, environment = self._base_at(elapsed)
        if any(start <= elapsed < self.resolved.get(tid, float('inf')) for start, tid in self.power_breaks):
            environment.update(power_off=True, power_interrupted=True)
        if self.ignitions:
            sources = []
            for index,event in enumerate(self.ignitions):
                if event['elapsed_seconds']>elapsed:
                    continue
                curve = self.secondary[index-1] if index else self
                if index:
                    state, local = curve._base_at(elapsed)
                    # Each source has its own curve. A truck may be supplying
                    # a secondary fire while the first source receives no water.
                    environment['water_suppression'] |= local['water_suppression']
                else:
                    state = fire
                footprint = (curve._footprint(elapsed, event, state['intensity'])
                             if event['payload'].get('reason') == 'map' else {})
                sources.append({**state, **footprint,'hazard_id':event['payload']['hazard_id'],'origin':event['payload']['origin'],
                                'ignited_s':event['elapsed_seconds']})
            if sources:
                fire['sources'] = sources
                for key in ('intensity','smoke_radius','temperature'):
                    fire[key] = max(x[key] for x in sources)
        if self.indoor:
            indoor = self.indoor.at(elapsed)
            environment['indoor'] = indoor
        return fire, environment
