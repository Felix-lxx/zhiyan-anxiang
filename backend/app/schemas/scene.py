from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator, field_serializer

from app.models.domain import SceneStatus
from app.schemas.map_director import CustomDrillParameters


class ScenarioCapabilitiesRead(BaseModel):
    code: str
    contract_version: int
    title: str
    status: Literal["available", "planned", "unsupported"]
    notice: str
    source_types: list[str]
    location_kinds: list[str]
    features: list[str]
    parameter_schema: str | None
    environment_model: str | None
    can_create: bool
    can_configure: bool
    can_preview: bool
    can_publish: bool
    can_run: bool


class SceneTemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    code: str
    name: str
    description: str
    defaults: dict[str, Any]

    @computed_field
    @property
    def capabilities(self) -> ScenarioCapabilitiesRead:
        from app.services.scenario_contracts import contract_for
        return ScenarioCapabilitiesRead.model_validate(contract_for(self.code).payload())


class SceneCreate(BaseModel):
    template_id: str
    name: str = Field(min_length=2, max_length=120)
    layout: CustomDrillParameters | None = None
    community_version_id: str | None = None


class WorkshopSlotCreate(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=120)
    blank: bool = Field(strict=True)


class SceneVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    community_version_id: str
    version_number: int
    status: SceneStatus
    parameters: dict[str, Any]


class SceneRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    community_id: str
    template_id: str
    name: str
    status: SceneStatus
    created_at: datetime
    updated_at: datetime
    versions: list[SceneVersionRead]
    capabilities: ScenarioCapabilitiesRead | None = None


class ResidentPlacement(BaseModel):
    model_config = ConfigDict(extra='forbid')
    building_id: str = Field(min_length=1, max_length=64)
    floor: int = Field(ge=1, le=20, strict=True)
    room_key: str | None = Field(default=None, pattern=r'^[a-zA-Z][a-zA-Z0-9_-]{0,31}$')
    age: int = Field(ge=1, le=120, strict=True)
    lives_alone: bool = False
    mobility: bool = False
    direct_contact: bool = False
    sleeping: bool = False


class PopulationProfile(BaseModel):
    model_config = ConfigDict(extra='forbid')

    mobility_count: int = Field(ge=0, le=1000, strict=True)
    direct_contact_count: int = Field(ge=0, le=1000, strict=True)
    sleeping_count: int = Field(ge=0, le=1000, strict=True)
    awake_preparation_seconds: int = Field(default=8, ge=0, le=120, strict=True)
    sleeping_preparation_seconds: int = Field(default=25, ge=0, le=180, strict=True)
    walking_speed: float = Field(default=1.25, ge=.8, le=1.8, allow_inf_nan=False, strict=True)
    mobility_walking_speed: float = Field(default=.65, ge=.3, le=1.2, allow_inf_nan=False, strict=True)
    placed_members: list[ResidentPlacement] = Field(default_factory=list, max_length=100)

    @model_validator(mode='after')
    def coherent_response(self):
        if self.mobility_walking_speed > self.walking_speed:
            raise ValueError('行动受限速度不能高于自主行动速度。')
        if self.sleeping_preparation_seconds < self.awake_preparation_seconds:
            raise ValueError('熟睡准备时间不能短于清醒准备时间。')
        return self


class CommunityTrainingParameters(BaseModel):
    building_release_mode: Literal['shared_corridor', 'assembly_serial'] = 'shared_corridor'
    community_profile: Literal['legacy', 'night_shift'] = 'legacy'
    duty_staff_count: int = Field(default=4, ge=1, le=8)
    simulation_seed: int = Field(default=2026, ge=0, le=2147483647)
    population_profile: PopulationProfile | None = None

    @field_serializer('population_profile')
    def serialize_population_profile(self, value):
        # Preserve defaults within an explicitly supplied profile even when
        # the outer PATCH is serialized with exclude_unset=True.
        return value.model_dump() if value is not None else None

    @model_validator(mode='after')
    def population_limits(self):
        if self.population_profile is None:
            return self
        if self.community_profile != 'night_shift':
            raise ValueError('请先启用社区夜班规则，再配置成员需求。')
        count = getattr(self, 'resident_count', 0)
        placed = self.population_profile.placed_members
        if len(placed) > count:
            raise ValueError('指定成员人数不能超过居民总数。')
        for name in ('mobility_count', 'direct_contact_count', 'sleeping_count'):
            total = getattr(self.population_profile, name)
            fixed = sum(getattr(member, name.removesuffix('_count')) for member in placed)
            if total > count:
                raise ValueError('每项需求人数不能超过参演居民总数；各项可以重叠。')
            if not fixed <= total <= fixed + count - len(placed):
                raise ValueError('指定成员的需求与总人数不一致，请调整该项总数。')
        return self


