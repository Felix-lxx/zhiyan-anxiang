"""Refresh opted-in plans on material scene changes, without issuing field commands."""
from types import SimpleNamespace

from fastapi import HTTPException
from sqlalchemy import or_, select

from app.models.agent import AgentRun
from app.models.operations import DrillEvent, DrillSession
from app.schemas.agent import PlanAction
from app.services.agent_impact import WATCHED
from app.services.command_lock import timed_command


def pending_proposals():
    """Only events capable of changing a plan wake a pending review."""
    event = select(DrillEvent.id).where(
        DrillEvent.drill_session_id == AgentRun.drill_session_id,
        DrillEvent.sequence > AgentRun.observed_sequence,
        DrillEvent.event_type.in_(WATCHED | {'robot.alarm_confirmed', 'command.accepted'}),
    ).exists()
    return select(AgentRun.id).join(DrillSession, DrillSession.id == AgentRun.drill_session_id).where(
        DrillSession.status.in_(['running', 'paused']),
        AgentRun.scope['auto_replan'].as_boolean().is_(True),
        or_(AgentRun.status == 'awaiting_approval',
            (AgentRun.status == 'needs_review') & AgentRun.scope['refresh_pending'].as_boolean().is_(True)),
        event,
    )


def queue_refresh(run):
    """Explicitly distinguish an environment change from a manual request to edit."""
    if run.scope.get('auto_replan'):
        run.scope = {**run.scope, 'refresh_pending': True}


@timed_command
def refresh_proposal(session, run_id):
    from app.api.routes import operations
    from app.services.agent_contract import validate_goal_capabilities
    from app.services.agent_revision import replan
    from app.services.agent_workflow import note, relevant_changes

    drill_id = session.scalar(select(AgentRun.drill_session_id).where(AgentRun.id == run_id))
    if not drill_id:
        return
    drill = session.get(DrillSession, drill_id, with_for_update=True, populate_existing=True)
    run = session.get(AgentRun, run_id, with_for_update=True, populate_existing=True)
    if (not drill or drill.status not in {'running', 'paused'} or not run or not run.scope.get('auto_replan')
            or not (run.status == 'awaiting_approval' or
                    (run.status == 'needs_review' and run.scope.get('refresh_pending')))):
        return
    operations.settle_patrol_at(session, drill, operations.effective_elapsed(drill))
    data = operations.snapshot(session, drill)
    changes = relevant_changes(session, run, run.observed_sequence, data)
    if not changes:
        run.observed_sequence = data['latest_event_sequence']
        session.commit()
        return
    run.scope = {k: v for k, v in run.scope.items() if k != 'refresh_pending'}
    # No previous consent for model calls or semantic retrieval is re-used.
    request = PlanAction(action='replan', revision=run.revision)
    try:
        validate_goal_capabilities(run.goal)
        replan(session, drill, run, data, request, SimpleNamespace(username=run.actor), automatic=True)
    except HTTPException as exc:
        if run.status == 'taken_over':
            return
        # Keep the old draft visible for manual diagnosis. Don't retry the same unsafe scope.
        run.status = 'needs_review'
        reason = exc.detail if isinstance(exc.detail, str) else '请手动核对目标、范围和资源。'
        run.reason = '现场已变化，自动重算未通过。' + reason[:240]
        note(session, run, 'refresh.blocked', run.reason, data['elapsed_seconds'])
        session.commit()
