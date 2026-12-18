from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
import os
from threading import Barrier
from uuid import uuid4

from fastapi import HTTPException
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.core.database import SessionLocal, engine, initialize_schema
from app.models.knowledge import KnowledgeDocument, KnowledgeVersion
from app.services.connection_security import rate_limit


pytestmark = pytest.mark.skipif(os.getenv('RUN_MYSQL_QA') != '1', reason='requires an isolated MySQL database')


@pytest.fixture(scope='module', autouse=True)
def schema():
    assert engine.dialect.name == 'mysql' and 'qa' in engine.url.database
    assert initialize_schema() and initialize_schema()


def test_mysql_knowledge_can_keep_multiple_drafts_but_only_one_publication():
    stamp = datetime(2026, 12, 17, 13, 14, 15, 901234, tzinfo=UTC)
    with SessionLocal() as session:
        doc = KnowledgeDocument(title='演练资料版本核对', category='platform_guide', created_at=stamp)
        session.add(doc)
        session.flush()
        session.expire(doc, ['created_at'])
        assert doc.created_at == stamp
        assert session.scalar(text('SELECT @@session.time_zone')) == '+00:00'
        assert session.scalar(text('SELECT @@transaction_isolation')) == 'READ-COMMITTED'
        for number, state in enumerate(('archived', 'draft', 'draft', 'published'), start=1):
            session.add(KnowledgeVersion(document_id=doc.id, number=number, status=state, content_hash='0' * 64))
        session.flush()
        with pytest.raises(IntegrityError), session.begin_nested():
            session.add(KnowledgeVersion(document_id=doc.id, number=5, status='published', content_hash='0' * 64))
            session.flush()
        assert session.scalar(select(func.count()).select_from(KnowledgeVersion).where(KnowledgeVersion.document_id == doc.id)) == 4
        session.rollback()


def test_mysql_admission_is_atomic_across_connections():
    subject = uuid4().hex
    barrier = Barrier(6)

    def admission(_):
        with SessionLocal() as session:
            barrier.wait(timeout=10)
            try:
                rate_limit(session, 'mysql-qa', subject, limit=3, seconds=1800)
            except HTTPException as error:
                session.rollback()
                return error.status_code
            session.commit()
            return 200

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(admission, range(6)))
    assert sorted(results) == [200, 200, 200, 429, 429, 429]
