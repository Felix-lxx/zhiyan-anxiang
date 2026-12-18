import csv
import json
from pathlib import Path

import pytest

from app.services.drill_simulation import sample_route
from app.services.patrol_detection import Detector, Progress, settle
from app.services.patrol_visibility import Occluder, coverage_cells, observation


GUIDES = Path(__file__).resolve().parents[2] / 'docs' / 'guides'


def test_guide_cases_match_all_145_recorded_samples():
    fixture = json.loads((GUIDES / 'patrol-cases.json').read_text(encoding='utf-8'))
    with (GUIDES / 'patrol-expected.csv').open(encoding='utf-8-sig', newline='') as file:
        expected = {(row['case_id'], int(row['elapsed_s'])): row for row in csv.DictReader(file)}
    assert len(expected) == 145
    bounds = tuple(fixture['bounds_m'])
    walls = tuple(Occluder(name, *coordinates) for name, coordinates in fixture['occluders_m'].items())
    eligible = coverage_cells(*bounds, walls)
    route = [{'x': x, 'y': y} for x, y in fixture['route_m']]

    def pose(at):
        x, y, _ = sample_route(route, at * fixture['speed_mps'])
        return (x, y, 1.2), 0.

    config = Detector(**{key: fixture[key] for key in ('deadline_s', 'radius_m', 'fov_deg', 'sample_period_s', 'required_hits')})
    for case in fixture['cases']:
        progress = Progress()
        for kind, at, actual in settle(progress, config, config.deadline_s, pose, lambda _: True,
                target=(*case['target_m'], 1.2), walls=walls, bounds=bounds, eligible=eligible, polygon=False):
            if kind != 'patrol.sampled':
                continue
            row = expected.pop((case['id'], at))
            assert actual['sensor_xy_m'] == (float(row['vehicle_x_m']), float(row['vehicle_y_m']))
            assert round(actual['distance_m'], 2) == float(row['distance_m'])
            assert actual['in_range'] == bool(int(row['in_range']))
            assert actual['first_blocker_id'] == (row['blocker'] or None)
            if row['blocker']:
                assert actual['first_intersection_xy_m'] == pytest.approx((float(row['block_x_m']), float(row['block_y_m'])), abs=5.1e-6)
            assert actual['hit'] == bool(int(row['visible_signal']))
            assert actual['consecutive_hits'] == int(row['consecutive_hits'])
            assert actual['covered_m2'] == int(row['covered_m2'])
            assert actual['eligible_m2'] == int(row['eligible_m2'])
        assert (progress.detected_s, progress.ignited_s) == (case['detected_s'], case['ignited_s'])
    assert not expected


def test_range_fov_tangency_height_and_missing_signal():
    origin, target = (0., 0., 1.2), (12., 0., 1.2)
    settings = {'radius_m': 12, 'fov_deg': 360, 'signal_present': True}
    assert observation(origin, target, 180., (), **settings)['hit']
    assert observation(origin, (12.01, 0., 1.2), 0., (), **settings)['reason'] == 'out_of_range'
    assert observation(origin, target, 180., (), **{**settings, 'fov_deg': 80})['reason'] == 'out_of_view'
    assert observation(origin, target, 0., (), **{**settings, 'signal_present': False})['reason'] == 'signal_missing'
    wall = Occluder('wall', 4, 0, 5, 3, 2)
    seen = observation(origin, target, 0., (wall,), **settings)
    assert seen['reason'] == 'occluded' and seen['first_intersection_xy_m'] == (4, 0)
    assert observation((0., 0., 3.), (12., 0., 3.), 0., (wall,), **settings)['hit']


def test_non_sample_deadline_after_restart_and_signal_gap():
    config = Detector(deadline_s=7)
    args = {'pose_at': lambda _: ((3., 3., 1.), 0.), 'signal_at': lambda at: at != 2,
        'target': (5., 4., 1.), 'bounds': (10, 10), 'eligible': coverage_cells(10, 10, ()), 'walls': ()}
    expected = list(settle(Progress(), config, 20, **args))
    start = list(settle(Progress(), config, 3, **args))
    state = Progress()
    for kind, at, data in start:
        state.restore(kind, data, at)
    assert start + list(settle(state, config, 20, **args)) == expected
    assert list(settle(state, config, 30, **args)) == []
    assert expected[-2][1] == 6 and expected[-2][2]['consecutive_hits'] == 2
    assert expected[-1][:2] == ('fire.ignited', 7)
