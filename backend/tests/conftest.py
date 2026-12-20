from collections.abc import Generator
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings

# A developer's .env can point at a live database and enable a local LLM.
# Apply the same explicit environment as CI before the application's first import.
Settings.model_config['env_file'] = None
if os.getenv('RUN_MYSQL_QA') != '1':
    os.environ.setdefault('DATABASE_URL', 'sqlite+pysqlite:///:memory:')
os.environ.update(ASSISTANT_PROVIDER='offline', DECISION_INTENT_URL='', KNOWLEDGE_EMBEDDING_URL='',
                  SPEECH_PROVIDER='disabled', TTS_PROVIDER='disabled')

from app.core.database import Base, get_db
from app.main import app
import app.models.domain as domain_models  # noqa: F401


@pytest.fixture
def client(monkeypatch) -> Generator[TestClient, None, None]:
    test_engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    monkeypatch.setattr("app.api.routes.operations.SessionLocal", TestSessionLocal)
    # Admission middleware owns its own transaction; keep it in the same
    # isolated database rather than the developer's configured runtime store.
    monkeypatch.setattr("app.main.SessionLocal", TestSessionLocal)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db() -> Generator[Session, None, None]:
        session = TestSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
