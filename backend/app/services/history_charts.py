import math

from app.services.history_report import PATROL_REASONS


def chart_axis_limit(value, steps=4):
    target = max(1, value) / steps
    scale = 10 ** math.floor(math.log10(target))
    step = next(scale * unit for unit in (1, 2, 2.5, 5, 10) if scale * unit >= target)
    return step * steps


def patrol_charts(survey):
    """Use the same released observations in the browser and printed charts."""
    if not survey['samples']:
        return None
    settings = survey['settings']
    points = []
    for sample in survey['samples']:
        distance = sample.get('distance_m')
        coverage = sample.get('covered_m2')
        eligible = sample.get('eligible_m2')
        points.append({
            'seconds': sample['seconds'],
            'sequence': sample['sequence'],
            'distance': distance,
            'streak': sample.get('consecutive_hits') if sample.get('counting') is not False else None,
            'hit': sample.get('reason') == 'hit',
            'result': PATROL_REASONS.get(sample.get('reason')),
            'coverage': coverage / eligible * 100 if coverage is not None and eligible else None,
            'covered': coverage,
            'eligible': eligible,
        })
    outcomes = [{'seconds': survey[key]['seconds'], 'label': label}
                for key, label in (('hazard.detected', '确认隐患'), ('fire.ignited', '超时起火')) if key in survey]
    radius = settings.get('radius_m')
    distances = [point['distance'] for point in points if point['distance'] is not None]
    coverage = [point['coverage'] for point in points if point['coverage'] is not None]
    end = max([point['seconds'] for point in points] + [outcome['seconds'] for outcome in outcomes])
    return {
        'points': points, 'outcomes': outcomes, 'radius': radius, 'requiredHits': settings.get('required_hits'),
        'timeLimit': chart_axis_limit(end), 'distanceLimit': chart_axis_limit(max(distances + [radius or 0])) if distances else None,
        'coverageLimit': min(100, chart_axis_limit(max(coverage))) if coverage else None,
    }


def plot_groups(survey):
    """Keep independent distances on separate axes. Count simultaneous fleet coverage once."""
    grouped, coverage = {}, {}
    for sample in survey['samples']:
        coverage[sample['seconds']] = sample
        for obs in sample.get('observations') or [sample]:
            if obs.get('distance_m') is None:
                continue
            pair = (sample.get('robot_id', '巡检车'), obs.get('hazard_id', 'hazard-1'))
            grouped.setdefault(pair, []).append({**sample, **obs})
    if coverage:
        chart = patrol_charts({**survey, 'samples': list(coverage.values())})
        if chart['coverageLimit'] is not None:
            chart.update(distanceLimit=None, outcomes=[])
            yield 'coverage', chart
    for (robot, hid), samples in grouped.items():
        view = {'settings': survey['settings'], 'samples': samples}
        for outcome in survey.get('outcomes', []):
            if outcome['hazard_id'] == hid:
                view[outcome['kind']] = outcome
        chart = patrol_charts(view)
        chart.update(coverageLimit=None, sensor=f"{robot} / {hid.replace('hazard-', 'H')}")
        yield 'distance', chart
