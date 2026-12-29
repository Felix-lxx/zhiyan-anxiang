from datetime import UTC, datetime

from sqlalchemy import case, select
from sqlalchemy.orm import Session, selectinload

from app.models.domain import Community, DecisionOption, DecisionPoint, Scene, SceneStatus, SceneTemplate, SceneVersion
from app.services.map_objects import current_version
from app.models.tasks import DecisionTask
from app.services.scenario_contracts import contract_for, scene_contract, require_available
from app.services.fire_sources import resolve_fire_source, fire_source_address
from app.services.scene_parameters import initial_parameters


TEMPLATES = [
    {"code": "night_charging_shed_fire", "name": "夜间电动自行车充电棚火灾", "description": "适用于集中充电棚起火、夜间居民疏散与消防通道占用处置。", "defaults": {"time": "20:15", "fire_source_type": "charging_shed", "wind": "微风", "initial_stage": "smoldering"}},
    {"code": "kitchen_fire", "name": "居民厨房火灾", "description": "适用于楼栋室内初起火灾、楼道疏散和物业响应。", "defaults": {"time": "18:30", "fire_source_type": "kitchen", "wind": "无", "initial_stage": "smoldering"}},
    {'code': 'outdoor_patrol', 'name': '自定义巡检', 'description': '在社区地图自选室外隐患，观察巡检或超时起火。',
     'defaults': {'time': '20:15', 'fire_source_type': 'outdoor_point', 'ignition_mode': 'patrol_timeout', 'detection_deadline_s': 120}},
]


def ensure_templates(session: Session) -> None:
    existing = {item.code for item in session.scalars(select(SceneTemplate))}
    for template in TEMPLATES:
        if template["code"] not in existing:
            session.add(SceneTemplate(**template))
    session.commit()


def list_templates(session: Session) -> list[SceneTemplate]:
    ensure_templates(session)
    # 主案例模板置顶，使场景工作台的默认选择与比赛演示案例一致。
    return list(session.scalars(select(SceneTemplate).order_by(
        case((SceneTemplate.code == 'night_charging_shed_fire', 0), (SceneTemplate.code == 'kitchen_fire', 1), else_=2),
        SceneTemplate.code)))


def list_scenes(session: Session, community_id: str) -> list[Scene]:
    statement = select(Scene).where(Scene.community_id == community_id).options(selectinload(Scene.versions), selectinload(Scene.template)).order_by(Scene.updated_at.desc())
    return list(session.scalars(statement))


def create_scene(session: Session, *, community: Community, template_id: str, name: str,
                 layout: dict | None = None, community_version_id: str | None = None) -> Scene | None:
    template = session.get(SceneTemplate, template_id)
    version = current_version(community)
    if template is None or version is None:
        return None
    require_available(contract_for(template.code))
    if layout is not None:
        from app.services.custom_layout import validate_layout
        from app.services.fire_sources import InvalidFireSource
        if template.code != 'outdoor_patrol':
            raise InvalidFireSource('自由布置仅适用于自定义巡检。')
        if community_version_id and version.id != community_version_id:
            raise InvalidFireSource('社区底图已更新，请重新打开场景准备后再布置。')
        parameters = validate_layout(session, version.id, layout)
    else:
        parameters = initial_parameters(session, version.id, template.defaults)
    scene = Scene(community_id=community.id, template_id=template.id, name=name, status=SceneStatus.DRAFT)
    session.add(scene)
    session.flush()
    scene_version = SceneVersion(scene_id=scene.id, community_version_id=version.id, version_number=1, status=SceneStatus.DRAFT, parameters=parameters)
    session.add(scene_version); session.flush()
    from app.services.scenario_tasks import ensure_standard_tasks
    ensure_standard_tasks(session, scene_version, template.code)
    session.commit()
    # expire_on_commit=False is used by the running API. A previously loaded
    # collection otherwise keeps the old published version after a draft insert.
    session.expire(scene, ["versions"])
    return session.scalar(select(Scene).where(Scene.id == scene.id).options(selectinload(Scene.versions)))


