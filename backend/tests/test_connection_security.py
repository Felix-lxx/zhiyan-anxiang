from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from starlette.websockets import WebSocketDisconnect

from app.api.routes import operations
from app.core.config import Settings
from app.models.operations import ParticipantInvitation, SecurityRateWindow
from app.services.connection_security import digest, rate_limit
from test_exercise_world import exercise


def test_mysql_startup_does_not_queue_auth_behind_drill_catchup(client, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from types import SimpleNamespace
    from app.core import database
    from app.services import command_lock

    # Keep the fixture's test database. Only change the lock policy under test.
    monkeypatch.setattr(database, 'engine', SimpleNamespace(dialect=SimpleNamespace(name='mysql')))

    def open_workspace():
        assert client.post('/api/v1/auth/refresh?optional=true').status_code == 204
        login = client.post('/api/v1/auth/login', json={'username': 'admin', 'password': 'Zhiyan@2026'})
        assert login.status_code == 200
        assert client.post('/api/v1/auth/refresh').status_code == 200

    with ThreadPoolExecutor(max_workers=1) as worker:
        with command_lock._command_lock:
            worker.submit(open_workspace).result(timeout=5)


@pytest.mark.parametrize(('dialect', 'gate'), [('sqlite', '_command_lock'), ('mysql', '_security_lock')])
def test_security_writes_stay_serialized(monkeypatch, dialect, gate):
    from types import SimpleNamespace
    from unittest.mock import MagicMock
    from app.core import database
    from app.services import command_lock

    monkeypatch.setattr(database, 'engine', SimpleNamespace(dialect=SimpleNamespace(name=dialect)))
    writer = MagicMock()
    monkeypatch.setattr(command_lock, gate, writer)
    command_lock.serialized_security(lambda: None)()
    writer.__enter__.assert_called_once()


@pytest.mark.parametrize('origin', ['http://127.0.0.1:5174', 'http://localhost:5174'])
def test_secondary_local_dev_port_can_check_health_login_and_refresh(client, origin):
    headers = {'Origin': origin}
    health = client.get('/api/v1/health', headers=headers)
    assert health.status_code == 200
    assert health.headers.get('access-control-allow-origin') == origin
    login = client.post('/api/v1/auth/login', headers=headers,
                        json={'username': 'admin', 'password': 'Zhiyan@2026'})
    assert login.status_code == 200
    assert login.headers.get('access-control-allow-origin') == origin
    assert client.post('/api/v1/auth/refresh', headers=headers).status_code == 200
    for denied in ('http://127.0.0.1:5999', 'http://127.0.0.1.evil.example:5174',
                   'http://evil.example:5174', 'http://192.168.1.2:5174'):
        response = client.post('/api/v1/auth/login', headers={'Origin': denied},
                               json={'username': 'admin', 'password': 'Zhiyan@2026'})
        assert response.status_code == 403
        assert 'access-control-allow-origin' not in response.headers


def test_production_rejects_defaults_and_permissive_origins():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", jwt_secret="x"*40,
            bootstrap_admin_password="Unique-Secure-Initial-Password", cors_origins="*")
    settings = Settings(_env_file=None, app_env="production", jwt_secret="private-random-key-for-config-check-123456789",
        bootstrap_admin_password="Unique-Secure-Initial-Password", cors_origins="https://training.example.org")
    assert settings.cors_origin_list == ["https://training.example.org"]


def test_event_target_typo_is_rejected_instead_of_sealing_another_road():
    from app.schemas.operations import EventInject
    with pytest.raises(ValidationError):
        EventInject(event_type='channel_blocked', edge_id='wrong-field', x=50, y=50, target='道路')


