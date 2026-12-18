"""Line-of-sight and survey coverage in the frozen community's metre grid."""

from dataclasses import dataclass
from functools import lru_cache
import math


Point = tuple[float, float, float]
EPSILON = 1e-8


@dataclass(frozen=True)
class Occluder:
    id: str
    left: float
    top: float
    right: float
    bottom: float
    height: float = math.inf

    def contains_ground(self, x, y):
        return self.left - EPSILON <= x <= self.right + EPSILON and self.top - EPSILON <= y <= self.bottom + EPSILON

    def intersection(self, origin: Point, target: Point) -> float | None:
        """Return the first segment parameter. Tangency counts as obstruction."""
        enter, leave = 0.0, 1.0
        minimum = (self.left, self.top, 0.0)
        maximum = (self.right, self.bottom, self.height)
        for start, end, low, high in zip(origin, target, minimum, maximum):
            delta = end - start
            if abs(delta) <= EPSILON:
                if start < low - EPSILON or start > high + EPSILON:
                    return None
                continue
            near, far = sorted(((low - start) / delta, (high - start) / delta))
            enter, leave = max(enter, near), min(leave, far)
            if enter - leave > EPSILON:
                return None
        return min(1., enter)


def first_blocker(origin: Point, target: Point, walls: tuple[Occluder, ...]):
    hits = [(t, wall.id) for wall in walls if (t := wall.intersection(origin, target)) is not None]
    if not hits:
        return None, None
    fraction, wall_id = min(hits)
    intersection = tuple(start + fraction * (end - start) for start, end in zip(origin, target))
    return wall_id, intersection


def heading_delta(origin: Point, target: Point, heading_deg: float):
    dx, dy = target[0] - origin[0], target[1] - origin[1]
    if abs(dx) <= EPSILON and abs(dy) <= EPSILON:
        return 0.0
    return (math.degrees(math.atan2(dy, dx)) - heading_deg + 180) % 360 - 180


def observation(origin: Point, target: Point, heading_deg, walls, *, radius_m, fov_deg, signal_present):
    distance = math.dist(origin[:2], target[:2])
    offset = heading_delta(origin, target, heading_deg)
    blocker, intersection = first_blocker(origin, target, walls)
    in_range = distance <= radius_m + EPSILON
    in_fov = abs(offset) <= fov_deg / 2 + EPSILON
    if not in_range:
        reason = 'out_of_range'
    elif not in_fov:
        reason = 'out_of_view'
    elif blocker:
        reason = 'occluded'
    elif not signal_present:
        reason = 'signal_missing'
    else:
        reason = 'hit'
    return {'distance_m': distance, 'in_range': in_range, 'in_fov': in_fov,
            'bearing_offset_deg': offset, 'first_blocker_id': blocker,
            'first_intersection_xy_m': intersection[:2] if intersection else None,
            'signal_present': signal_present, 'hit': reason == 'hit', 'reason': reason}


@lru_cache(maxsize=32)
def coverage_cells(width: int, height: int, walls: tuple[Occluder, ...]):
    """Cell index is row * width + column, with coordinates at each centre."""
    return frozenset(y * width + x for y in range(height) for x in range(width)
                     if not any(wall.contains_ground(x + .5, y + .5) for wall in walls))


def visible_cells(origin, heading_deg, walls, eligible, *, width, height, radius_m, fov_deg, height_m=0.):
    left, top = (max(0, math.floor(p - radius_m)) for p in origin[:2])
    right = min(width - 1, math.floor(origin[0] + radius_m))
    bottom = min(height - 1, math.floor(origin[1] + radius_m))
    visible = set()
    for y in range(top, bottom + 1):
        for x in range(left, right + 1):
            index = y * width + x
            centre = (x + .5, y + .5, height_m)
            if (index in eligible and math.dist(origin[:2], centre[:2]) <= radius_m + EPSILON
                    and abs(heading_delta(origin, centre, heading_deg)) <= fov_deg / 2 + EPSILON
                    and all(wall.intersection(origin, centre) is None for wall in walls)):
                visible.add(index)
    return visible


def encode_cells(indices):
    runs = []
    for index in sorted(indices):
        if runs and index == runs[-1][0] + runs[-1][1]:
            runs[-1][1] += 1
        else:
            runs.append([index, 1])
    return runs


def decode_cells(runs):
    return {index for start, length in runs for index in range(start, start + length)}


def visible_polygon(origin, heading_deg, walls, *, radius_m, fov_deg):
    # In addition to arc samples, trace both sides of every corner. Rendering
    # cannot smooth across a sharp shadow without changing the covered angle.
    half = fov_deg / 2
    angles = {-half + step * fov_deg / 96 for step in range(97)}
    for wall in walls:
        for x in (wall.left, wall.right):
            for y in (wall.top, wall.bottom):
                angle = heading_delta(origin, (x, y, origin[2]), heading_deg)
                angles.update(candidate for candidate in (angle - .0001, angle, angle + .0001)
                              if -half <= candidate <= half)
    points = [] if fov_deg == 360 else [origin[:2]]
    for offset in sorted(angles):
        angle = math.radians(heading_deg + offset)
        endpoint = (origin[0] + radius_m * math.cos(angle), origin[1] + radius_m * math.sin(angle), origin[2])
        _, clipped = first_blocker(origin, endpoint, walls)
        points.append((clipped or endpoint)[:2])
    return points
