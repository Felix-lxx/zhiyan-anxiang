"""Freeze model readouts, never assessment prose, with the terminal event."""
from math import ceil

from app.services.fire_environment import EnvironmentTimeline


def freeze_response(simulation, events):
    world = simulation.get('world') or {}
    elapsed = int(simulation.get('elapsed_seconds', 0))
    road = simulation.get('road_network') or {}
    bottlenecks = sorted((edge for edge in road.get('edges', [])
                          if edge.get('waiting_count') or edge.get('status') == 'blocked'),
                         key=lambda edge: (-edge.get('waiting_count', 0), edge['id']))
    result = {'roads_at_end': [{key: r[key] for key in ('id', 'name', 'status', 'waiting_count', 'density_percent')
                                if key in r} for r in bottlenecks],
              'available_posts': sum(p.get('available', True) for p in world.get('response_staff', []))
              if world.get('response_staff') is not None else None}
    if not world.get('spatial_network'):
        return result
    ordered = sorted((e for e in events if e.elapsed_seconds <= elapsed), key=lambda e: (e.elapsed_seconds, e.sequence))
    timeline = EnvironmentTimeline(world, [
        dict(sequence=e.sequence, elapsed_seconds=e.elapsed_seconds, event_type=e.event_type, payload=e.payload)
        for e in ordered])
    # Include actual turning points even on a long run. Display these as samples, never continuous maxima.
    times = {0, elapsed, *range(0, elapsed, max(1, ceil(elapsed / 24)))}
    times.update(e.elapsed_seconds for e in ordered if e.event_type in
                 ('fire.ignited', 'hazard.resolved', 'vehicle.action_completed', 'water.restored',
                  'inject.hydrant_failure', 'task.completed'))
    frames = []
    for at in sorted(times):
        fire, _ = timeline.at(at)
        frames.append({'seconds': at, 'intensity': fire['intensity'], 'smoke_radius_m': fire['smoke_radius']})
    result['risk_samples'] = frames
    return result
