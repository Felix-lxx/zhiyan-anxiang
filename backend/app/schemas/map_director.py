"""Inputs shared by the composer and the live map tools."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

MapKind = Literal['fire', 'elder', 'block', 'reopen', 'explosion', 'burnout',
                  'collapse', 'tree_fire', 'stampede']
ObjectId = Annotated[str, Field(min_length=1, max_length=64)]


class MapPlacement(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)

    kind: MapKind
    fire_type: Literal['debris', 'electrical', 'kitchen', 'charging', 'other'] | None = None
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    object_id: ObjectId | None = None
    floor: int = Field(default=1, ge=1, le=20, strict=True)
    room_key: str | None = Field(default=None, pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,31}$')
    count: int = Field(default=1, ge=1, le=20, strict=True)
    age: int = Field(default=75, ge=60, le=120, strict=True)
    needs_escort: bool = True
    edge_ids: list[ObjectId] = Field(default_factory=list, max_length=128)
    at_s: int = Field(default=0, ge=0, le=3600, strict=True)
    radius_m: float = Field(default=8, ge=1, le=35)
    intensity: int = Field(default=18, ge=5, le=100, strict=True)
    break_type: Literal['road', 'power'] = 'road'

    @model_validator(mode='after')
    def validate_target(self):
        if self.fire_type and self.kind != 'fire':
            raise ValueError('只有起火事件可以设置火灾类型。')
        road = self.kind in {'block', 'reopen'} or (self.kind == 'burnout' and self.break_type == 'road')
        if road != bool(self.edge_ids) or len(set(self.edge_ids)) != len(self.edge_ids):
            raise ValueError('请在地图上划过实际路段，每条路选择一次。')
        if self.object_id and self.kind not in {'elder', 'fire', 'collapse', 'burnout', 'explosion'}:
            raise ValueError('请在室外地面选点。')
        if self.kind == 'collapse' and not self.object_id:
            raise ValueError('请点击要模拟坍塌的住宅楼。')
        if self.room_key and (not self.object_id or self.kind not in {'fire', 'elder'}):
            raise ValueError('房间必须属于选中的住宅楼。')
        if self.at_s and self.kind in {'elder', 'block', 'reopen'}:
            raise ValueError('人员和通行条件请直接布置在地图上。')
        return self


class EscapeRoute(BaseModel):
    model_config = ConfigDict(extra='forbid')

    building_id: ObjectId | None = None
    exit_node_id: ObjectId
    via_node_ids: list[ObjectId] = Field(default_factory=list, max_length=32)

    @model_validator(mode='after')
    def check_points(self):
        if self.exit_node_id in self.via_node_ids or len(set(self.via_node_ids)) != len(self.via_node_ids):
            raise ValueError('疏散途经点不能重复，也不能包含出口。')
        return self


class InspectionTask(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    title: str = Field(min_length=2, max_length=80)
    object_id: ObjectId | None = None
    deadline_seconds: int = Field(ge=5, le=3600, strict=True)


class CustomDrillParameters(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)

    fire_source_type: Literal['custom']
    placements: list[MapPlacement] = Field(default_factory=list, max_length=100)
    inspection_tasks: list[InspectionTask] = Field(default_factory=list, max_length=20)
    escape_routes: list[EscapeRoute] = Field(default_factory=list, max_length=128)
    start_time: str = Field(default='15:00', pattern=r'^([01]\d|2[0-3]):[0-5]\d$')
    wind_direction: str = Field(default='微风', min_length=1, max_length=32)
    resident_count: int = Field(default=12, ge=0, le=1000, strict=True)
    hydrant_status: Literal['available', 'faulty'] = 'available'
    south_lane_status: Literal['open', 'restricted', 'blocked'] = 'open'
    stair_width: float = Field(default=1.2, ge=.6, le=3.)
    duty_staff_count: int = Field(default=4, ge=1, le=8, strict=True)
    auto_evacuate: bool = True

    @model_validator(mode='after')
    def validate_composition(self):
        if len({route.building_id for route in self.escape_routes}) != len(self.escape_routes):
            raise ValueError('全区默认及每栋住宅分别只能设置一条疏散路线。')
        if any(p.kind == 'reopen' for p in self.placements):
            raise ValueError('准备阶段请移除封路标记，现场再使用复通工具。')
        if self.resident_count + sum(p.count for p in self.placements if p.kind == 'elder') > 1000:
            raise ValueError('布置人数与普通居民合计不能超过 1000 人。')
        return self
