"""Goal proposals and explicit approvals for the existing exercise command engine."""
import hashlib
import json
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.routes import operations
from app.api.routes.auth import AuthenticatedIdentity, get_current_identity
from app.core.database import get_db
from app.core.config import get_settings
from app.services.goal_roads import road_options
from app.models.agent import AgentRun
from app.schemas.agent import GoalCreate, PlanAction
from app.services.agent_planner import interpret_goal
from app.services.agent_contract import goal_constraints, tool_report
from app.services.agent_goal_review import normalized_request, review_goal
from app.services.community_priorities import responsibility_view
from app.services.agent_tool_planning import recommend
from app.services.agent_workflow import ACTIVE, OPERATING, advance_run, approve, buildings_for, build_candidates, note, resolve_scope, run_payload

router = APIRouter(tags=["goal workflows"])


def pause_review(session, drill, enabled):
    if enabled and drill.status == 'running':
        session.refresh(drill, with_for_update=True)
        if drill.status != 'running':
            return
        operations.settle_clock(session, drill)
        drill.status = 'paused'
        operations.append_event(session, drill, 'drill.paused', '方案审阅',
            '已暂停现场供方案审阅；确认执行后自动继续。', {'reason': 'agent_review'})
        session.flush()


@operations.serialized_command
def freeze_for_review(session, drill_id, identity, payload):
    """Freeze field time before candidate simulation or model/tool planning."""
    drill = operations.require_drill(session, drill_id, identity.username)
    session.execute(select(type(drill).id).where(type(drill).id == drill_id).with_for_update())
    # Reject impossible explicit object/floor selections before committing a
    # pause for an external model request. Model interpretation cannot make a
    # missing resident or an empty floor valid.
    if payload.resident_ids or payload.building_id or payload.floors or payload.household_ids or payload.priority_household_ids:
        data = operations.snapshot(session, drill)
        interpretation, _, _ = interpret_goal(payload.goal, buildings_for(data), False)
        resolve_scope(data, payload, interpretation)
    pause_review(session, drill, payload.pause_for_review)
    session.commit()
    return operations.snapshot(session, drill)


