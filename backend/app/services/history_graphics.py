"""Geometry shared by the standalone HTML and searchable PDF. Units are points."""
from collections import defaultdict
from html import escape
from math import isfinite

from reportlab.lib.colors import HexColor

INK = '#193934'
MUTED = '#466762'
BRAND = '#126350'
HEAT = ('#c3ebe1', '#83cebb', '#47b29d')
PATHS = ('#1856ab', '#8c448e', '#a0521f', '#0c6858', '#4b4a82', '#9a3542')


def map_graphic(run):
    survey = run.patrol or {}
    readings = survey.get('samples') or []
    bounds = run.context.get('bounds_m')
    if not readings or not bounds or len(bounds) != 2 or min(bounds) <= 0:
        return
    width, height = map(int, bounds)
    unit = 194 / max(width, height)
    x0, y0 = 12, 12
    yield ('rect', '#f4f9f7', 0, 0, 516, 218)
    yield ('rect', '#e4eeeb', x0, y0, width*unit, height*unit)
    last = max(1, readings[-1]['seconds'])
    routes = defaultdict(list)
    for row in readings:
        pos = row.get('sensor_xy_m')
        if pos:
            routes[row.get('robot_id') or '巡检车'].append((x0 + unit*pos[0], y0 + unit*pos[1]))
        shade = HEAT[min(len(HEAT) - 1, int(len(HEAT)*row['seconds']/last))]
        for first, count in row.get('coverage_delta', []):
            while count and 0 <= first < width*height:
                y, x = divmod(first, width)
                length = min(width - x, count)
                if length <= 0:
                    break
                yield ('rect', shade, x0+x*unit, y0+y*unit, unit*length+.03, unit+.03)
                first += length
                count -= length
    for road in run.context.get('roads', []):
        if not road.get('start') or not road.get('end'):
            continue
        a, b = road['start'], road['end']
        yield ('line', '#91a8a4', 1.05, x0+unit*a['x'], y0+unit*a['y'], x0+unit*b['x'], y0+unit*b['y'])
    for obj in run.context.get('buildings', []):
        if not all(k in obj for k in ('width', 'depth', 'x', 'y')):
            continue
        yield ('rect', '#91a3a1', x0+unit*(obj['x']-obj['width']/2), y0+unit*(obj['y']-obj['depth']/2),
               unit*obj['width'], unit*obj['depth'])
    for i, (label, route) in enumerate(routes.items()):
        color = PATHS[i % len(PATHS)]
        for (x, y), (xx, yy) in zip(route, route[1:]):
            yield ('line', color, 1.65, x, y, xx, yy)
        for x, y in route:
            yield ('dot', color, x, y, 1.13)
        yield ('dot', color, *route[-1], 2.7)
        if i < 8:
            x, y = 233 + (i % 4)*67, 122 + (i // 4)*16
            yield ('line', color, 2.2, x, y, x+11, y)
            yield ('text', INK, x+16, y+3, 8.5, label)
    yield ('text', BRAND, 233, 26, 12, '巡检采样与首次覆盖时段')
    yield ('text', MUTED, 233, 44, 9, f'全区 {width} × {height} 米，每格 1 平方米')
    for i, shade in enumerate(HEAT):
        yield ('rect', shade, 233 + 87*i, 57, 85, 9)
        start, end = i*last / 3, (i+1)*last / 3
        yield ('text', INK, 233 + 87*i, 80, 8, f'{start:.1f} - {end:.1f} 秒')
    yield ('text', MUTED, 233, 98, 8.5, '深灰为建筑，浅灰为未覆盖地面，细线为道路。')
    yield ('text', MUTED, 233, 164, 8.5, '圆点为传感器位置，较大圆点为各车末次采样。')
    hazards = run.context.get('hazards') or []
    for h in hazards:
        pos = h.get('target')
        if pos:
            x, y = x0+unit*pos[0], y0+unit*pos[1]
            yield ('dot', '#ffffff', x, y, 4.35)
            yield ('dot', '#b1432a', x, y, 2.9)
    if hazards:
        yield ('dot', '#b1432a', 236, 183, 2.9)
        yield ('text', INK, 246, 186, 8.5, '信号点。楼内隐患仅标记外部报警面板。')


def risk_graphic(run):
    readings = run.context.get('observed', {}).get('risk_samples', [])
    if len(readings) < 2 or not any(r['intensity'] for r in readings):
        return
    end = max(1, readings[-1]['seconds'])
    yield ('rect', '#f5f9f7', 0, 0, 516, 129)
    for i, (key, title, color) in enumerate([('intensity', '模型火势指数', '#b24b2c'),
                                            ('smoke_radius_m', '烟气半径（米）', '#317174')]):
        x0 = 38 + i*256
        limit = 100 if i == 0 else max(1, max(r[key] for r in readings))
        yield ('text', BRAND, x0-24, 17, 10, title)
        for j in range(3):
            y = 33 + j*33
            yield ('line', '#c7d9d5', .5, x0, y, x0+198, y)
            yield ('text', MUTED, x0-30, y+3, 7.5, f'{(2-j)*limit/2:.1f}')
        points = [(x0+198*s['seconds']/end, 99-66*s[key]/limit) for s in readings]
        for a, b in zip(points, points[1:]):
            yield ('line', color, 1.3, *a, *b)
        for point in points:
            yield ('dot', color, *point, 1.65)
        for j in range(3):
            yield ('text', MUTED, x0+j*99-5, 116, 7.5, f'{j*end/2:g} 秒')


def diagrams(run, index):
    return list(map_graphic(run)) if index == 6 else list(risk_graphic(run)) if index == 8 else []


def as_svg(items):
    if not items:
        return ''
    height = items[0][-1]
    parts = [f'<svg class="evidence-chart" role="img" aria-label="{escape(next(item[-1] for item in items if item[0] == "text"), quote=True)}" viewBox="0 0 516 {height}">']
    for kind, color, *args in items:
        if not all(isfinite(n) for n in (args[:-1] if kind == 'text' else args)):
            continue
        if kind == 'rect':
            x, y, w, h = args
            parts.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{color}"/>')
        elif kind == 'dot':
            x, y, r = args
            parts.append(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{color}"/>')
        elif kind == 'line':
            weight, x, y, xx, yy = args
            parts.append(f'<path d="M{x:g} {y:g}L{xx:g} {yy:g}" stroke="{color}" stroke-width="{weight:g}"/>')
        elif kind == 'text':
            x, y, size, label = args
            parts.append(f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" fill="{color}">{escape(str(label))}</text>')
    return ''.join(parts) + '</svg>'


def draw_diagram(pdf, items, left, page_height):
    if not items:
        return
    height = items[0][-1]
    pdf.space(height+12)
    c = pdf.c
    c.saveState()
    origin = page_height-pdf.y
    for kind, color, *args in items:
        c.setFillColor(HexColor(color))
        if kind == 'rect':
            x, y, w, h = args
            c.rect(left+x, origin-y-h, w, h, stroke=0, fill=1)
        elif kind == 'dot':
            x, y, r = args
            c.circle(left+x, origin-y, r, stroke=0, fill=1)
        elif kind == 'line':
            weight, x, y, xx, yy = args
            c.setLineWidth(weight)
            c.setStrokeColor(HexColor(color))
            c.line(left+x, origin-y, left+xx, origin-yy)
        elif kind == 'text':
            x, y, size, label = args
            pdf.text(left+x, pdf.y+y-size, label, size, color)
    c.restoreState()
    pdf.y += height+12
