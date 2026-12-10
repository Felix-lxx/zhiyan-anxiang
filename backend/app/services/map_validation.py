"""Shared editable-map constraints. Frozen historical worlds are never rewritten."""
import math

from app.models.domain import MapObjectType


def validate_map_object(object_type, geometry, properties):
    if not isinstance(geometry, dict) or any(
        isinstance(geometry.get(key), bool) or not isinstance(geometry.get(key), (int, float))
        or not math.isfinite(geometry[key]) or not 0 <= geometry[key] <= 100 for key in ('x', 'y')
    ):
        raise ValueError('对象坐标必须是0–100范围内的有限数值。')
    if not isinstance(properties, dict):
        raise ValueError('对象属性必须为结构化属性表。')
    if object_type != MapObjectType.BUILDING:
        return
    floors = properties.get('floors', 6)
    if type(floors) is not int or not 1 <= floors <= 20:
        raise ValueError('住宅楼层必须为1–20的整数。')
    for key, default, lower, upper in [('width', 5, 2, 20), ('depth', 3, 2, 20), ('stair_width', 1.2, .6, 3)]:
        value = properties.get(key, default)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not lower <= value <= upper:
            raise ValueError(f'住宅{key}必须在{lower}–{upper}范围内。')
    if 'room_layout' in properties:
        from app.services.indoor_layout import kitchen_rooms
        kitchen_rooms({**geometry, 'width': properties.get('width', 5),
                       'depth': properties.get('depth', 3), 'properties': properties},
                      properties.get('stair_width', 1.2))
