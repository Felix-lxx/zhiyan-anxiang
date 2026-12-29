from collections import deque
from hashlib import sha256
import json
from math import dist
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.domain import MapObject, MapObjectType, RoadEdge, RoadEdgeStatus, RoadNode
from app.schemas.road_network import RoadNetworkEdit
from app.services.navigation_geometry import clear_segment


def list_nodes(session: Session, community_version_id: str) -> list[RoadNode]:
    return list(
        session.scalars(
            select(RoadNode).where(RoadNode.community_version_id == community_version_id).order_by(RoadNode.created_at.asc())
        )
    )


def list_edges(session: Session, community_version_id: str) -> list[RoadEdge]:
    return list(
        session.scalars(
            select(RoadEdge).where(RoadEdge.community_version_id == community_version_id).order_by(RoadEdge.created_at.asc())
        )
    )


def network_revision(version_id: str, nodes: list[RoadNode], edges: list[RoadEdge]) -> str:
    """Version-scoped fingerprint of the editable fields, independent of query order."""
    data = [
        version_id,
        sorted((n.id, n.name, n.x, n.y, n.is_exit) for n in nodes),
        sorted((e.id, e.name, e.start_node_id, e.end_node_id, e.width_meters, e.status.value) for e in edges),
    ]
    return sha256(json.dumps(data, separators=(',', ':')).encode()).hexdigest()


def _validate_geometry(session, version_id, points, edges, moved, redrawn):
    """Apply the frozen world's footprint convention to changed geometry only."""
    if not moved and not redrawn:
        return
    houses = [
        (obj.name, {
            'x': float(obj.geometry['x']), 'y': float(obj.geometry['y']),
            'width': max(2, min(20, float(obj.properties.get('width', 5)))),
            'depth': max(2, min(20, float(obj.properties.get('depth', 3)))),
        })
        for obj in session.scalars(select(MapObject).where(
            MapObject.community_version_id == version_id,
            MapObject.object_type == MapObjectType.BUILDING,
        ).with_for_update(read=True))
    ]
    occupied = {point for key, point in points.items() if key not in moved}
    for node_id in moved:
        point = points[node_id]
        if point in occupied:
            raise HTTPException(422, '该位置已有路口，请连接已有节点。')
        occupied.add(point)
        for name, house in houses:
            if not clear_segment(point, point, [house], .22):
                raise HTTPException(422, f'路口与{name}重叠，请移到楼外。')
    pairs = {frozenset((e.start_node_id, e.end_node_id)) for e in edges if e.id not in redrawn}
    for edge in edges:
        a, b = edge.start_node_id, edge.end_node_id
        if a not in points or b not in points:
            raise HTTPException(422, '道路的两个端点必须属于当前社区版本。')
        if edge.id in redrawn:
            pair = frozenset((a, b))
            if pair in pairs:
                raise HTTPException(422, f'「{edge.name}」与已有道路重复，请共用原路段。')
            pairs.add(pair)
        elif a not in moved and b not in moved:
            continue
        if dist(points[a], points[b]) < 1e-6:
            raise HTTPException(422, f'「{edge.name}」两端重合，请移动路口。')
        for name, house in houses:
            if not clear_segment(points[a], points[b], [house], edge.width_meters / 2):
                raise HTTPException(422, f'「{edge.name}」与{name}重叠，请绕开楼栋或调整路宽。')


def _check_new_ids(session: Session, ids: set[str]) -> None:
    if not ids:
        return
    for key in ids:
        try:
            parsed = UUID(key)
            if parsed.version != 4 or str(parsed) != key:
                raise ValueError
        except ValueError:
            raise HTTPException(422, '新增节点和道路须使用独立的 UUID4 标识。') from None
    for model in (RoadNode, RoadEdge):
        if session.scalar(select(model.id).where(model.id.in_(ids)).limit(1)) is not None:
            raise HTTPException(422, '不能使用其他社区版本的节点或道路标识。')


def edit_network(session: Session, version_id: str, edit: RoadNetworkEdit) -> None:
    """Validate before writing. The route holds the version lock and commits once."""
    nodes, edges = list_nodes(session, version_id), list_edges(session, version_id)
    if network_revision(version_id, nodes, edges) != edit.revision:
        raise HTTPException(409, '路网已在其他窗口修改，请重新加载后再编辑。')
    old_nodes = {n.id: n for n in nodes}
    old_edges = {e.id: e for e in edges}
    points = {n.id: (n.x, n.y) for n in edit.nodes}
    edge_ids = {e.id for e in edit.edges}
    if len(points) != len(edit.nodes) or len(edge_ids) != len(edit.edges) or edge_ids.intersection(points):
        raise HTTPException(422, '节点或道路标识重复。')
    _check_new_ids(session, (points.keys() - old_nodes.keys()) | (edge_ids - old_edges.keys()))
    moved = {k for k, point in points.items() if k not in old_nodes or point != (old_nodes[k].x, old_nodes[k].y)}
    redrawn = set()
    for e in edit.edges:
        if e.start_node_id not in points or e.end_node_id not in points:
            raise HTTPException(422, '请保留道路两端的节点，或一同移除相连道路。')
        prior = old_edges.get(e.id)
        if (prior is None or e.width_meters != prior.width_meters
                or (e.start_node_id, e.end_node_id) != (prior.start_node_id, prior.end_node_id)):
            redrawn.add(e.id)
    _validate_geometry(session, version_id, points, edit.edges, moved, redrawn)

    for n in edit.nodes:
        if n.id in old_nodes:
            node = old_nodes[n.id]
            node.name, node.x, node.y, node.is_exit = n.name, n.x, n.y, n.is_exit
        else:
            session.add(RoadNode(community_version_id=version_id, **n.model_dump()))
    session.flush()
    for e in edit.edges:
        if e.id in old_edges:
            edge = old_edges[e.id]
            edge.name, edge.width_meters, edge.status = e.name, e.width_meters, e.status
            edge.start_node_id, edge.end_node_id = e.start_node_id, e.end_node_id
        else:
            session.add(RoadEdge(community_version_id=version_id, **e.model_dump()))
    # Rewire surviving edges before deleting any old endpoint with cascading FKs.
    session.flush()
    for model, removed in ((RoadEdge, old_edges.keys() - edge_ids), (RoadNode, old_nodes.keys() - points.keys())):
        if removed:
            session.execute(delete(model).where(model.community_version_id == version_id, model.id.in_(removed)))