def test_invitation_hash_ticket_reuse_revocation_and_participant_logout(exercise):
    client, headers, demo, root, public, code, *_ = exercise
    assert len(code) == 32
    assert client.get(public, params={"code": demo["drill_id"].replace("-", "")[-6:]}).status_code == 404
    assert client.get('/api/v1/participant/resolve', params={"code": code.lower()}).json()["drill_id"] == demo["drill_id"]
    with operations.SessionLocal() as session:
        stored = session.scalar(select(ParticipantInvitation))
        assert stored.code_hash != code and len(stored.code_hash) == 64
    member = client.post(public+'/join', params={"code":code}, json={"role":"物业/网格员", "display_name":"测试值守"}).json()
    leave = client.post(public+'/leave', params={"code":code}, json={"participant_token":member["token"]})
    assert leave.status_code == 200
    assert client.post(public+'/heartbeat', params={"code":code}, json={"participant_token":member["token"]}).status_code == 403
    ticket = client.post(public+'/socket-ticket', json={"code":code}).json()["ticket"]
    url = f"/api/v1/ws/drills/{demo['drill_id']}?ticket={ticket}&protocol=3"
    with client.websocket_connect(url) as socket:
        assert socket.receive_json()["type"] == "drill.snapshot"
        assert client.delete(root+'/participant-invite', headers=headers).status_code == 204
        with pytest.raises(WebSocketDisconnect):
            socket.receive_json()
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(url): pass
    assert client.get(public, params={"code":code}).status_code == 404
    assert client.post(public+'/socket-ticket', json={"code":code}).status_code == 404
    replacement = client.post(root+'/participant-invite', headers=headers).json()["code"]
    assert replacement != code
    assert client.get(public, params={"code":replacement}).status_code == 200
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/api/v1/ws/drills/{demo['drill_id']}?token={headers['Authorization'][7:]}"): pass


def test_expired_invite_and_atomic_admission_limit(exercise):
    client, headers, _, root, public, code, *_ = exercise
    with operations.SessionLocal() as session:
        invite = session.scalar(select(ParticipantInvitation))
        invite.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
    assert client.get(public, params={"code":code}).status_code == 404
    with operations.SessionLocal() as session:
        rate_limit(session, "test", "client", limit=2)
        session.commit()
        rate_limit(session, "test", "client", limit=2)
        session.commit()
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as error:
            rate_limit(session, "test", "client", limit=2)
        assert error.value.status_code == 429
    ticket = client.post(root+'/socket-ticket', headers=headers).json()["ticket"]
    with client.websocket_connect(f"/api/v1/ws/drills/{root.rsplit('/',1)[-1]}?ticket={ticket}&protocol=3") as socket:
        assert socket.receive_json()["type"] == "drill.snapshot"
        client.post('/api/v1/auth/logout', headers=headers)
        with pytest.raises(WebSocketDisconnect): socket.receive_json()


def test_rate_window_creation_is_idempotent_in_one_transaction(exercise):
    """Same-key initialization must not defer a unique-key failure to commit."""
    _, _, _, _, _, _, *_ = exercise
    window = int(datetime.now(UTC).timestamp()) // 60
    key = digest(f"socket-ticket:same-director:{window}")
    with operations.SessionLocal() as session:
        rate_limit(session, "socket-ticket", "same-director", limit=3)
        rate_limit(session, "socket-ticket", "same-director", limit=3)
        session.commit()
        row = session.get(SecurityRateWindow, key)
        assert row is not None and row.count == 2


def test_staff_responsibility_is_exclusive_and_logged(exercise):
    client, headers, _, root, public, code, *_ = exercise
    member = client.post(public+'/join', params={"code":code}, json={"role":"物业/网格员", "display_name":"物业甲"}).json()
    result = client.post(root+'/staff/escort-1/binding', headers=headers, json={"participant_id":member["participant_id"]})
    assert result.status_code == 200, result.text
    staff = result.json()["simulation"]["environment"]["response_staff"]
    assert staff[0]["responsible"] == "物业甲"
    assert result.json()["events"][0]["event_type"] == "staff.bound"
    assert client.post(root+'/staff/escort-2/binding', headers=headers, json={"participant_id":member["participant_id"]}).status_code == 409
    assert client.post(root+'/staff/escort-1/binding', headers=headers, json={"participant_id":None}).status_code == 200
