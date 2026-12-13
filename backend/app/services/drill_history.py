"""Bounded, read-only cross-scene history. Never advances the simulation."""
from datetime import UTC, datetime
from sqlalchemy import case, func, or_, select
from app.models.domain import Scene
from app.models.operations import DrillEvent, DrillScore, DrillSession


def elapsed_at(drill, now):
    elapsed = drill.elapsed_seconds
    if drill.status == 'running' and drill.started_at:
        started = drill.started_at.replace(tzinfo=UTC) if drill.started_at.tzinfo is None else drill.started_at
        elapsed += max(0, int((now - started).total_seconds() * drill.time_scale))
    return max(0, elapsed)


def history_page(session, community_id, *, page=1, page_size=20, search='',
                 status='all', scene_id=None, start=None, end=None, sort='newest', include_test=True):
    scope = Scene.community_id == community_id
    if not include_test:
        from app.services.presentation import fixture_name
        scope = scope & ~fixture_name(Scene.name) & ~fixture_name(DrillSession.name)
        scope = scope & ~((DrillSession.name.startswith('另一种选择')) & (DrillSession.elapsed_seconds == 0) & (DrillSession.status != 'running'))
    filters = [scope]
    if search.strip():
        filters.append(or_(DrillSession.name.icontains(search.strip(), autoescape=True),
                           Scene.name.icontains(search.strip(), autoescape=True)))
    if status != 'all':
        filters.append(DrillSession.status == status)
    if scene_id:
        filters.append(Scene.id == scene_id)
    if start:
        filters.append(DrillSession.created_at >= start)
    if end:
        filters.append(DrillSession.created_at <= end)
    count = select(func.count()).select_from(DrillSession).join(Scene, Scene.id == DrillSession.scene_id)
    total = session.scalar(count.where(scope))
    matched = session.scalar(count.where(*filters))
    page = min(page, max(1, (matched + page_size - 1) // page_size))
    # Extract a single scalar from the frozen creation event, not all residents or events.
    population = select(DrillEvent.payload['world']['parameters']['resident_count'].as_integer()).where(
        DrillEvent.drill_session_id == DrillSession.id, DrillEvent.event_type == 'drill.created'
    ).order_by(DrillEvent.sequence).limit(1).correlate(DrillSession).scalar_subquery()
    source_type = select(DrillEvent.payload['world']['parameters']['fire_source_type'].as_string()).where(
        DrillEvent.drill_session_id == DrillSession.id, DrillEvent.event_type == 'drill.created'
    ).order_by(DrillEvent.sequence).limit(1).correlate(DrillSession).scalar_subquery()
    query = select(DrillSession, Scene.name, DrillScore, population, source_type).join(
        Scene, Scene.id == DrillSession.scene_id).outerjoin(DrillScore, DrillScore.drill_session_id == DrillSession.id)
    order = [DrillSession.created_at.desc(), DrillSession.id.desc()]
    if sort == 'oldest':
        order = [DrillSession.created_at.asc(), DrillSession.id.asc()]
    elif sort == 'score':
        order.insert(0, func.coalesce(DrillScore.total_score, -1).desc())
    now = datetime.now(UTC)

    def serialize(row):
        drill, scene_name, score, residents, fire_source_type = row
        from app.services.presentation import drill_label
        created = drill.created_at.replace(tzinfo=UTC) if drill.created_at.tzinfo is None else drill.created_at
        return dict(id=drill.id, sceneId=drill.scene_id, sceneName=scene_name, name=drill_label(drill.name, {'parameters': {'fire_source_type': fire_source_type}}),
                    status=drill.status, created_at=created.isoformat(), elapsed_seconds=elapsed_at(drill, now),
                    resident_count=max(1, min(1000, residents)) if residents is not None else None,
                    score=None if score is None else dict(total_score=score.total_score,
                        details=[], recommendations=score.recommendations))

    rows = session.execute(query.where(*filters).order_by(*order).offset((page-1)*page_size).limit(page_size))
    unfinished = session.execute(query.where(scope, DrillSession.status.in_(['ready', 'running', 'paused']))
        .order_by(case((DrillSession.status.in_(['running', 'paused']), 0), else_=1),
                  DrillSession.created_at.desc(), DrillSession.id.desc()).limit(1)).first()
    review = session.execute(query.where(scope, DrillSession.status == 'ended')
        .order_by(DrillSession.created_at.desc(), DrillSession.id.desc()).limit(1)).first()
    return dict(items=[serialize(row) for row in rows], total=total, matched=matched,
                page=page, page_size=page_size, latest_unfinished=serialize(unfinished) if unfinished else None,
                latest_review=serialize(review) if review else None)