def create_node(session: Session, *, community_version_id: str, name: str, x: float, y: float, is_exit: bool) -> RoadNode:
    node = RoadNode(id=str(uuid4()), community_version_id=community_version_id, name=name, x=x, y=y, is_exit=is_exit)
    points = {n.id: (n.x, n.y) for n in list_nodes(session, community_version_id)}
    points[node.id] = (x, y)
    _validate_geometry(session, community_version_id, points, [], {node.id}, set())
    session.add(node)
    session.flush()
    return node


def node_belongs_to_version(session: Session, *, node_id: str, community_version_id: str) -> RoadNode | None:
    return session.scalar(
        select(RoadNode).where(RoadNode.id == node_id, RoadNode.community_version_id == community_version_id)
    )


def update_node(
    session: Session,
    node: RoadNode,
    *,
    name: str | None = None,
    x: float | None = None,
    y: float | None = None,
    is_exit: bool | None = None,
) -> RoadNode:
    position = (node.x if x is None else x, node.y if y is None else y)
    if position != (node.x, node.y):
        version_id = node.community_version_id
        points = {n.id: (n.x, n.y) for n in list_nodes(session, version_id)}
        points[node.id] = position
        _validate_geometry(session, version_id, points, list_edges(session, version_id), {node.id}, set())
    if name is not None:
        node.name = name
    if x is not None:
        node.x = x
    if y is not None:
        node.y = y
    if is_exit is not None:
        node.is_exit = is_exit
    session.flush()
    return node


def create_edge(
    session: Session,
    *,
    community_version_id: str,
    name: str,
    start_node_id: str,
    end_node_id: str,
    width_meters: float,
    status: RoadEdgeStatus,
) -> RoadEdge:
    edge = RoadEdge(
        id=str(uuid4()),
        community_version_id=community_version_id,
        name=name,
        start_node_id=start_node_id,
        end_node_id=end_node_id,
        width_meters=width_meters,
        status=status,
    )
    points = {n.id: (n.x, n.y) for n in list_nodes(session, community_version_id)}
    edges = list_edges(session, community_version_id)
    _validate_geometry(session, community_version_id, points, [*edges, edge], set(), {edge.id})
    session.add(edge)
    session.flush()
    return edge


def edge_belongs_to_version(session: Session, *, edge_id: str, community_version_id: str) -> RoadEdge | None:
    return session.scalar(
        select(RoadEdge).where(RoadEdge.id == edge_id, RoadEdge.community_version_id == community_version_id)
    )


def update_edge_status(session: Session, edge: RoadEdge, status: RoadEdgeStatus) -> RoadEdge:
    edge.status = status
    session.flush()
    return edge


def calculate_reachability(nodes: list[RoadNode], edges: list[RoadEdge]) -> dict:
    exit_ids = {node.id for node in nodes if node.is_exit}
    adjacency: dict[str, set[str]] = {node.id: set() for node in nodes}
    blocked_edge_count = 0
    for edge in edges:
        if edge.status == RoadEdgeStatus.BLOCKED:
            blocked_edge_count += 1
            continue
        adjacency[edge.start_node_id].add(edge.end_node_id)
        adjacency[edge.end_node_id].add(edge.start_node_id)

    reachable = set(exit_ids)
    queue = deque(exit_ids)
    while queue:
        current = queue.popleft()
        for neighbor in adjacency.get(current, set()):
            if neighbor not in reachable:
                reachable.add(neighbor)
                queue.append(neighbor)

    unreachable = [node.id for node in nodes if node.id not in reachable]
    issues: list[str] = []
    if not nodes:
        issues.append("尚未登记道路节点，无法判断通道可达性。")
    if not exit_ids:
        issues.append("未标记任何疏散出口节点，无法形成安全撤离终点。")
    if unreachable and exit_ids:
        issues.append(f"有 {len(unreachable)} 个节点无法经当前可通行道路抵达出口。")
    if blocked_edge_count:
        issues.append(f"有 {blocked_edge_count} 条道路边处于阻断状态，已从可达性计算中排除。")

    if not issues:
        status = "passed"
        summary = "所有道路节点均可经当前通行网络抵达出口。"
    elif exit_ids and not unreachable:
        status = "warning"
        summary = "出口仍可到达，但存在被阻断道路边，需在演练前复核。"
    else:
        status = "failed"
        summary = "当前道路网络未通过基础可达性检查。"
    return {
        "status": status,
        "summary": summary,
        "total_nodes": len(nodes),
        "reachable_nodes": len(reachable),
        "exit_node_count": len(exit_ids),
        "blocked_edge_count": blocked_edge_count,
        "unreachable_node_ids": unreachable,
        "issues": issues,
    }
