"""Geometry for newly frozen kitchen worlds, shared by fire and walking nodes."""
import math
import re


CORRIDOR_CLEAR_WIDTH = 1.5


def standing_grid(width, depth):
    # Leave a 0.30 m body radius at every wall and explicit spacing between bodies.
    return (min(2, max(1, int((width-.6)//.64)+1)),
            min(2, max(1, int((depth-.6)//.7)+1)))


def door_portal(room: dict, hall: dict, width: float) -> dict:
    """Freeze the wall intersection, not the room centre or the hallway node."""
    dx, dy = hall['x'] - room['x'], hall['y'] - room['y']
    length = math.hypot(dx, dy)
    if length < 1e-8:
        raise ValueError('房门通道缺少方向，请检查房间与走廊位置。')
    t = min(1., room['width'] / (2 * abs(dx)) if dx else math.inf,
            room['depth'] / (2 * abs(dy)) if dy else math.inf)
    return dict(x=room['x'] + dx*t, y=room['y'] + dy*t, height=room['height'],
                width=width, normal_x=dx/length, normal_y=dy/length,
                clearance_radius=.28, wall_depth=.1)


def kitchen_stairwell(building: dict, stair_width: float) -> dict | None:
    """Reserve the two flights, their guards and a common landing in a new two-home plan."""
    if building.get('properties', {}).get('room_layout') is not None:
        return None
    w, d, y = building['width'], building['depth'], building['y']
    half = stair_width + .28
    span = w - .12  # outer wall centrelines
    depth = min(d * .4, d / 2 - .95)
    turn = max(1.1, stair_width)
    # Compact or unusually wide-stair plans keep the existing side stair.
    if span / 2 - half < 2.7 or depth + 1e-8 < turn + 1.85:
        return None
    front = y - CORRIDOR_CLEAR_WIDTH / 2 - .10
    return dict(x=building['x'], width=2*half, span=span, front=front, back=front-depth,
                landing_depth=turn, hall_y=front+1.35)


def kitchen_ground_height(building: dict, stair_width: float) -> float:
    """New raised entrances descend five steps to street level."""
    return .90 if kitchen_stairwell(building, stair_width) else .18


def kitchen_rooms(building: dict, stair_width: float = 1.2) -> dict:
    x, y = building['x'], building['y']
    width, depth = building['width'], building['depth']
    # Reserve the stair flight, its slab opening and a solid landing margin.
    left = x - width * .3 + stair_width / 2 + .2
    right = x + width / 2 - .2
    room_width = (right - left - .2) / 2
    # The room wall must sit beyond the actual corridor half-width and wall margin.
    # The previous 5%-of-depth gap was only .4 m in an 8 m building.
    corridor_front = y - CORRIDOR_CLEAR_WIDTH / 2 - .10
    rear_wall = y - depth / 2 + .10
    room_depth = min(depth * .4, corridor_front - rear_wall)
    configured = building.get('properties', {}).get('room_layout')
    if configured is not None:
        if not isinstance(configured, list) or not 1 <= len(configured) <= 12:
            raise ValueError('房间表必须包含1–12个面向公共走廊的房间。')
        rooms = {}
        for item in configured:
            if not isinstance(item, dict) or not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_-]{0,31}', str(item.get('id', ''))):
                raise ValueError('房间编号格式无效。')
            if item['id'] in rooms or not isinstance(item.get('label'), str) or not 1 <= len(item['label'].strip()) <= 60:
                raise ValueError('房间编号须唯一，名称须为1–60字。')
            values = [item.get(key) for key in ('x_offset', 'y_offset', 'width', 'depth')]
            if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
                raise ValueError('房间位置与尺寸必须为有限数值。')
            dx, dy, rw, rd = values
            capacity = item.get('capacity')
            if type(capacity) is not int or not 1 <= capacity <= 4:
                raise ValueError('当前房间站位模型支持每间1–4人；请配置更多房间表达更大容量。')
            columns, rows = standing_grid(rw, rd)
            if capacity > columns*rows:
                raise ValueError('房间净尺寸不足以容纳所填容量，请扩大房间或降低容量。')
            room = dict(x=x+dx, y=y+dy, width=rw, depth=rd, capacity=capacity, label=item['label'].strip())
            if (rw < 1.2 or rd < 1.12 or room['x']-rw/2 < left or room['x']+rw/2 > right
                    or room['y']-rd/2 < rear_wall or abs(room['y']+rd/2-corridor_front) > .02):
                raise ValueError('房间须位于建筑内、避开楼梯且前沿对齐公共走廊，不能穿墙或穿过其他房间。')
            if any(abs(room['x']-other['x']) < (rw+other['width'])/2+.19 for other in rooms.values()):
                raise ValueError('房间之间至少保留0.2米墙体间隔。')
            rooms[item['id']] = room
        return rooms
    core = kitchen_stairwell(building, stair_width)
    if core:
        left, right = x - core['span']/2, x + core['span']/2
        room_width = (core['span'] - core['width']) / 2
    if room_width < 1.2 or room_depth < 1.12:
        raise ValueError('住宅平面过小或楼梯过宽，无法容纳两间厨房及独立通道；请调整建筑宽深或楼梯宽度。')
    rooms = {
        side: {'label': '西侧厨房' if side == 'west' else '东侧厨房', 'capacity': 4,
               'x': left + room_width / 2 if side == 'west' else right - room_width / 2,
               'y': corridor_front - room_depth / 2, 'width': room_width, 'depth': room_depth}
        for side in ('west', 'east')
    }
    # A compact dwelling needs a separate threshold: reserve the private
    # entrance before the shared corridor, rather than visiting the kitchen.
    if room_depth >= 3 and room_width >= 2.5:
        for room in rooms.values():
            original_front = room['y'] + room['depth']/2
            # Keep a gap for both door leaves and their handles; a .95 m
            # separation clipped an open entry leaf into the closed kitchen door.
            room['depth'] -= 1.03
            room['y'] -= .515
            room['entrance'] = {
                'x': room['x'], 'y': original_front - .425,
                'width': room_width, 'depth': .85,
            }
    for room in rooms.values():
        columns, rows = standing_grid(room['width'], room['depth'])
        room['capacity'] = min(4, columns*rows)
    return rooms