def request_fingerprint(payload):
    values = payload.model_dump(exclude={'request_id'})
    # Old clients/runs did not carry these optional capabilities. Preserve their
    # original idempotency digest when neither capability was requested.
    if values.get('goal_review_fingerprint') is None:
        values.pop('goal_review_fingerprint', None)
    if values.get('reviewed_interpretation') is None:
        values.pop('reviewed_interpretation', None)
    if not values.get('deep_comparison'):
        values.pop('deep_comparison', None)
    if not values.get('auto_replan'):
        values.pop('auto_replan', None)
    if not values.get('semantic_retrieval'):
        values.pop('semantic_retrieval', None)
    for field in ('household_ids', 'priority_household_ids', 'forbidden_edge_ids'):
        if not values.get(field):
            values.pop(field, None)
    return hashlib.sha256(json.dumps(values, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def validate_retry(run, payload, username):
    if run.actor != username or run.scope.get("request_fingerprint") != request_fingerprint(payload):
        raise HTTPException(409, "请求编号已用于另一目标或参数，请重新提交。")


def owned_run(session, drill_id, run_id, identity):
    drill = operations.require_drill(session, drill_id, identity.username)
    run = session.get(AgentRun, run_id)
    if not run or run.drill_session_id != drill.id or run.actor != identity.username:
        raise HTTPException(404, "未找到本场目标计划。")
    return drill, run


@router.get("/drills/{drill_id}/agent/runs")
def list_runs(drill_id: str, identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db)):
    drill = operations.require_drill(session, drill_id, identity.username)
    data = operations.snapshot(session, drill)
    from app.services.agent_index import recent_runs
    from app.services.scene_assistant import provider_status
    runs = recent_runs(session, drill_id, identity.username)
    return {"buildings": buildings_for(data), "roads":road_options(data), "runs": [run_payload(session, r, data) for r in runs],
            "drill_status": drill.status, "responsibilities": responsibility_view(data),
            "deep_comparison_available": bool(provider_status(get_settings())["models"].get("deep")),
            "local_model_configured": bool(get_settings().decision_intent_url)}


@router.post('/drills/{drill_id}/agent/goal-review')
def goal_review(drill_id: str, payload: GoalCreate, identity: AuthenticatedIdentity = Depends(get_current_identity),
                session: Session = Depends(get_db)):
    drill = operations.require_drill(session, drill_id, identity.username)
    if drill.status not in {'running', 'paused', 'ready'}:
        raise HTTPException(409, '本场已结束，请新开训练后核对目标。')
    data = operations.snapshot(session, drill)
    use_local = payload.use_model and bool(get_settings().decision_intent_url)
    if use_local:
        from app.services.agent_contract import validate_goal_capabilities
        validate_goal_capabilities(payload.goal)
        session.rollback()
    interpretation, _, notice = interpret_goal(payload.goal, buildings_for(data), use_local)
    review = review_goal(data, payload, interpretation)
    if use_local:
        review['model_notice'] = notice
        if receipt := interpretation.get('model_receipt'):
            review['model_receipt'] = receipt
            review['interpretation'] = {key: interpretation[key] for key in ('building_id', 'exit_preference', 'priority_assist')}
    return review


@router.post("/drills/{drill_id}/agent/runs", status_code=201)
def create_run(drill_id: str, payload: GoalCreate, identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db)):
    drill = operations.require_drill(session, drill_id, identity.username)
    existing = session.scalar(select(AgentRun).where(AgentRun.drill_session_id == drill_id, AgentRun.request_id == payload.request_id))
    if existing:
        validate_retry(existing, payload, identity.username)
        return run_payload(session, existing, operations.snapshot(session, drill))
    if drill.status not in {"running", "paused", "ready"}: raise HTTPException(409, "本场已结束，请新开一轮再制定计划。")
    from app.services.agent_contract import validate_goal_capabilities
    validate_goal_capabilities(payload.goal)
    if not any(word in payload.goal for word in ("疏散", "撤离", "分流", "护送")):
        raise HTTPException(422, "当前目标计划支持居民疏散、分流和重点护送；其他问题请使用场景对话，车辆仍从车辆调度操作。")
    goal_constraints(payload)
    if not payload.use_model or payload.goal_review_fingerprint:
        # Local interpretation performs no external I/O. Keep pause, scope
        # validation and proposal creation in the same transaction so a rejected
        # range cannot leave a committed review pause behind.
        proposal = _create_local(session, drill_id, payload, identity)
        if not payload.use_model or proposal['status'] != 'awaiting_approval':
            return proposal
        session.rollback()
        report = recommend(proposal, True, deep_comparison=payload.deep_comparison, evaluate_schedule=schedule_evaluator(session, drill_id, proposal, identity),
                           search_task_knowledge=knowledge_evaluator(session, drill_id, proposal, identity))
        return _save_recommendation(session, drill_id, proposal['id'], proposal['revision'], report, identity)
    frozen_data = freeze_for_review(session, drill_id, identity, payload) if payload.pause_for_review else None
    data = frozen_data or operations.snapshot(session, drill)
    buildings = buildings_for(data)
    session.rollback()  # No DB locks or open read transaction while waiting for a model.
    interpretation, planner, notice = interpret_goal(payload.goal, buildings, payload.use_model)
    proposal = _create_after_interpretation(session, drill_id, payload, interpretation, planner, notice, identity)
    if not payload.use_model or proposal['status'] != 'awaiting_approval' or not proposal.get('planning'):
        return proposal
    session.rollback()  # Provider calls must never retain a scene or resource lock.
    report = recommend(proposal, True, deep_comparison=payload.deep_comparison, evaluate_schedule=schedule_evaluator(session, drill_id, proposal, identity),
                       search_task_knowledge=knowledge_evaluator(session, drill_id, proposal, identity))
    return _save_recommendation(session, drill_id, proposal['id'], proposal['revision'], report, identity)


