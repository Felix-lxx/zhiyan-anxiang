"""Durable model jobs. Only one worker may publish a revision.

The command transaction only queues work. Neither simulation nor an external
request is performed while holding its lock or a database connection.
"""
import asyncio
from datetime import UTC, datetime, timedelta
import logging
import re
from uuid import uuid4

from sqlalchemy import func, select, update

from app.core.config import get_settings
from app.models.domain import Community, Scene, User
from app.models.operations import DrillEvent, DrillSession, ProfessionalReview as Job
from app.services import review_lab, review_model
from app.services.history_report import read_history_report
from app.services.review_facts import facts_for, local_trace
from app.services.scene_assistant import provider_status

log = logging.getLogger(__name__)
ACTIVE = ('pending', 'running')


def _model_name(value):
    return value if isinstance(value, str) and re.fullmatch(r'[\w./:+-]{1,128}', value) else None


def configured():
    return 'deep' in provider_status(get_settings())['models']


def view(job=None, *, sequence=None):
    enabled = configured()
    if not job or (sequence is not None and job.source_sequence != sequence):
        return {'status': 'idle' if enabled else 'unconfigured', 'revision': 0, 'enabled': enabled}
    return {'status': job.status, 'revision': job.revision, 'enabled': enabled, 'model': job.model,
            'source_sequence': job.source_sequence, 'basis_sha256': job.basis_sha256,
            'finished_at': job.finished_at.isoformat() if job.finished_at else None,
            **(job.payload or {})}


def latest(session, drill_id, *, lock=False):
    query = select(Job).where(Job.drill_session_id == drill_id).order_by(Job.revision.desc()).limit(1)
    return session.scalar(query.with_for_update() if lock else query)


def attach_reviews(session, runs):
    ids = [k for k, run in runs.items() if run.status == 'ended']
    if not ids:
        return
    newest = select(Job.drill_session_id.label('key'), func.max(Job.revision).label('revision')).where(
        Job.drill_session_id.in_(ids)).group_by(Job.drill_session_id).subquery()
    records = session.scalars(select(Job).join(newest, (Job.drill_session_id == newest.c.key)
                                               & (Job.revision == newest.c.revision)))
    by_id = {item.drill_session_id: item for item in records}
    for key in ids:
        runs[key].analysis = view(by_id.get(key), sequence=runs[key].event_sequence)


def enqueue_review(session, drill, *, sequence=None):
    if not configured():
        return view()
    session.execute(select(DrillSession.id).where(DrillSession.id == drill.id).with_for_update())
    previous = latest(session, drill.id, lock=True)
    if previous and previous.status in ACTIVE:
        return view(previous)
    if sequence is None:
        sequence = session.scalar(select(func.max(DrillEvent.sequence)).where(DrillEvent.drill_session_id == drill.id))
    job = Job(drill_session_id=drill.id, source_sequence=sequence or 0, revision=previous.revision + 1 if previous else 1,
              status='pending', model=_model_name(get_settings().assistant_model_for('deep')))
    session.add(job)
    session.flush()
    return view(job)


def _claim(session):
    now = datetime.now(UTC)
    stale = now - timedelta(seconds=max(600, 6 * get_settings().assistant_timeout_seconds))
    available = (Job.status == 'pending') | ((Job.status == 'running') & (Job.started_at < stale))
    key = session.scalar(select(Job.id).where(available).order_by(Job.created_at, Job.id)
                         .limit(1).with_for_update(skip_locked=True))
    if not key:
        return None
    lease = str(uuid4())
    result = session.execute(update(Job).where(Job.id == key, available).values(
        status='running', lease_id=lease, started_at=now))
    if result.rowcount == 1:
        return key, lease


def _read(session, key):
    from app.services.agent_workflow import events_for
    from app.services.exercise_world import frozen_world

    job = session.get(Job, key)
    if job is None:
        return None
    drill = session.get(DrillSession, job.drill_session_id)
    if drill is None or drill.status != 'ended':
        return None
    scene = session.get(Scene, drill.scene_id)
    owner = session.get(User, session.get(Community, scene.community_id).owner_id)
    report = read_history_report(session, scene.community_id, owner.username, [drill.id], include_analysis=False)
    if not report or report.runs[0].event_sequence != job.source_sequence:
        return None
    return report, frozen_world(session, drill), events_for(session, drill)


def process_one():
    from app.api.routes.operations import SessionLocal

    with SessionLocal.begin() as session:
        claim = _claim(session)
    if not claim:
        return False
    key, lease = claim
    values, payload = {'status': 'failed'}, {}
    try:
        with SessionLocal() as session:
            snapshot = _read(session, key)
        if not snapshot:
            raise ValueError('Missing or changed evidence')
        report, world, events = snapshot
        values['basis_sha256'] = report.fingerprint()
        run = report.runs[0]
        try:
            study = review_lab.compare(world, events, run)
        except Exception as exc:
            # Older maps may lack a reproducible baseline. Observations remain usable.
            log.warning('Review comparison unavailable (%s)', type(exc).__name__)
            study = []
        facts = facts_for(run, study)
        payload.update(facts=facts, study=study, trace=local_trace(run, facts))
        if configured():
            review, upstream = review_model.infer(get_settings(), facts)
            payload['review'] = review_model.checked_review(review, facts)
            values.update(status='ready', model=_model_name(upstream) or _model_name(
                get_settings().assistant_model_for('deep')))
        else:
            values['status'] = 'unconfigured'
    except Exception as exc:
        # Do not persist provider bodies, prompts, private URLs or stack traces.
        payload['failure'] = 'verification' if isinstance(exc, review_model.InvalidReview) else 'generation'
        log.warning('Professional review unavailable (%s)', type(exc).__name__)
    with SessionLocal.begin() as session:
        session.execute(update(Job).where(Job.id == key, Job.status == 'running', Job.lease_id == lease)
                        .values(**values, payload=payload, lease_id=None, finished_at=datetime.now(UTC)))
    return True


async def serve():
    while True:
        try:
            if await asyncio.to_thread(process_one):
                continue
        except Exception as exc:
            log.warning('Review worker unavailable (%s)', type(exc).__name__)
        await asyncio.sleep(1.5)
