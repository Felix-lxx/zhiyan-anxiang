"""Bounded presentation trace derived from the persisted vehicle trajectory.

Retain crossed turn vertices, not a straight interpolation between snapshots.
This projection changes neither journey duration nor historical commands.
"""
from app.services.motion_trace import TRACE_SECONDS, record_motion

VEHICLE_TRACE_POINTS = 64


def record_vehicle_motion(vehicle, elapsed, points, lengths):
    total = sum(lengths)
    duration = vehicle['planned_duration_seconds']
    if not total or not duration:
        record_motion(vehicle, elapsed, max_points=VEHICLE_TRACE_POINTS)
        return
    starts_at = vehicle['starts_at_seconds']
    low = max(starts_at, elapsed - TRACE_SECONDS)
    high = min(elapsed, starts_at + duration)
    trace = vehicle.get('motion_trace', [])
    # Event replay may already have recorded part of this same trajectory.
    low = max(low, trace[-1]['at_seconds'] if trace else low)
    travelled = 0.
    for a, b, length in zip(points, points[1:], lengths):
        begins = starts_at + duration * travelled / total
        travelled += length
        ends = starts_at + duration * travelled / total
        if ends < low or begins > high or length < 1e-8:
            continue
        for at in sorted({max(low, begins), min(high, ends)}):
            ratio = (at - begins) / max(1e-8, ends - begins)
            record_motion(vehicle, at, {'x': a['x'] + (b['x']-a['x'])*ratio,
                                       'y': a['y'] + (b['y']-a['y'])*ratio},
                          max_points=VEHICLE_TRACE_POINTS)
    # Match the rounded authoritative endpoint exactly for client reconciliation.
    record_motion(vehicle, elapsed, max_points=VEHICLE_TRACE_POINTS)