@operations.serialized_command
def _create_local(session, drill_id, payload, identity):
    # Never flush a review pause before acquiring the local command gate.
    # Otherwise the engine holds the gate while waiting for SQLite's writer,
    # and this request holds the writer while waiting for that same gate.
    try:
        drill = operations.require_drill(session, drill_id, identity.username)
        pause_review(session, drill, payload.pause_for_review)
        data = operations.snapshot(session, drill)
        interpretation, planner, notice = interpret_goal(payload.goal, buildings_for(data), False)
        if payload.reviewed_interpretation:
            interpretation = payload.reviewed_interpretation.model_dump()
            notice = '沿用已确认的目标解释，路线和资源按当前现场核对。'
        return _create_after_interpretation(session, drill_id, payload, interpretation, planner, notice, identity)
    except Exception:
        session.rollback()
        raise


@operations.serialized_command
def _save_recommendation(session, drill_id, run_id, revision, report, identity):
    drill, run = owned_run(session, drill_id, run_id, identity)
    session.execute(select(AgentRun.id).where(AgentRun.id == run.id).with_for_update())
    session.refresh(run)
    if run.revision == revision and run.status == 'awaiting_approval' and drill.status != 'ended':
        knowledge = report.pop('knowledge_update', None)
        generated = report.pop('generated_candidates', [])
        if generated or report.get('mode') == 'deep_comparison':
            data = operations.snapshot(session, drill)
            if (data['latest_event_sequence'] != report['event_sequence']
                    or data['elapsed_seconds'] != report['at_seconds']):
                report = {**run.scope['planning'], 'notice': '模型计算期间现场已变化，未保存新草案；请按当前现场重新比较。'}
                # Keep the previous report and its citation set together.
                knowledge = None
            elif generated:
                from app.services.agent_draft import check_draft
                if len(generated) > 2 or any(not check_draft(c, data, run.scope)['valid'] for c in generated):
                    raise HTTPException(409, '住户重排草案已失效，请重新比较。')
                run.candidates = [*run.candidates, *generated]
        run.scope = {**run.scope, 'planning': report}
        if knowledge is not None:
            run.scope = {**run.scope, 'knowledge': knowledge}
        if report['mode'] in {'model_tools', 'local_model', 'deep_comparison'}:
            run.planner = report['mode']
        if run.scope.get('goal_contract'):
            run.planner_notice = '目标沿用已核对范围；' + report['notice']
        note(session, run, 'planning_checked', report['notice'], operations.effective_elapsed(drill))
        session.commit()
    return run_payload(session, run, operations.snapshot(session, drill))


def schedule_evaluator(session, drill_id, proposal, identity):
    """Each model calculation re-reads authorization and releases its read transaction."""
    def evaluate(candidate_id, household_order):
        try:
            drill, run = owned_run(session, drill_id, proposal['id'], identity)
            if run.revision != proposal['revision'] or run.status != 'awaiting_approval':
                raise ValueError('PLAN_CHANGED：计划版本已变化，请重新比较。')
            data = operations.snapshot(session, drill)
            if data['latest_event_sequence'] != proposal['planning']['event_sequence'] or data['elapsed_seconds'] != proposal['planning']['at_seconds']:
                raise ValueError('SCENE_CHANGED：现场已变化，请暂停并重新比较。')
            source = next((c for c in run.candidates if c['id'] == candidate_id), None)
            if source is None:
                raise ValueError('UNKNOWN_CANDIDATE：候选不属于本次计划。')
            from app.services.agent_household_schedule import evaluate_order
            return evaluate_order(session, drill, data, run.scope, source, household_order)
        finally:
            session.rollback()
    return evaluate


