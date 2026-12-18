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
            'streak': sample.get('consecutive_hits'),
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
