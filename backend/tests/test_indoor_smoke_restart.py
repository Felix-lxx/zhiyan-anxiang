"""Long-lived kitchen drills must restore the exact half-second smoke model."""
import json

from test_kitchen_fire import kitchen
from app.services.fire_environment import EnvironmentTimeline
from app.services.indoor_fire import KitchenSmokeTimeline
from app.services.spatial_simulation import simulate


def smoke_world():
    return {
        'parameters': {}, 'fire_source': {'name': '厨房'},
        'indoor_environment': {
            'building_id': 'house', 'source_zone_id': 'k',
            'zones': [{'id': 'k'}, {'id': 'hall'}],
            'node_zones': {'k': 'k', 'hall': 'hall'},
            'links': [{'id': 'door', 'a': 'k', 'b': 'hall'}],
            'doors': [{'id': 'door', 'state': 'open'}],
        },
    }


def test_smoke_skips_only_identical_steps_between_door_and_fire_events():
    world = dict(smoke_world(), ignition_mode='patrol_timeout')
    events = [
        dict(sequence=1, elapsed_seconds=80, event_type='fire.ignited',
             payload={'intensity': 25., 'origin': [1, 2, 3], 'hazard_id': 'k', 'task_id': 'contain'}),
        dict(sequence=2, elapsed_seconds=2200.5, event_type='indoor.door_changed',
             payload={'door_id': 'door', 'state': 'closed'}),
        dict(sequence=3, elapsed_seconds=13000, event_type='task.completed',
             payload={'task_id': 'contain'}),
        dict(sequence=4, elapsed_seconds=13001.25, event_type='indoor.door_changed',
             payload={'door_id': 'door', 'state': 'open'}),
    ]
    curve = EnvironmentTimeline(world, events)
    fast = curve.indoor
    # An opaque callback has no guaranteed monotonicity or event boundaries,
    # so it exercises the unabridged fixed-step reference implementation.
    reference = KitchenSmokeTimeline(world, events, lambda t: curve._base_at(t))
    for target in [79.5, 80.5, 2200.5, 13001.75, 13003.125, 13010, 13002.375, 300.5]:
        assert fast.at(target) == reference.at(target)
        assert (fast.now, fast.density, fast.doors, fast.index) == (
            reference.now, reference.density, reference.doors, reference.index)


def test_multiday_kitchen_restore_skips_the_saturated_interval(monkeypatch):
    indoor = EnvironmentTimeline(smoke_world(), []).indoor
    steps = []
    original = indoor._steady_steps

    def record(end, intensity):
        count = original(end, intensity)
        steps.append(count)
        return count

    monkeypatch.setattr(indoor, '_steady_steps', record)
    stable = indoor.at(4000)
    assert sum(steps) > 4000
    assert indoor.at(711191) == stable
    assert indoor.now == 711191
    assert steps[-1] == (711191 - 4000) * 2
    indoor.at(711191.25)
    assert indoor.now == 711191.25  # the fractional tail is integrated


def test_checkpoint_preserves_density_and_applies_appended_same_second_door_change(kitchen, monkeypatch):
    world = kitchen[4]['simulation']['world']
    model = world['indoor_environment']
    door = next(d for d in model['doors'] if d['room_id'] == model['source_zone_id'])
    saved = {}
    simulate(world, [], 35, checkpoint_out=saved)
    checkpoint = json.loads(json.dumps(saved))
    assert len(checkpoint['indoor_density']) == len(model['zones'])
    events = [dict(sequence=1, elapsed_seconds=35, event_type='indoor.door_changed',
                   payload={'door_id': door['id'], 'state': 'open'})]
    reference = simulate(world, events, 42)
    # The new field is optional on existing revision-17 snapshots.
    legacy = {key: value for key, value in checkpoint.items() if key != 'indoor_density'}
    assert simulate(world, events, 42, checkpoint=legacy) == reference
    assert simulate(world, events, 35, checkpoint=checkpoint) == simulate(world, events, 35)
    assert simulate(world, events, 30, checkpoint=checkpoint) == simulate(world, events, 30)
    retroactive = [dict(events[0], elapsed_seconds=17)]
    assert simulate(world, retroactive, 42, checkpoint=checkpoint) == simulate(world, retroactive, 42)

    initial_times = []
    original = KitchenSmokeTimeline.at

    def observe(self, elapsed):
        initial_times.append(self.now)
        return original(self, elapsed)

    monkeypatch.setattr(KitchenSmokeTimeline, 'at', observe)
    assert simulate(world, events, 42, checkpoint=checkpoint) == reference
    assert initial_times[0] == 35