def knowledge_evaluator(session, drill_id, proposal, identity):
    """Short retrieval transaction, never held open across the next model call."""
    def search(request):
        try:
            drill, run = owned_run(session, drill_id, proposal['id'], identity)
            if run.revision != proposal['revision'] or run.status != 'awaiting_approval' or drill.status == 'ended':
                raise ValueError('PLAN_CHANGED：计划版本或审批状态已变化。')
            data = operations.snapshot(session, drill)
            if data['latest_event_sequence'] != proposal['planning']['event_sequence'] or data['elapsed_seconds'] != proposal['planning']['at_seconds']:
                raise ValueError('SCENE_CHANGED：现场已变化，请暂停并重新比较。')
            from app.services.agent_knowledge import resolve_target
            from app.services.knowledge import retrieve
            from app.services.knowledge_applicability import situation
            from app.models.domain import Scene
            target, terms = resolve_target(data, run.scope, request)
            scene = session.get(Scene, drill.scene_id)
            parameters = data['simulation'].get('world', {}).get('parameters', {})
            result = retrieve(session, identity.username, request.query, community_id=scene.community_id,
                scenario='kitchen_fire' if parameters.get('fire_source_type') == 'kitchen' else 'charging_shed',
                drill_id=drill.id, semantic=bool(run.scope.get('semantic_retrieval')), limit=3,
                situation=situation(data, run.scope), context_terms=terms)
            result.update(target=target, at_seconds=data['elapsed_seconds'], event_sequence=data['latest_event_sequence'])
            session.commit()
            return result
        except HTTPException:
            session.rollback()
            raise ValueError('RETRIEVAL_UNAVAILABLE：本次资料访问或检索条件不满足，请保留原方案依据。') from None
        except Exception:
            session.rollback()
            raise
    return search


@operations.serialized_command
def _create_after_interpretation(session, drill_id, payload, interpretation, planner, notice, identity):
    drill = operations.require_drill(session, drill_id, identity.username)
    session.execute(select(type(drill).id).where(type(drill).id == drill_id).with_for_update())
    existing = session.scalar(select(AgentRun).where(AgentRun.drill_session_id == drill_id, AgentRun.request_id == payload.request_id))
    if existing:
        validate_retry(existing, payload, identity.username)
        return run_payload(session, existing, operations.snapshot(session, drill))
    if drill.status not in {"running", "paused", "ready"}: raise HTTPException(409, "本场已结束，请新开一轮。")
    pause_review(session, drill, payload.pause_for_review)
    data = operations.snapshot(session, drill)
    request_digest = request_fingerprint(payload)
    confirmed = None
    if payload.goal_review_fingerprint:
        confirmed = review_goal(data, payload, interpretation)
        if confirmed['fingerprint'] != payload.goal_review_fingerprint:
            raise HTTPException(409, '目标对象或约束已变化，请重新核对目标后生成方案。')
        payload = normalized_request(payload)
    scope = resolve_scope(data, payload, interpretation)
    scope.update(pause_for_review=payload.pause_for_review, include_case_tasks=payload.include_case_tasks,
                 auto_replan=payload.auto_replan)
    scope['semantic_retrieval'] = payload.semantic_retrieval
    if confirmed:
        scope['goal_contract'] = confirmed['contract']
    active = list(session.scalars(select(AgentRun).where(AgentRun.drill_session_id == drill_id, AgentRun.status.in_([*ACTIVE, "awaiting_rollcall"])) ))
    if len(active) >= 8:
        raise HTTPException(409, '本场已有 8 个活动计划，请先完成或停止一个，避免遗漏未处理目标。')
    if any(set(r.scope['resident_ids']).intersection(scope['resident_ids']) for r in active):
        raise HTTPException(409, '目标居民已有活动计划，请先调整或停止原计划；不同居民范围可独立编排。')
    scope["request_fingerprint"] = request_digest
    candidates = build_candidates(session, drill, data, scope)
    from app.services.knowledge import retrieve
    from app.services.knowledge_applicability import situation
    from app.models.domain import Scene
    scene = session.get(Scene, drill.scene_id)
    parameters = data['simulation'].get('world', {}).get('parameters', {})
    scope['knowledge'] = retrieve(session, identity.username, payload.goal, community_id=scene.community_id,
        scenario='kitchen_fire' if parameters.get('fire_source_type') == 'kitchen' else 'charging_shed', drill_id=drill.id,
        situation=situation(data, scope), semantic=payload.semantic_retrieval)
    scope['planning'] = tool_report(data, scope, candidates)
    scope['planning']['knowledge_assessment'] = scope['knowledge']['assessment']
    scope['planning']['trace'].insert(1, {'tool': 'search_knowledge', 'label': '检索适用资料',
        'status': 'completed', 'summary': f"命中 {len(scope['knowledge']['hits'])} 条，引用内容与版本已保存"})
    scope['planning']['trace'].insert(2, {'tool': 'assess_knowledge', 'label': '核对经验适用条件',
        'status': 'completed', 'summary': scope['knowledge']['assessment']['notice']})
    run = AgentRun(id=str(uuid4()), drill_session_id=drill_id, request_id=payload.request_id, actor=identity.username,
                   goal=payload.goal, scope=scope, candidates=candidates, observed_sequence=data["latest_event_sequence"], planner=planner, planner_notice=notice,
                   reason="方案已计算，尚未执行；请核对范围与影响后确认。")
    session.add(run); session.flush()
    note(session, run, "proposed", f"已比较 {len(candidates)} 个方案，范围 {len(scope['resident_ids'])} 人。", data["elapsed_seconds"])
    session.commit()
    return run_payload(session, run, data)


