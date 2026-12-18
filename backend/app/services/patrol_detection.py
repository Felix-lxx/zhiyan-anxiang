"""Deterministic patrol arbitration. The caller owns persistence and the drill lock."""

from dataclasses import dataclass, field

from app.services.patrol_visibility import decode_cells, encode_cells, observation, visible_cells, visible_polygon


@dataclass(frozen=True)
class Detector:
    deadline_s: int = 120
    radius_m: float = 12.
    fov_deg: float = 360.
    sample_period_s: int = 2
    required_hits: int = 3


@dataclass
class Progress:
    sample_index: int = -1
    streak: int = 0
    detected_s: int | None = None
    ignited_s: int | None = None
    covered: set[int] = field(default_factory=set)

    def restore(self, kind, evidence, at):
        if kind == 'patrol.sampled':
            self.sample_index = evidence['sample_index']
            self.streak = evidence['consecutive_hits']
            self.covered.update(decode_cells(evidence['coverage_delta']))
        elif kind == 'hazard.detected':
            self.detected_s = at
        elif kind == 'fire.ignited':
            self.ignited_s = at


def settle(progress, detector, through_s, pose_at, signal_at, *, target, walls, bounds, eligible, polygon=True):
    """Yield ordered facts, including the deadline when no sample falls on it.

    The pose and signal suppliers receive the historical logical time. Coverage
    continues through the configured window after confirmation, with a frozen streak.
    """
    width, height = bounds
    end = min(through_s, detector.deadline_s)
    next_index = progress.sample_index + 1
    for index in range(next_index, end // detector.sample_period_s + 1):
        at = index * detector.sample_period_s
        origin, heading_deg = pose_at(at)
        result = observation(origin, target, heading_deg, walls, radius_m=detector.radius_m,
                             fov_deg=detector.fov_deg, signal_present=signal_at(at))
        if progress.detected_s is None:
            progress.streak = progress.streak + 1 if result['hit'] else 0
        progress.sample_index = index
        visible = visible_cells(origin, heading_deg, walls, eligible, width=width, height=height,
            radius_m=detector.radius_m, fov_deg=detector.fov_deg)
        delta = visible - progress.covered
        progress.covered.update(delta)
        evidence = {**result, 'sample_index': index, 'sensor_xy_m': origin[:2], 'sensor_height_m': origin[2],
                    'target_xy_m': target[:2], 'heading_deg': heading_deg, 'radius_m': detector.radius_m,
                    'fov_deg': detector.fov_deg, 'consecutive_hits': progress.streak,
                    'required_hits': detector.required_hits, 'coverage_delta': encode_cells(delta),
                    'covered_m2': len(progress.covered), 'eligible_m2': len(eligible)}
        if polygon:
            evidence['visible_polygon_xy_m'] = visible_polygon(origin, heading_deg, walls,
                radius_m=detector.radius_m, fov_deg=detector.fov_deg)
        yield 'patrol.sampled', at, evidence
        if progress.detected_s is None and progress.ignited_s is None and progress.streak >= detector.required_hits:
            progress.detected_s = at
            yield 'hazard.detected', at, {'sample_index': index, 'target_xy_m': target[:2]}
    if end == detector.deadline_s and progress.detected_s is None and progress.ignited_s is None:
        progress.ignited_s = end
        yield 'fire.ignited', end, {'reason': 'patrol_timeout', 'sample_index': progress.sample_index}
