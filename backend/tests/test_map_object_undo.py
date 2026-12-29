from contextlib import contextmanager
from datetime import UTC, datetime, timedelta, timezone

import pytest

from app.api.routes.auth import AuthenticatedIdentity, get_current_identity
from app.core.config import get_settings
from app.core.database import get_db
from app.models.domain import CommunityVersion, MapObject, MapObjectType
from app.services.map_objects import MapObjectConflict, delete_map_object, update_map_object


@pytest.fixture
def project(client):
    cfg = get_settings()
    login = client.post("/api/v1/auth/login", json={
        "username": cfg.bootstrap_admin_username, "password": cfg.bootstrap_admin_password,
    })
    client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
    demo = client.post("/api/v1/communities/demo", json={}).json()
    base = f"/api/v1/communities/{demo['id']}/map-objects"
    building = next(item for item in client.get(base).json() if item["object_type"] == "building")
    return base, building


def test_restore_original_building_and_exercise_references(client, project):
    base, building = project
    path = base + "/" + building["id"]
    exercise_map = base.removesuffix("/map-objects") + "/exercise-map"
    before = client.get(exercise_map).json()
    original = next(item for item in before["objects"] if item["id"] == building["id"])
    assert original["rooms"]
    deleted = client.delete(path, params={"undo": True, "expected_updated_at": building["updated_at"]})
    assert deleted.status_code == 200
    assert set(deleted.json()) == {"restore_token"}
    assert all(obj["id"] != building["id"] for obj in client.get(base).json())
    restored = client.post(base + "/restore", json=deleted.json())
    assert restored.status_code == 200, restored.text
    assert restored.json() == {**building, "updated_at": restored.json()["updated_at"]}
    assert restored.json()["updated_at"] != building["updated_at"]
    after = client.get(exercise_map).json()
    assert next(item for item in after["objects"] if item["id"] == building["id"]) == original
    assert after["edges"] == before["edges"]
    assert client.post(base + "/restore", json=deleted.json()).status_code == 409
    assert client.delete(path, params={"expected_updated_at": building["updated_at"]}).status_code == 409
    # A previous receipt cannot bring back a version removed in a later edit.
    assert client.delete(path).status_code == 204
    assert client.post(base + "/restore", json=deleted.json()).status_code == 409
    assert all(obj["id"] != building["id"] for obj in client.get(base).json())


def test_patch_and_delete_reject_another_tabs_revision(client, project):
    base, building = project
    path = base + "/" + building["id"]
    revision = datetime.fromisoformat(building["updated_at"]).replace(tzinfo=UTC)
    expected = {"expected_updated_at": revision.astimezone(timezone(timedelta(hours=8))).isoformat()}
    changed = client.patch(path, params=expected, json={"geometry": {"x": 48.5, "y": 60}})
    assert changed.status_code == 200, changed.text
    assert client.patch(path, params=expected, json={"name": "过时名称"}).status_code == 409
    assert client.delete(path, params={**expected, "undo": True}).status_code == 409
    assert changed.json() in client.get(base).json()
    assert client.delete(path, params={"expected_updated_at": changed.json()["updated_at"]}).status_code == 204


def test_independent_undo_receipts_preserve_version_metadata(client, project):
    base, building = project
    hydrant = next(item for item in client.get(base).json() if item["object_type"] == "fire_hydrant")
    db = contextmanager(client.app.dependency_overrides[get_db])
    with db() as session:
        original = session.get(CommunityVersion, building["community_version_id"]).map_snapshot
    receipts = [client.delete(base + "/" + item["id"], params={"undo": True}).json()
                for item in (building, hydrant)]
    for item, receipt in zip((building, hydrant), receipts, strict=True):
        restored = client.post(base + "/restore", json=receipt)
        assert restored.status_code == 200
        assert restored.json()["id"] == item["id"]
    with db() as session:
        assert session.get(CommunityVersion, building["community_version_id"]).map_snapshot == original


@pytest.mark.parametrize("remove", [False, True])
def test_revision_checked_again_at_write_time(client, project, remove):
    base, building = project
    db = contextmanager(client.app.dependency_overrides[get_db])
    with db() as session:
        stale = session.get(MapObject, building["id"])
        snapshot = stale.community_version.map_snapshot
        # A second request commits after this one has loaded the object.
        newer = client.patch(base + "/" + building["id"], json={"name": "其他页面的新名称"})
        assert newer.status_code == 200
        with pytest.raises(MapObjectConflict):
            if remove:
                delete_map_object(session, stale, undo_user_id="test")
            else:
                update_map_object(session, stale, name="过时名称", object_type=None, geometry=None, properties=None)
        session.rollback()
        assert stale.name == newer.json()["name"]
        assert stale.community_version.map_snapshot == snapshot