@router.post("/drills/{drill_id}/agent/runs/{run_id}/actions")
def plan_action(drill_id: str, run_id: str, payload: PlanAction, identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db)):
    proposal = _apply_plan_action(drill_id, run_id, payload, identity, session)
    if payload.action == 'replan' and payload.use_model and proposal['status'] == 'awaiting_approval' and proposal.get('planning'):
        session.rollback()
        report = recommend(proposal, True, deep_comparison=payload.deep_comparison, evaluate_schedule=schedule_evaluator(session, drill_id, proposal, identity),
                           search_task_knowledge=knowledge_evaluator(session, drill_id, proposal, identity))
        return _save_recommendation(session, drill_id, run_id, proposal['revision'], report, identity)
    return proposal


@operations.serialized_command
def _apply_plan_action(drill_id, run_id, payload, identity, session):
    drill, run = owned_run(session, drill_id, run_id, identity)
    session.execute(select(type(drill).id).where(type(drill).id == drill_id).with_for_update())
    session.execute(select(AgentRun.id).where(AgentRun.id == run.id).with_for_update())
    session.refresh(run)
    if payload.action == "approve":
        approve(session, drill, run, payload.candidate_id, payload.revision, identity)
        advance_run(session, run, identity)
    elif payload.action == "review":
        if run.revision != payload.revision: raise HTTPException(409, "计划版本已变化，请重新读取。")
        if drill.status == "ended": raise HTTPException(409, "本场已结束，请新开一轮。")
        if run.status == "needs_review": return run_payload(session, run, operations.snapshot(session, drill))
        if run.status not in OPERATING: raise HTTPException(409, "当前计划不在自动执行中，不能调整剩余行动。")
        run.status, run.reason = "needs_review", "已暂停后续自动下令；已受理的人员与机器人行动继续。可按当前现场比较剩余行动，确认后接续执行。"
        run.revision += 1
        note(session, run, "review_requested", run.reason, operations.effective_elapsed(drill)); session.commit()
    elif payload.action == "stop":
        if run.revision != payload.revision: raise HTTPException(409, "计划版本已变化，请重新读取。")
        if run.status in {"completed", "stopped", "taken_over", "unfinished"}: return run_payload(session, run, operations.snapshot(session, drill))
        run.status, run.reason = "stopped", "已停止提交后续指令；已受理的人物行动仍继续，可在三维现场人工接管。"
        run.revision += 1
        from app.services.agent_claims import release
        release(session, run.id)
        note(session, run, "stopped", run.reason, operations.effective_elapsed(drill)); session.commit()
    else:
        if payload.revision != run.revision or run.status not in {"awaiting_approval", "needs_review"}: raise HTTPException(409, "请先停止或等待当前执行；已被人工接管的计划不能自动夺回控制。")
        from app.services.agent_contract import validate_goal_capabilities
        validate_goal_capabilities(run.goal)
        if drill.status == "ended": raise HTTPException(409, "本场已结束，请新开一轮。")
        pause_review(session, drill, run.scope.get('pause_for_review'))
        data = operations.snapshot(session, drill)
        from app.services.agent_revision import replan
        replan(session, drill, run, data, payload, identity)
    return run_payload(session, run, operations.snapshot(session, drill))
