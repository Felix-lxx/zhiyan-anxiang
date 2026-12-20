"""Sort narrow plan headers only. A single revision can exceed MySQL's sort buffer."""
from sqlalchemy import select

from app.models.agent import AgentRun


def recent_headers(session, drill_id, actor, *, for_chat=False):
    from app.services.agent_workflow import ACTIVE

    priority = [(AgentRun.status == 'needs_review').desc()] if for_chat else []
    query = select(AgentRun.id, AgentRun.revision, AgentRun.status, AgentRun.updated_at).where(
        AgentRun.drill_session_id == drill_id, AgentRun.actor == actor
    ).order_by(*priority, AgentRun.status.in_([*ACTIVE, 'awaiting_rollcall']).desc(),
               AgentRun.created_at.desc(), AgentRun.id.desc()).limit(2 if for_chat else 8)
    return session.execute(query).all()


def fetch_runs(session, ids):
    """Keep the header order and fetch JSON in batches, without a second database sort."""
    for offset in range(0, len(ids), 100):
        wanted = ids[offset:offset + 100]
        found = {r.id: r for r in session.scalars(select(AgentRun).where(AgentRun.id.in_(wanted)))}
        yield from (found[key] for key in wanted if key in found)


def recent_runs(session, drill_id, actor, *, for_chat=False):
    headers = recent_headers(session, drill_id, actor, for_chat=for_chat)
    return list(fetch_runs(session, [r.id for r in headers]))


def chronological_runs(session, drill_id):
    ids = list(session.scalars(select(AgentRun.id).where(AgentRun.drill_session_id == drill_id)
                               .order_by(AgentRun.created_at, AgentRun.id)))
    return fetch_runs(session, ids)