def update_scene_parameters(session: Session, *, scene: Scene, parameters: dict) -> Scene | None:
    require_available(scene_contract(scene))
    version = scene.versions[-1] if scene.versions else None
    if version is None:
        return None
    contract = scene_contract(scene)
    expected_type = parameters.get('fire_source_type', 'charging_shed')
    if expected_type not in contract.source_types:
        from app.services.fire_sources import InvalidFireSource
        raise InvalidFireSource('参数类型与案例不一致，请重新选择案例。')
    previous = version.parameters
    if (previous.get('fire_source_type') == 'custom') != (expected_type == 'custom'):
        previous = {}
    merged_parameters = {**previous, **parameters, 'fire_source_type': expected_type}
    if version.community_version.version_number < 0:
        from app.services.workshop_slots import draft_parameters
        merged_parameters = draft_parameters(version, merged_parameters)
        scene.updated_at = datetime.now(UTC)
    elif expected_type == 'custom':
        from app.services.custom_layout import validate_layout
        merged_parameters = validate_layout(session, version.community_version_id, merged_parameters)
    elif expected_type == 'outdoor_point':
        from app.services.patrol_world import validate_patrol_location
        validate_patrol_location(session, version.community_version_id, merged_parameters)
    else:
        source = resolve_fire_source(session, version.community_version_id, merged_parameters)
        merged_parameters['fire_source'] = fire_source_address(source, merged_parameters)
    if merged_parameters.get('population_profile') is not None:
        from pydantic import ValidationError
        from app.schemas.scene import PopulationProfile
        from app.services.fire_sources import InvalidFireSource
        try:
            profile = PopulationProfile.model_validate(merged_parameters['population_profile'])
        except ValidationError as exc:
            raise InvalidFireSource('成员需求配置无效：'+exc.errors()[0]['msg']) from exc
        if merged_parameters.get('community_profile')!='night_shift':
            raise InvalidFireSource('成员需求配置需启用社区夜班规则；切换基础规则时请清除自主配置。')
        if any(getattr(profile, field)>merged_parameters['resident_count']
               for field in ('mobility_count','direct_contact_count','sleeping_count')):
            raise InvalidFireSource('每项成员需求人数不能超过参演总人数；请先调整成员配置。')
        merged_parameters['population_profile'] = profile.model_dump()
    save_draft(session, scene, version, merged_parameters)
    session.commit()
    session.expire(scene, ["versions"])
    return session.scalar(select(Scene).where(Scene.id == scene.id).options(selectinload(Scene.versions)))


def save_draft(session: Session, scene: Scene, version: SceneVersion, merged_parameters: dict,
               *, community_version_id: str | None = None) -> SceneVersion:
    """Preserve the decision graph and tasks when a published scene is edited."""
    expected_type = merged_parameters.get('fire_source_type')
    if version.status == SceneStatus.PUBLISHED or scene.status == SceneStatus.PUBLISHED:
        # Published versions are immutable evidence. Editing one creates a new
        # draft while preserving its decision flow for continued authoring.
        draft = SceneVersion(
            scene_id=scene.id,
            community_version_id=community_version_id or version.community_version_id,
            version_number=version.version_number + 1,
            status=SceneStatus.DRAFT,
            parameters=merged_parameters,
        )
        session.add(draft)
        session.flush()
        cloned_points: dict[str, DecisionPoint] = {}
        for point in version.decision_points:
            clone = DecisionPoint(
                scene_version_id=draft.id,
                name=point.name,
                trigger_condition=point.trigger_condition,
                responsible_role=point.responsible_role,
                time_limit_seconds=point.time_limit_seconds,
            )
            session.add(clone)
            session.flush()
            cloned_points[point.id] = clone
        for point in version.decision_points:
            for option in point.options:
                next_point = cloned_points.get(option.next_decision_point_id) if option.next_decision_point_id else None
                session.add(DecisionOption(
                    decision_point_id=cloned_points[point.id].id,
                    label=option.label,
                    consequence=option.consequence,
                    next_decision_point_id=next_point.id if next_point else None,
                ))
        # Tasks belong to a version AND a decision point. Copy both references;
        # otherwise editing a published scene silently removes its drill tasks.
        for task in session.scalars(select(DecisionTask).where(DecisionTask.scene_version_id == version.id)):
            point = cloned_points.get(task.decision_point_id)
            if point is not None:
                from app.services.scenario_tasks import resolved_kind
                session.add(DecisionTask(scene_version_id=draft.id, decision_point_id=point.id,
                    title=task.title, kind=resolved_kind(task, expected_type=='kitchen'), target=task.target, deadline_seconds=task.deadline_seconds, status='pending'))
        scene.status = SceneStatus.DRAFT
        target_version = draft
    else:
        if community_version_id:
            version.community_version_id = community_version_id
        version.parameters = merged_parameters
        target_version = version
    # Legacy scenes can predate the standard task contract. Saving a valid
    # configuration repairs the editable version, never its published source
    # or an existing drill's frozen world. Existing/custom tasks are preserved.
    from app.services.scenario_tasks import ensure_standard_tasks
    ensure_standard_tasks(session, target_version, scene_contract(scene).code)
    return target_version


def update_charging_shed_parameters(session: Session, *, scene: Scene, parameters: dict) -> Scene | None:
    """Compatibility adapter for existing integrations."""
    return update_scene_parameters(session, scene=scene, parameters=parameters)
