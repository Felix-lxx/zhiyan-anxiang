from contextlib import contextmanager, nullcontext
from threading import RLock

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.routes.auth import AuthenticatedIdentity, get_current_identity
from app.api.routes.map_objects import require_current_version
from app.core.database import get_db
from app.models.domain import CommunityVersion, RoadEdge, RoadNode
from app.schemas.road_network import (
    ReachabilityCheckRead,
    RoadEdgeCreate,
    RoadEdgeRead,
    RoadEdgeStatusUpdate,
    RoadNetworkEdit,
    RoadNetworkRead,
    RoadNodeCreate,
    RoadNodeRead,
    RoadNodeUpdate,
)
from app.services.road_network import (
    calculate_reachability,
    create_edge,
    create_node,
    edge_belongs_to_version,
    edit_network,
    list_edges,
    list_nodes,
    network_revision,
    node_belongs_to_version,
    update_edge_status,
    update_node,
)


router = APIRouter(prefix="/communities/{community_id}/road-network", tags=["road network"])
_sqlite_road_lock = RLock()


@contextmanager
def network_version(session: Session, community_id: str, username: str, scene_id: str | None = None, *, write=False):
    """All writers, including the single-node tools, use the same version gate."""
    with _sqlite_road_lock if session.get_bind().dialect.name == 'sqlite' else nullcontext():
        try:
            version = require_current_version(session, community_id, username, scene_id)
            target = select(CommunityVersion.id).where(CommunityVersion.community_id == community_id)
            if scene_id is None:
                target = target.order_by(CommunityVersion.version_number.desc()).limit(1)
            else:
                # A scene owns a specific map, independent of new public versions.
                target = target.where(CommunityVersion.id == version.id)
            if session.scalar(target.with_for_update(read=not write)) != version.id:
                raise HTTPException(409, '当前社区版本已改变，请刷新地图。')
            if write and scene_id is not None:
                from app.services.workshop_slots import prepare_map_edit
                try:
                    prepare_map_edit(session, version)
                except ValueError as exc:
                    raise HTTPException(409, str(exc)) from exc
            yield version.id
            if write:
                session.commit()
        except HTTPException:
            session.rollback()
            raise
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(409, '路网已变化，请重新加载后再编辑。') from exc
        except SQLAlchemyError as exc:
            session.rollback()
            raise HTTPException(503, '道路网络服务暂不可用，请检查数据库连接。') from exc


def serialize_node(node: RoadNode) -> RoadNodeRead:
    return RoadNodeRead.model_validate(node)


def serialize_edge(edge: RoadEdge) -> RoadEdgeRead:
    return RoadEdgeRead.model_validate(edge)


def serialize_network(session: Session, version_id: str) -> RoadNetworkRead:
    nodes, edges = list_nodes(session, version_id), list_edges(session, version_id)
    return RoadNetworkRead(revision=network_revision(version_id, nodes, edges),
                           nodes=[serialize_node(node) for node in nodes],
                           edges=[serialize_edge(edge) for edge in edges])


@router.get("", response_model=RoadNetworkRead)
def get_road_network(
    community_id: str, scene_id: str | None = None,
    identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db),
) -> RoadNetworkRead:
    with network_version(session, community_id, identity.username, scene_id) as version_id:
        return serialize_network(session, version_id)


@router.post("/edit", response_model=RoadNetworkRead)
def save_road_network(
    community_id: str, payload: RoadNetworkEdit, scene_id: str | None = None,
    identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db),
) -> RoadNetworkRead:
    with network_version(session, community_id, identity.username, scene_id, write=True) as version_id:
        edit_network(session, version_id, payload)
        return serialize_network(session, version_id)


@router.post("/nodes", response_model=RoadNodeRead, status_code=status.HTTP_201_CREATED)
def post_node(
    community_id: str, payload: RoadNodeCreate, scene_id: str | None = None,
    identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db),
) -> RoadNodeRead:
    with network_version(session, community_id, identity.username, scene_id, write=True) as version_id:
        return serialize_node(create_node(session, community_version_id=version_id, **payload.model_dump()))


@router.patch("/nodes/{node_id}", response_model=RoadNodeRead)
def patch_node(
    community_id: str, node_id: str, payload: RoadNodeUpdate, scene_id: str | None = None,
    identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db),
) -> RoadNodeRead:
    with network_version(session, community_id, identity.username, scene_id, write=True) as version_id:
        node = node_belongs_to_version(session, node_id=node_id, community_version_id=version_id)
        if node is None:
            raise HTTPException(status_code=404, detail="未找到该道路节点。")
        return serialize_node(update_node(session, node, **payload.model_dump()))


@router.post("/edges", response_model=RoadEdgeRead, status_code=status.HTTP_201_CREATED)
def post_edge(
    community_id: str, payload: RoadEdgeCreate, scene_id: str | None = None,
    identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db),
) -> RoadEdgeRead:
    with network_version(session, community_id, identity.username, scene_id, write=True) as version_id:
        return serialize_edge(create_edge(session, community_version_id=version_id, **payload.model_dump()))


@router.patch("/edges/{edge_id}/status", response_model=RoadEdgeRead)
def patch_edge_status(
    community_id: str, edge_id: str, payload: RoadEdgeStatusUpdate, scene_id: str | None = None,
    identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db),
) -> RoadEdgeRead:
    with network_version(session, community_id, identity.username, scene_id, write=True) as version_id:
        edge = edge_belongs_to_version(session, edge_id=edge_id, community_version_id=version_id)
        if edge is None:
            raise HTTPException(status_code=404, detail="未找到该道路边。")
        return serialize_edge(update_edge_status(session, edge, payload.status))


@router.get("/reachability", response_model=ReachabilityCheckRead)
def get_reachability(
    community_id: str, scene_id: str | None = None,
    identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db),
) -> ReachabilityCheckRead:
    with network_version(session, community_id, identity.username, scene_id) as version_id:
        return ReachabilityCheckRead(**calculate_reachability(list_nodes(session, version_id), list_edges(session, version_id)))
