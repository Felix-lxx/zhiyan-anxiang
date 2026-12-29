from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import jwt
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.domain import Community, CommunityVersion, MapObject, MapObjectType
from app.services.map_validation import validate_map_object


class MapObjectConflict(Exception):
    """An edit would overwrite a newer object or reuse an old deletion."""


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _revision_guard(item: MapObject, expected: datetime | None):
    if expected is not None and _utc(expected) != _utc(item.updated_at):
        raise MapObjectConflict("对象已在其他页面修改，请刷新地图后重试。")
    # Check the read revision in the write itself, including on SQLite.
    return (
        MapObject.id == item.id,
        MapObject.community_version_id == item.community_version_id,
        MapObject.updated_at == item.updated_at,
    )


def current_version(community: Community) -> CommunityVersion | None:
    """返回当前可编辑的最高版本；版本关系已按版本号升序加载。"""

    return community.versions[-1] if community.versions else None


def list_map_objects(session: Session, community_version_id: str) -> list[MapObject]:
    statement = (
        select(MapObject)
        .where(MapObject.community_version_id == community_version_id)
        .order_by(MapObject.created_at.asc())
    )
    return list(session.scalars(statement))


def create_map_object(
    session: Session,
    *,
    community_version_id: str,
    object_type: MapObjectType,
    name: str,
    geometry: dict[str, float],
    properties: dict,
) -> MapObject:
    validate_map_object(object_type, geometry, properties)
    map_object = MapObject(
        community_version_id=community_version_id,
        object_type=object_type,
        name=name,
        geometry=geometry,
        properties=properties,
    )
    session.add(map_object)
    session.commit()
    session.refresh(map_object)
    return map_object


def get_map_object_or_none(session: Session, *, object_id: str, community_version_id: str) -> MapObject | None:
    statement = select(MapObject).where(
        MapObject.id == object_id,
        MapObject.community_version_id == community_version_id,
    )
    return session.scalar(statement)


def update_map_object(
    session: Session,
    map_object: MapObject,
    *,
    object_type: MapObjectType | None,
    name: str | None,
    geometry: dict[str, float] | None,
    properties: dict | None,
    expected_updated_at: datetime | None = None,
) -> MapObject:
    guard = _revision_guard(map_object, expected_updated_at)
    validate_map_object(object_type if object_type is not None else map_object.object_type,
                        geometry if geometry is not None else map_object.geometry,
                        properties if properties is not None else map_object.properties)
    fields = dict(object_type=object_type, name=name, geometry=geometry, properties=properties)
    changes = {key: value for key, value in fields.items() if value is not None and value != getattr(map_object, key)}
    if not changes:
        return map_object
    changes["updated_at"] = max(datetime.now(UTC), _utc(map_object.updated_at) + timedelta(microseconds=1))
    result = session.execute(update(MapObject).where(*guard).values(**changes).execution_options(synchronize_session=False))
    if result.rowcount != 1:
        raise MapObjectConflict("对象刚刚发生变化，请刷新地图后重试。")
    session.commit()
    session.refresh(map_object)
    return map_object


def _restore_audience(version: CommunityVersion) -> str:
    return f"map-object-restore:{version.community_id}:{version.id}"


def _record_receipt(session: Session, version: CommunityVersion, token: str, *, expires: int | None = None) -> None:
    # Only the receipt fingerprint lives in the editable version. Consuming it in
    # the same transaction stops an old undo from resurrecting a later deletion.
    snapshot = dict(version.map_snapshot)
    key = "pending_object_restores"
    now = datetime.now(UTC)
    pending = {digest: expiry for digest, expiry in snapshot.get(key, {}).items() if expiry > now.timestamp()}
    digest = sha256(token.encode()).hexdigest()
    if expires is None:
        if pending.pop(digest, None) is None:
            raise MapObjectConflict("本次删除已撤销或凭证已失效，请刷新地图。")
    else:
        pending[digest] = expires
    if pending:
        snapshot[key] = pending
    else:
        snapshot.pop(key, None)
    result = session.execute(update(CommunityVersion).where(
        CommunityVersion.id == version.id, CommunityVersion.updated_at == version.updated_at,
    ).values(map_snapshot=snapshot, updated_at=max(now, _utc(version.updated_at) + timedelta(microseconds=1)))
        .execution_options(synchronize_session=False))
    if result.rowcount != 1:
        raise MapObjectConflict("地图刚刚发生变化，请刷新后重试。")
    session.expire(version, ["map_snapshot", "updated_at"])


def delete_map_object(
    session: Session, map_object: MapObject, *, expected_updated_at: datetime | None = None,
    undo_user_id: str | None = None,
) -> str | None:
    guard = _revision_guard(map_object, expected_updated_at)
    token = None
    if undo_user_id is not None:
        settings = get_settings()
        version = map_object.community_version
        now = datetime.now(UTC)
        expires = int((now + timedelta(days=1)).timestamp())
        token = jwt.encode({
            "typ": "map-object-restore", "sub": undo_user_id, "aud": _restore_audience(version),
            "iat": now, "exp": expires, "jti": uuid4().hex,
            "item": {
                "id": map_object.id, "object_type": map_object.object_type.value, "name": map_object.name,
                "geometry": map_object.geometry, "properties": map_object.properties,
                "created_at": map_object.created_at.isoformat(),
            },
        }, settings.jwt_secret, algorithm=settings.jwt_algorithm)
        _record_receipt(session, version, token, expires=expires)
    result = session.execute(delete(MapObject).where(*guard).execution_options(synchronize_session="fetch"))
    if result.rowcount != 1:
        raise MapObjectConflict("对象刚刚发生变化，请刷新地图后重试。")
    session.commit()
    return token


def restore_map_object(session: Session, version: CommunityVersion, *, token: str, user_id: str) -> MapObject:
    settings = get_settings()
    try:
        claims = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm],
            audience=_restore_audience(version), subject=user_id,
            options={"require": ["sub", "aud", "iat", "exp", "jti", "item"]},
        )
        if claims.get("typ") != "map-object-restore":
            raise jwt.InvalidTokenError("Invalid receipt type")
    except jwt.ExpiredSignatureError as exc:
        raise MapObjectConflict("已超过 24 小时，无法撤销本次删除。") from exc
    except jwt.InvalidAudienceError as exc:
        raise MapObjectConflict("该凭证不属于当前社区版本，请刷新地图。") from exc
    except jwt.InvalidTokenError as exc:
        raise ValueError("无效的地图对象恢复凭证。") from exc
    _record_receipt(session, version, token)
    item = claims["item"]
    restored = MapObject(
        id=item["id"], community_version_id=version.id, object_type=MapObjectType(item["object_type"]),
        name=item["name"], geometry=item["geometry"], properties=item["properties"],
        created_at=datetime.fromisoformat(item["created_at"]),
    )
    # INSERT only: an existing UUID must never be overwritten by undo.
    session.add(restored)
    session.commit()
    session.refresh(restored)
    return restored