def test_private_workshop_objects_and_undo_are_scoped_to_one_save(client, project):
    base, building = project
    slots = base.removesuffix("/map-objects") + "/workshop-slots"
    first = client.post(slots, json={"name": "北侧演练", "blank": True})
    second = client.post(slots, json={"name": "南侧演练", "blank": True})
    assert first.status_code == second.status_code == 201
    north, south = ({"scene_id": r.json()["id"]} for r in (first, second))
    assert client.get(base, params=north).json() == []
    payload = {"name": "练习楼栋", "object_type": "building", "geometry": {"x": 60, "y": 25}}
    created = client.post(base, params=north, json=payload)
    assert created.status_code == 201
    assert created.json()["community_version_id"] == first.json()["versions"][-1]["community_version_id"]
    path = base + "/" + created.json()["id"]
    assert client.patch(path, params=south, json={"name": "越界编辑"}).status_code == 404
    assert client.delete(path).status_code == 404
    edited = client.patch(path, params=north, json={"name": "修改后楼栋"})
    assert edited.status_code == 200
    deleted = client.delete(path, params={**north, "undo": True, "expected_updated_at": edited.json()["updated_at"]})
    assert deleted.status_code == 200
    assert client.get(base, params=north).json() == []
    assert client.post(base + "/restore", json=deleted.json()).status_code == 409
    assert client.post(base + "/restore", params=south, json=deleted.json()).status_code == 409
    restored = client.post(base + "/restore", params=north, json=deleted.json())
    assert restored.status_code == 200, restored.text
    assert restored.json()["name"] == "修改后楼栋"
    assert client.get(base, params=north).json() == [restored.json()]
    assert client.get(base, params=south).json() == []
    assert building in client.get(base).json()
    assert client.get(base, params={"scene_id": "missing"}).status_code == 409


def test_restore_receipt_rejects_forgery_wrong_project_or_owner(client, project):
    base, building = project
    receipt = client.delete(base + "/" + building["id"], params={"undo": True}).json()
    other = client.post("/api/v1/communities", json={"name": "另一社区"}).json()
    other_url = f"/api/v1/communities/{other['id']}/map-objects/restore"
    assert client.post(other_url, json=receipt).status_code == 409
    url = base + "/restore"
    assert client.post(url, json={**receipt, "id": building["id"]}).status_code == 422
    assert client.post(url, json={"restore_token": "invalid"}).status_code == 422
    assert client.post(url, json={"restore_token": client.headers["Authorization"].split()[1]}).is_error
    # The deletion receipt cannot be used as an access token.
    assert client.get(base, headers={"Authorization": "Bearer " + receipt["restore_token"]}).status_code == 401
    client.app.dependency_overrides[get_current_identity] = lambda: AuthenticatedIdentity(
        "other", "系统管理员", ("system_admin",), "other-id")
    try:
        assert client.post(url, json=receipt).status_code == 404
    finally:
        del client.app.dependency_overrides[get_current_identity]
    assert client.post(url, json=receipt).status_code == 200


def test_restore_does_not_overwrite_existing_id_or_new_version(client, project):
    base, building = project
    receipt = client.delete(base + "/" + building["id"], params={"undo": True}).json()
    # All direct writes use the same in-memory fixture as the request handlers.
    db = contextmanager(client.app.dependency_overrides[get_db])
    with db() as session:
        session.add(MapObject(id=building["id"], community_version_id=building["community_version_id"],
                              object_type=MapObjectType.FIRE_HYDRANT, name="新消火栓", geometry={"x": 20, "y": 51}))
        session.commit()
    assert client.post(base + "/restore", json=receipt).status_code == 409
    assert next(obj for obj in client.get(base).json() if obj["id"] == building["id"])["name"] == "新消火栓"
    with db() as session:
        version = session.get(CommunityVersion, building["community_version_id"])
        session.add(CommunityVersion(community_id=version.community_id, version_number=2, name="新地图"))
        session.commit()
    assert client.post(base + "/restore", json=receipt).status_code == 409
    assert client.get(base).json() == []


def test_receipt_expires(client, project, monkeypatch):
    base, building = project
    receipt = client.delete(base + "/" + building["id"], params={"undo": True}).json()

    class Tomorrow(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.now(tz) + timedelta(hours=25)

    monkeypatch.setattr("app.services.map_objects.datetime", Tomorrow)
    assert client.post(base + "/restore", json=receipt).status_code == 409
    assert all(obj["id"] != building["id"] for obj in client.get(base).json())
