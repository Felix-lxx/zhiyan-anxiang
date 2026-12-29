"""Private maps for the five-step custom exercise designer.

Community maps use positive version numbers. Private drafts share the same
foreign keys and transactions, with a separate negative version namespace.
"""
from copy import deepcopy
from datetime import UTC, datetime
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.domain import (
    Community, CommunityVersion, MapObject, RoadEdge, RoadNode, Scene, SceneStatus, SceneTemplate, SceneVersion,
)
from app.schemas.map_director import CustomDrillParameters
from app.services.fire_sources import InvalidFireSource
from app.services.map_objects import current_version
from app.services.scenario_tasks import ensure_standard_tasks
from app.services.scenes import ensure_templates, save_draft


def _custom_version(scene: Scene | None, community_id: str) -> SceneVersion:
    if (scene is None or scene.community_id != community_id or not scene.versions
            or scene.template.code != 'outdoor_patrol'
            or scene.versions[-1].parameters.get('fire_source_type') != 'custom'):
        raise ValueError('请选择本社区的自定义演练存档。')
    version = scene.versions[-1]
    if version.community_version.community_id != community_id:
        raise ValueError('该存档与当前社区不匹配，请重新选择。')
    return version


def editor_version(session: Session, community: Community, scene_id: str | None = None) -> CommunityVersion:
    if scene_id is None:
        version = current_version(community)
        if version is None or version.version_number < 0:
            raise ValueError('请先建立社区底图。')
        return version
    version = _custom_version(session.get(Scene, scene_id), community.id).community_version
    if version.version_number >= 0 or version.map_snapshot.get('workshop_scene_id') != scene_id:
        raise ValueError('请先打开自定义存档，再编辑该存档的地图。')
    return version


def _locked_scene(session: Session, scene_id: str) -> Scene | None:
    return session.scalar(select(Scene).where(Scene.id == scene_id).with_for_update()
                          .execution_options(populate_existing=True))


def prepare_map_edit(session: Session, version: CommunityVersion) -> None:
    """Start a draft in the object/road edit transaction, retaining stable map IDs."""
    if version.version_number >= 0:
        return
    session.execute(select(CommunityVersion.id).where(CommunityVersion.id == version.id).with_for_update())
    scene = _locked_scene(session, version.map_snapshot.get('workshop_scene_id'))
    current = _custom_version(scene, version.community_id)
    if current.community_version_id != version.id:
        raise ValueError('存档地图已变更，请重新打开。')
    if scene.status == SceneStatus.PUBLISHED or current.status == SceneStatus.PUBLISHED:
        save_draft(session, scene, current, deepcopy(current.parameters))
    scene.updated_at = datetime.now(UTC)
    session.flush()


def draft_parameters(version: SceneVersion, parameters: dict) -> dict:
    """Allow unfinished layouts. Full reference and access checks run at publication."""
    if version.community_version.map_snapshot.get('workshop_scene_id') != version.scene_id:
        raise InvalidFireSource('存档地图不匹配，请重新打开。')
    if parameters.get('fire_source_type') != 'custom':
        raise InvalidFireSource('自定义存档只能保存自定义演练配置。')
    try:
        return CustomDrillParameters.model_validate(parameters).model_dump()
    except ValidationError as exc:
        raise InvalidFireSource(exc.errors()[0]['msg'].removeprefix('Value error, ')) from exc


def _remap(value, ids, key=''):
    if isinstance(value, dict):
        return {field: _remap(item, ids, field) for field, item in value.items()}
    if isinstance(value, list):
        return [_remap(item, ids, key) for item in value]
    if isinstance(value, str) and (key == 'id' or key.endswith(('_id', '_ids'))):
        return ids.get(value, value)
    return value


def _new_map(session: Session, scene: Scene, source: CommunityVersion | None):
    lowest = session.scalar(select(func.min(CommunityVersion.version_number)).where(
        CommunityVersion.community_id == scene.community_id))
    version = CommunityVersion(community_id=scene.community_id, version_number=min(0, lowest or 0)-1,
                               name=scene.name, map_snapshot={'schema_version': 1, 'workshop_scene_id': scene.id})
    session.add(version)
    session.flush()
    if source is None:
        return version, {}

    # Copy only editable geometry. Source undo receipts must never work in another slot.
    session.execute(select(CommunityVersion.id).where(CommunityVersion.id == source.id).with_for_update(read=True))
    def rows(model):
        return list(session.scalars(select(model).where(model.community_version_id == source.id)
                                    .order_by(model.created_at, model.id).with_for_update(read=True)))

    objects, nodes, edges = rows(MapObject), rows(RoadNode), rows(RoadEdge)
    ids = {item.id: str(uuid4()) for item in [*objects, *nodes, *edges]}
    for obj in objects:
        session.add(MapObject(id=ids[obj.id], community_version_id=version.id, object_type=obj.object_type,
                              name=obj.name, geometry=deepcopy(obj.geometry), properties=_remap(obj.properties, ids)))
    for node in nodes:
        session.add(RoadNode(id=ids[node.id], community_version_id=version.id, name=node.name,
                             x=node.x, y=node.y, is_exit=node.is_exit))
    session.flush()
    for edge in edges:
        if edge.start_node_id not in ids or edge.end_node_id not in ids:
            raise ValueError('原地图中有道路缺少端点，请修复后重试。')
        session.add(RoadEdge(id=ids[edge.id], community_version_id=version.id, name=edge.name,
                             start_node_id=ids[edge.start_node_id], end_node_id=ids[edge.end_node_id],
                             status=edge.status, width_meters=edge.width_meters))
    session.flush()
    return version, ids


def create_slot(session: Session, community: Community, name: str, blank: bool) -> Scene:
    template_query = select(SceneTemplate).where(SceneTemplate.code == 'outdoor_patrol')
    template = session.scalar(template_query)
    if not template:
        ensure_templates(session)
        template = session.scalar(template_query)
    session.execute(select(Community.id).where(Community.id == community.id).with_for_update())
    scene = Scene(community_id=community.id, template=template, name=name, status=SceneStatus.DRAFT)
    session.add(scene)
    session.flush()
    private, _ = _new_map(session, scene, None if blank else editor_version(session, community))
    version = SceneVersion(scene_id=scene.id, community_version_id=private.id, version_number=1,
                           status=SceneStatus.DRAFT, parameters=CustomDrillParameters(fire_source_type='custom').model_dump())
    session.add(version)
    ensure_standard_tasks(session, version, template.code)
    return scene


def open_slot(session: Session, community: Community, scene_id: str) -> Scene:
    # Serialize legacy first-open and private version allocation for this community.
    session.execute(select(Community.id).where(Community.id == community.id).with_for_update())
    scene = _locked_scene(session, scene_id)
    current = _custom_version(scene, community.id)
    if current.community_version.version_number < 0:
        editor_version(session, community, scene_id)
        return scene
    private, ids = _new_map(session, scene, current.community_version)
    save_draft(session, scene, current, _remap(current.parameters, ids), community_version_id=private.id)
    scene.updated_at = datetime.now(UTC)
    session.flush()
    session.expire(scene, ['versions'])
    return scene