class OutdoorTrainingParameters(CommunityTrainingParameters):
    start_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    wind_direction: str = Field(min_length=1, max_length=32)
    resident_count: int = Field(ge=1, le=1000)
    hydrant_status: str = Field(pattern=r"^(available|faulty)$")
    south_lane_status: str = Field(pattern=r"^(open|restricted|blocked)$")
    stair_width: float = Field(default=1.2, ge=0.6, le=3.0)


class ChargingShedParametersUpdate(OutdoorTrainingParameters):
    fire_source_type: Literal['charging_shed'] = 'charging_shed'
    fire_source_object_id: str = Field(min_length=1, max_length=64)


class GroundPoint(BaseModel):
    x: float = Field(ge=0, le=100, allow_inf_nan=False)
    y: float = Field(ge=0, le=100, allow_inf_nan=False)


class ExtraHazard(BaseModel):
    ground_point: GroundPoint
    hazard_type: Literal['electrical','battery','debris'] = 'electrical'
    latent_s: int = Field(default=0, ge=0, le=600)
    detection_deadline_s: int = Field(ge=1, le=600)


class PatrolSettings(BaseModel):
    vehicle_count: int = Field(default=1, ge=1, le=4)
    speed_mps: float = Field(default=2., ge=.3, le=5, allow_inf_nan=False)
    strategy: Literal['coverage','loop','itinerary'] = 'coverage'
    obstacle_profile: Literal['structures','structures_and_vehicles'] = 'structures'
    radius_m: float = Field(default=12, ge=1, le=35, allow_inf_nan=False)
    fov_deg: float = Field(default=360, ge=15, le=360, allow_inf_nan=False)
    sample_period_s: int = Field(default=2, ge=1, le=30)
    required_hits: int = Field(default=3, ge=1, le=20)
    start_node_id: str | None = Field(default=None, max_length=64)
    waypoint_node_ids: list[str] = Field(default_factory=list, max_length=40)
    signal_gaps_s: list[tuple[int, int]] = Field(default_factory=list, max_length=20)

    @model_validator(mode='after')
    def valid_gaps(self):
        if any(start < 0 or end <= start for start, end in self.signal_gaps_s):
            raise ValueError('信号中断起止秒无效。')
        return self


class CustomPatrolParameters(OutdoorTrainingParameters):
    fire_source_type: Literal['outdoor_point']
    ground_point: GroundPoint | None = None
    hazard_type: Literal['electrical','battery','debris','charging_shed','kitchen'] = 'electrical'
    hazard_object_id: str | None = Field(default=None, max_length=64)
    hazard_floor: int = Field(default=1, ge=1, le=20)
    hazard_room: str = Field(default='east', min_length=1, max_length=64)
    latent_s: int = Field(default=0, ge=0, le=600)
    response_window_s: int = Field(default=60, ge=1, le=600)
    additional_hazards: list[ExtraHazard] = Field(default_factory=list, max_length=3)
    ignition_mode: Literal['patrol_timeout'] = 'patrol_timeout'
    detection_deadline_s: int = Field(default=120, ge=1, le=600)
    patrol: PatrolSettings = Field(default_factory=PatrolSettings)
    initial_blocked_edge_ids: list[str] = Field(default_factory=list, max_length=64)
    allow_missed_detection: bool = False


class FireSourceCandidateRead(BaseModel):
    id: str
    name: str
    object_type: Literal['charging_shed', 'building']
    floors: int = 1
    rooms: list[dict] = Field(default_factory=list)


class KitchenParametersUpdate(CommunityTrainingParameters):
    fire_source_type: Literal['kitchen']
    fire_source_object_id: str = Field(min_length=1, max_length=64)
    fire_floor: int = Field(ge=1, le=20)
    fire_room: str = Field(min_length=1, max_length=32, pattern=r'^[a-zA-Z][a-zA-Z0-9_-]*$')
    room_door_state: Literal['open', 'closed'] = 'open'
    start_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    wind_direction: str = Field(min_length=1, max_length=32)
    resident_count: int = Field(ge=1, le=1000)
    hydrant_status: str = Field(pattern=r"^(available|faulty)$")
    south_lane_status: str = Field(pattern=r"^(open|restricted|blocked)$")
    stair_width: float = Field(default=1.2, ge=0.6, le=3.0)


class SimulationPreviewRead(BaseModel):
    configuration_validation: dict[str, Any] | None = None
    simulation: dict[str, Any] = Field(default_factory=dict)
    minute: int
    at_seconds: int | None = None
    fire_level: str
    smoke_level: str
    risk_level: str
    affected_targets: list[str]
    route_advice: str
    explanation: str
