from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class GoalInterpretation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    building_id: str | None = Field(max_length=64)
    exit_preference: Literal["balanced", "north", "south"]
    priority_assist: bool


class GoalCreate(BaseModel):
    goal_review_fingerprint: str | None = Field(default=None, pattern=r'^[a-f0-9]{64}$')
    reviewed_interpretation: GoalInterpretation | None = None
    semantic_retrieval: bool = False
    pause_for_review: bool = False
    auto_replan: bool = False
    include_case_tasks: bool = False
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(min_length=8, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    goal: str = Field(min_length=2, max_length=2000)
    building_id: str | None = Field(default=None, max_length=64)
    resident_ids: list[str] = Field(default_factory=list, max_length=1000)
    household_ids: list[str] = Field(default_factory=list, max_length=100)
    priority_household_ids: list[str] = Field(default_factory=list, max_length=100)
    priority_assist: bool = True
    robot_broadcast: bool = False
    use_model: bool = False
    deep_comparison: bool = False
    floors: list[int] = Field(default_factory=list, max_length=30)
    objective: Literal['balanced', 'low_exposure', 'fast_arrival'] = 'balanced'
    forbidden_edge_ids: list[str] = Field(default_factory=list, max_length=64)
    forbidden_exits: list[Literal['north', 'south']] = Field(default_factory=list, max_length=2)

    @field_validator('household_ids', 'priority_household_ids')
    @classmethod
    def valid_households(cls, value):
        if any(not key.strip() or len(key) > 64 for key in value):
            raise ValueError('请选择有效住户编号。')
        return list(dict.fromkeys(value))

    @field_validator('floors')
    @classmethod
    def valid_floors(cls, value):
        if any(floor < 1 or floor > 100 for floor in value):
            raise ValueError('楼层应为 1–100 的整数。')
        return sorted(set(value))

    @field_validator("goal")
    @classmethod
    def meaningful(cls, value):
        if not value.strip(): raise ValueError("请输入训练目标")
        return value.strip()

    @model_validator(mode='after')
    def bind_review(self):
        if self.deep_comparison and not self.use_model:
            raise ValueError('需启用模型才能比较匿名候选。')
        if self.reviewed_interpretation and not self.goal_review_fingerprint:
            raise ValueError('模型解析结果须与目标确认单一起提交。')
        return self

class PlanAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(ge=1)
    candidate_id: str | None = Field(default=None, max_length=40)
    action: Literal["approve", "stop", "replan", "review"]
    use_model: bool = False
    deep_comparison: bool = False
    semantic_retrieval: bool = False
    objective: Literal['balanced', 'low_exposure', 'fast_arrival'] | None = None
    forbidden_exits: list[Literal['north', 'south']] | None = Field(default=None, max_length=2)

    @model_validator(mode='after')
    def revision_only(self):
        if self.deep_comparison and not self.use_model:
            raise ValueError('需启用模型才能比较匿名候选。')
        if self.action != 'replan' and (self.use_model or self.semantic_retrieval or self.objective is not None or self.forbidden_exits is not None):
            raise ValueError('修订约束和模型授权仅能用于重新比较，不能随批准请求修改方案。')
        if self.forbidden_exits is not None and len(set(self.forbidden_exits)) == 2:
            raise ValueError('两个出口不能同时禁止使用，请先处理通道。')
        return self
