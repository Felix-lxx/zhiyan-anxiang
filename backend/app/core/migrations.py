"""Small idempotent migration runner for the current deployable monolith."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import inspect, text, select, update
from sqlalchemy.engine import Engine


def run_schema_migrations(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "version VARCHAR(64) PRIMARY KEY, applied_at TIMESTAMP NOT NULL)"
        ))
        applied = {row[0] for row in connection.execute(text("SELECT version FROM schema_migrations"))}
        if '20261213_knowledge_index' not in applied and inspect(connection).has_table('knowledge_chunks'):
            columns = {c['name'] for c in inspect(connection).get_columns('knowledge_chunks')}
            if 'token_count' not in columns:
                connection.execute(text('ALTER TABLE knowledge_chunks ADD COLUMN token_count INTEGER'))
            if connection.dialect.name == 'postgresql':
                # Some original builtin IDs exceed the UUID width.
                connection.execute(text('ALTER TABLE knowledge_documents ALTER COLUMN id TYPE VARCHAR(64)'))
                connection.execute(text('ALTER TABLE knowledge_versions ALTER COLUMN document_id TYPE VARCHAR(64)'))
            connection.execute(text('INSERT INTO schema_migrations(version, applied_at) VALUES (:version, :applied_at)'),
                {'version': '20261213_knowledge_index', 'applied_at': datetime.now(UTC).isoformat()})
        if '20261113_task_kind' not in applied and inspect(connection).has_table('decision_tasks'):
            columns = {c['name'] for c in inspect(connection).get_columns('decision_tasks')}
            if 'kind' not in columns:
                connection.execute(text('ALTER TABLE decision_tasks ADD COLUMN kind VARCHAR(32)'))
            connection.execute(text('INSERT INTO schema_migrations(version, applied_at) VALUES (:version, :applied_at)'),
                {'version': '20261113_task_kind', 'applied_at': datetime.now(UTC).isoformat()})
        if '20261110_refresh_retry' not in applied and inspect(connection).has_table('auth_sessions'):
            columns = {c['name'] for c in inspect(connection).get_columns('auth_sessions')}
            if 'previous_refresh_hash' not in columns:
                connection.execute(text('ALTER TABLE auth_sessions ADD COLUMN previous_refresh_hash VARCHAR(64)'))
            if 'previous_refresh_until' not in columns:
                kind = 'TIMESTAMP WITH TIME ZONE' if connection.dialect.name == 'postgresql' else 'TIMESTAMP'
                connection.execute(text('ALTER TABLE auth_sessions ADD COLUMN previous_refresh_until ' + kind))
            connection.execute(text('INSERT INTO schema_migrations(version, applied_at) VALUES (:version, :applied_at)'),
                {'version': '20261110_refresh_retry', 'applied_at': datetime.now(UTC).isoformat()})
        if '20261102_knowledge_validity' not in applied and inspect(connection).has_table('knowledge_versions'):
            columns = {c['name'] for c in inspect(connection).get_columns('knowledge_versions')}
            if 'valid_until' not in columns:
                kind = 'TIMESTAMP WITH TIME ZONE' if connection.dialect.name == 'postgresql' else 'TIMESTAMP'
                connection.execute(text('ALTER TABLE knowledge_versions ADD COLUMN valid_until ' + kind))
            connection.execute(text('INSERT INTO schema_migrations(version, applied_at) VALUES (:version, :applied_at)'),
                {'version': '20261102_knowledge_validity', 'applied_at': datetime.now(UTC).isoformat()})
        if '20261102_knowledge_published_version' not in applied and inspect(connection).has_table('knowledge_versions'):
            from app.models.knowledge import KnowledgeVersion
            for index in KnowledgeVersion.__table__.indexes:
                if index.name == 'uq_knowledge_published_document':
                    index.create(bind=connection, checkfirst=True)
            connection.execute(text('INSERT INTO schema_migrations(version, applied_at) VALUES (:version, :applied_at)'),
                {'version': '20261102_knowledge_published_version', 'applied_at': datetime.now(UTC).isoformat()})
        if '20261030_01_demo_kitchen_floor' not in applied:
            inspector = inspect(connection)
            if all(inspector.has_table(name) for name in ('communities', 'community_versions', 'map_objects')):
                from app.models.domain import Community, CommunityVersion, MapObject, MapObjectType
                from app.services.demo_community import DEMO_COMMUNITY_NAME, DEMO_KITCHEN_PROPERTIES
                houses = connection.execute(select(MapObject.id, MapObject.properties).join(
                    CommunityVersion, MapObject.community_version_id == CommunityVersion.id
                ).join(Community, CommunityVersion.community_id == Community.id).where(
                    Community.name == DEMO_COMMUNITY_NAME, MapObject.object_type == MapObjectType.BUILDING,
                    MapObject.name == '1 号楼'))
                for house_id, properties in houses:
                    if not ({'width', 'depth'} & properties.keys()):
                        connection.execute(update(MapObject).where(MapObject.id == house_id).values(
                            properties={**properties, **DEMO_KITCHEN_PROPERTIES}))
                connection.execute(text('INSERT INTO schema_migrations(version, applied_at) VALUES (:version, :applied_at)'),
                    {'version': '20261030_01_demo_kitchen_floor', 'applied_at': datetime.now(UTC).isoformat()})
        if "20261002_01_user_credentials" not in applied:
            inspector = inspect(connection)
            columns = {column["name"] for column in inspector.get_columns("users")} if inspector.has_table("users") else set()
            if "password_hash" not in columns:
                connection.execute(text("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255)"))
            if "is_active" not in columns:
                connection.execute(text("ALTER TABLE users ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE"))
            connection.execute(
                text("INSERT INTO schema_migrations(version, applied_at) VALUES (:version, :applied_at)"),
                {"version": "20261002_01_user_credentials", "applied_at": datetime.now(UTC).isoformat()},
            )
        if "20261018_01_runtime_lookup_indexes" not in applied:
            from app.models.operations import DrillEvent, DrillStateSnapshot
            inspector = inspect(connection)
            # A migration may be invoked by an upgrade probe against a legacy,
            # intentionally partial database.  Never create an index before its
            # owning table exists, and leave this version pending so normal
            # application startup can apply it after ``create_all``.
            all_tables_present = True
            for table in (DrillEvent.__table__, DrillStateSnapshot.__table__):
                if not inspector.has_table(table.name):
                    all_tables_present = False
                    continue
                for index in table.indexes:
                    if index.name in {"ix_drill_events_session_sequence", "ix_drill_snapshots_session_time"}:
                        index.create(bind=connection, checkfirst=True)
            if all_tables_present:
                connection.execute(text("INSERT INTO schema_migrations(version, applied_at) VALUES (:version, :applied_at)"),
                    {"version":"20261018_01_runtime_lookup_indexes", "applied_at":datetime.now(UTC).isoformat()})
