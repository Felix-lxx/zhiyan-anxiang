"""Bounded, read-only cross-scene history. Never advances the simulation."""
from datetime import UTC, datetime
from sqlalchemy import and_, case, func, or_, select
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
        from app.services.presentation import training_record
        scope = scope & training_record(Scene, DrillSession)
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
    # Keep large JSON columns outside the sort used by MySQL for paging.
    query = select(
        DrillSession.id, DrillSession.scene_id, DrillSession.name, DrillSession.status,
        DrillSession.created_at, DrillSession.started_at, DrillSession.elapsed_seconds, DrillSession.time_scale,
        Scene.name.label('scene_name'), DrillScore.total_score,
    ).join(Scene, Scene.id == DrillSession.scene_id).outerjoin(
        DrillScore, DrillScore.drill_session_id == DrillSession.id)
    order = [DrillSession.created_at.desc(), DrillSession.id.desc()]
    if sort == 'oldest':
        order = [DrillSession.created_at.asc(), DrillSession.id.asc()]
    elif sort == 'score':
        order.insert(0, func.coalesce(DrillScore.total_score, -1).desc())
    now = datetime.now(UTC)

    rows = session.execute(query.where(*filters).order_by(*order).offset((page-1)*page_size).limit(page_size)).all()
    unfinished = session.execute(query.where(scope, DrillSession.status.in_(['ready', 'running', 'paused']))
        .order_by(case((DrillSession.status.in_(['running', 'paused']), 0), else_=1),
                  DrillSession.created_at.desc(), DrillSession.id.desc()).limit(1)).first()
    review = session.execute(query.where(scope, DrillSession.status == 'ended')
        .order_by(DrillSession.created_at.desc(), DrillSession.id.desc()).limit(1)).first()
    all_rows = [row for row in [*rows, unfinished, review] if row is not None]
    scored_ids = {row.id for row in all_rows if row.total_score is not None}
    recommendations = dict(session.execute(select(DrillScore.drill_session_id, DrillScore.recommendations)
        .where(DrillScore.drill_session_id.in_(scored_ids))).all()) if scored_ids else {}
    creation = {}
    if all_rows:
        first = select(
            DrillEvent.drill_session_id.label('drill_id'), func.min(DrillEvent.sequence).label('sequence'),
        ).where(DrillEvent.drill_session_id.in_({row.id for row in all_rows}),
                DrillEvent.event_type == 'drill.created').group_by(DrillEvent.drill_session_id).subquery()
        params = DrillEvent.payload['world']['parameters']
        # In custom layouts resident_count excludes the separately placed elders.
        # Count the frozen roster in SQL, including an intentionally empty drill.
        # Old records without a roster still have their configured headcount.
        length = func.json_array_length if session.get_bind().dialect.name == 'sqlite' else func.json_length
        population = func.coalesce(length(DrillEvent.payload, '$.world.residents'), params['resident_count'].as_integer())
        evidence = select(
            first.c.drill_id, population, params['fire_source_type'].as_string(),
        ).join(DrillEvent, and_(DrillEvent.drill_session_id == first.c.drill_id,
                               DrillEvent.sequence == first.c.sequence))
        creation = {drill_id: (population, source) for drill_id, population, source in session.execute(evidence)}

    def serialize(drill):
        from app.services.presentation import drill_label
        population, source_type = creation.get(drill.id, (None, None))
        created = drill.created_at.replace(tzinfo=UTC) if drill.created_at.tzinfo is None else drill.created_at
        return dict(id=drill.id, sceneId=drill.scene_id, sceneName=drill.scene_name,
                    name=drill_label(drill.name, {'parameters': {'fire_source_type': source_type}}),
                    status=drill.status, created_at=created.isoformat(), elapsed_seconds=elapsed_at(drill, now),
                    resident_count=max(0, min(1000, population)) if population is not None else None,
                    score=None if drill.total_score is None else dict(total_score=drill.total_score,
                        details=[], recommendations=recommendations.get(drill.id, [])))

    return dict(items=[serialize(row) for row in rows], total=total, matched=matched,
                page=page, page_size=page_size, latest_unfinished=serialize(unfinished) if unfinished else None,
                latest_review=serialize(review) if review else None)
