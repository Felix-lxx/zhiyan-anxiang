from __future__ import annotations

from threading import BoundedSemaphore, Lock
from typing import Any, Literal
from uuid import uuid4
import logging
import json
import time

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from httpx import RemoteProtocolError
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.api.routes.auth import AuthenticatedIdentity, get_current_identity
from app.api.routes import operations
from app.core.config import AnswerMode, get_settings
from app.core.database import get_db
from app.models.domain import Scene
from app.services.command_lock import serialized_command
from app.services.scene_assistant import build_context, offline_reply, provider_status, call_model, DISCLAIMER
from app.services.assistant_focus import resolve_focus, retrieval_terms
from app.services.assistant_stream import start_stream, stream_model, StreamCancelled

router = APIRouter(tags=["scene assistant"])
_slots = BoundedSemaphore(4)
_guard = Lock()
_active: set[str] = set()
logger = logging.getLogger(__name__)


@serialized_command
def admit_question(session, owner):
    from app.services.connection_security import rate_limit
    rate_limit(session, 'assistant-chat', owner, 30)
    session.commit()


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class SelectionContext(BaseModel):
    """Small, user-visible focus context from the director UI.

    It is supporting evidence only.  The authoritative drill snapshot is still
    loaded on the server and the model is never allowed to execute from it.
    """

    model_config = ConfigDict(extra="forbid")
    kind: Literal["resident", "road", "robot", "object", "command", "score", "replay"]
    id: str | None = Field(default=None, max_length=160)
    label: str = Field(min_length=1, max_length=160)
    type: str | None = Field(default=None, max_length=120)
    detail: str | None = Field(default=None, max_length=600)
    x: float | None = Field(default=None, ge=0, le=100)
    y: float | None = Field(default=None, ge=0, le=100)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=2000)
    history: list[Turn] = Field(default_factory=list, max_length=12)
    at_seconds: int | None = Field(default=None, ge=0)
    use_model: bool = False
    answer_mode: AnswerMode = 'standard'
    semantic_retrieval: bool = False
    selection_context: SelectionContext | None = None
    request_id: str | None = Field(default=None, min_length=8, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')
    conversation_generation: int | None = Field(default=None, ge=0)

    @field_validator("history")
    @classmethod
    def bounded_history(cls, value: list[Turn]):
        if sum(len(turn.content) for turn in value) > 24000:
            raise ValueError("对话过长，请开始新的对话。")
        return value

    @field_validator("message")
    @classmethod
    def nonblank(cls, value: str):
        if not value.strip():
            raise ValueError("请输入问题。")
        return value.strip()


@router.get("/assistant/status")
def assistant_status(identity: AuthenticatedIdentity = Depends(get_current_identity)):
    return {**provider_status(get_settings()), 'streaming': True}


@router.post("/drills/{drill_id}/assistant/chat")
def chat(drill_id: str, payload: ChatRequest, identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db)):
    return answer_chat(drill_id, payload, identity, session)


@router.post('/drills/{drill_id}/assistant/stream')
def chat_stream(drill_id: str, payload: ChatRequest, identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db)):
    from app.services.assistant_conversations import prepare_request
    operations.require_drill(session, drill_id, identity.username)
    _, cached = prepare_request(session, drill_id, identity.username, payload)
    if cached:
        session.rollback()
        async def cached_events():
            yield 'event: done\ndata: ' + json.dumps(cached, ensure_ascii=False) + '\n\n'
        events = cached_events()
    else:
        admit_question(session, identity.username)
        session.commit()
        def execute(job):
            with operations.SessionLocal() as worker_session:
                return answer_chat(drill_id, payload, identity, worker_session, job=job, admitted=True)
        events = start_stream(identity.username, execute).events()
    return StreamingResponse(events, media_type='text/event-stream', headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'})


def answer_chat(drill_id, payload, identity, session, *, job=None, admitted=False):
    def stage(key, label):
        if job:
            if job.cancelled.is_set():
                raise StreamCancelled()
            job.stage(key, label)

    stage('facts', '正在核对本时刻现场与关注对象')
    drill = operations.require_drill(session, drill_id, identity.username)
    from app.services.assistant_conversations import prepare_request, save_exchange
    conversation_generation, cached = prepare_request(session, drill_id, identity.username, payload)
    if cached:
        return cached
    if not admitted:
        admit_question(session, identity.username)
    request_id = payload.request_id or str(uuid4())
    scene = session.get(Scene, drill.scene_id)
    historical = payload.at_seconds is not None
    # Unlike the regular polling endpoint, this never advances or mutates the engine.
    if historical:
        state = operations.replay_drill(drill_id, payload.at_seconds, identity, session)
        data = {**state, "id": drill.id, "name": drill.name, "status": "replay", "elapsed_seconds": state["at_seconds"]}
    else:
        data = operations.snapshot(session, drill)
    selection_context = resolve_focus(data, payload.selection_context.model_dump(exclude_none=True) if payload.selection_context else None)
    context = build_context(data, scene.name, historical, payload.message, selection_context)
    question = payload.message
    if len(question) < 10 and any(w in question for w in ("为什么", "怎么办", "然后呢", "继续")):
        previous = next((t.content for t in reversed(payload.history) if t.role == "user"), "")
        question = previous + "；" + question
    from app.services.agent_assistant import add_plan_context
    plan_explanation = add_plan_context(session, data, context, identity.username, question)
    answer, actions = offline_reply(question, context)
    if plan_explanation:
        answer = plan_explanation if answer.startswith('当前是离线场景解读') else plan_explanation + '\n\n' + answer
        plan_action = next((action for action in actions if action['kind'] == 'plan'), None)
        if plan_action is None:
            plan_action = {'kind': 'plan', 'label': '核对目标计划与修订'}
            actions.insert(0, plan_action)
        plan_action['plan_id'] = context['agent_plans'][0]['id']
    from app.services.knowledge import retrieve
    from app.services.knowledge_applicability import situation
    parameters = data['simulation'].get('world', {}).get('parameters', {})
    scenario = 'kitchen_fire' if parameters.get('fire_source_type') == 'kitchen' else 'charging_shed'
    stage('knowledge', '正在检索适用的已发布资料')
    knowledge = retrieve(session, identity.username, question, community_id=scene.community_id,
                         scenario=scenario, drill_id=drill.id, semantic=payload.semantic_retrieval, situation=situation(data),
                         context_terms=retrieval_terms(payload.message, selection_context, data))
    session.commit()
    context['knowledge'] = knowledge
    for hit in knowledge['hits']:
        context['sources'].append({'id': hit['id'], 'title': hit['title'], 'detail': hit['content'],
            'kind': 'knowledge', 'version': hit['version'], 'anchor': hit['anchor'],
            'source_url': hit['source_url'], 'publisher': hit['publisher'],
            'category': hit['category'], 'content_hash': hit['content_hash']})
        context['sources'][-1].update(document_id=hit['document_id'], version_id=hit['version_id'], chunk_id=hit['chunk_id'])
        context['sources'][-1]['match'] = hit.get('match')
        if hit.get('applicability'):
            context['sources'][-1]['applicability'] = hit['applicability']
    if knowledge['hits']:
        answer += '\n\n相关资料（与当前现场事实分别核对）：\n' + '\n'.join(
            f"[{hit['id']}] {hit['title']}：{hit['content'][:200]}" +
            (f"（{hit['applicability']['label']}：{hit['applicability']['notice']}）" if hit.get('applicability') else '')
            for hit in knowledge['hits'][:2])
    else:
        answer += '\n\n本次未检索到适用的发布资料；可在“知识与预案”中补充社区资料。'
    settings = get_settings()
    status = provider_status(settings)
    offline_answer = answer
    requested_model = settings.assistant_model_for(payload.answer_mode) or None
    upstream_model = None
    model_transport = None
    mode, notice = "offline", "离线规则解读，未调用大模型。"
    if payload.use_model and payload.answer_mode in status['models']:
        with _guard:
            if identity.username in _active:
                raise HTTPException(429, "上一条模型请求仍在处理，请稍后再试。")
            _active.add(identity.username)
        acquired = _slots.acquire(blocking=False)
        try:
            if not acquired:
                raise HTTPException(429, "模型服务繁忙，请稍后重试或使用离线解读。")
            try:
                stage('model', '模型正在依据快照与检索资料生成，内容待核对')
                history = [t.model_dump() for t in payload.history]
                model_options = {'answer_mode': payload.answer_mode} if payload.answer_mode != 'standard' else {}
                if job:
                    deadline = time.monotonic() + settings.assistant_timeout_seconds
                    try:
                        answer = stream_model(settings, payload.message, history, context, job.emit, job.cancelled, **model_options)
                        model_transport = 'stream'
                    except RemoteProtocolError:
                        remaining = deadline - time.monotonic()
                        if remaining <= 1:
                            raise
                        job.emit('reset', {})
                        stage('model', '上游连接中断，正在获取同一模型的完整回答')
                        answer = call_model(settings, payload.message, history, context, timeout=remaining, **model_options)
                        model_transport = 'complete_after_interrupted_stream'
                else:
                    answer = call_model(settings, payload.message, history, context, **model_options)
                    model_transport = 'complete'
                stage('verify', '正在核对引用编号与回答完整性')
                import re
                cited = set(re.findall(r'\[[SK]\d+\]', answer))
                known = {f"[{source['id']}]" for source in context['sources']}
                if cited - known:
                    raise ValueError('模型引用了本轮不存在的依据')
                upstream_model = getattr(answer, 'upstream_model', None)
                mode, notice = "model", "模型基于本轮快照生成，可能有误；请核对下方数据依据。"
                if model_transport == 'complete_after_interrupted_stream':
                    notice = '上游流式连接中断。本次由同一模型以完整响应返回，请核对下方数据依据。'
            except StreamCancelled:
                raise
            except Exception as error:
                if job:
                    job.emit('reset', {})
                answer = offline_answer
                model_transport = None
                # Never expose upstream request URLs, API keys or provider error bodies.
                logger.warning("Scene assistant model request failed: %s", type(error).__name__)
                notice = "模型暂不可用，已降级为离线解读。请管理员检查模型地址、密钥和服务日志。"
        finally:
            if acquired:
                _slots.release()
            with _guard:
                _active.discard(identity.username)
    elif payload.use_model:
        notice = "所选模式尚未配置模型，已使用离线解读。"
    stage('save', '正在保存通过核对的最终回答')
    reply = {"id": str(uuid4()), "mode": mode, "model": (upstream_model or requested_model) if mode == 'model' else None,
            'answer_mode': payload.answer_mode, 'requested_model': requested_model if payload.use_model else None,
            'upstream_model': upstream_model, 'model_transport': model_transport,
            "answer": answer, "notice": notice, "disclaimer": DISCLAIMER,
            "context": {k: context[k] for k in ("drill_id", "scene_name", "drill_name", "at_seconds", "historical", "counts", "selection")},
            "sources": context["sources"], "actions": actions,
            'knowledge': knowledge,
            "suggestions": ["现在下一步应该做什么？", "谁还没有到集合点？", "机器人为什么没动？", "道路拥堵应该怎么处理？", "如何从关键决定前重做？"]}
    save = lambda: save_exchange(session, drill_id, identity.username, payload, conversation_generation, request_id, reply)
    return job.save(save) if job else save()


@router.get('/drills/{drill_id}/assistant/conversation')
def get_conversation(drill_id: str, limit: int = Query(default=20, ge=1, le=50),
                     before: int | None = Query(default=None, ge=1),
                     identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db)):
    operations.require_drill(session, drill_id, identity.username)
    from app.services.assistant_conversations import conversation_page
    return conversation_page(session, drill_id, identity.username, limit, before)


@router.delete('/drills/{drill_id}/assistant/conversation')
def delete_conversation(drill_id: str, generation: int = Query(ge=0),
                        identity: AuthenticatedIdentity = Depends(get_current_identity), session: Session = Depends(get_db)):
    operations.require_drill(session, drill_id, identity.username)
    from app.services.assistant_conversations import clear_conversation
    return clear_conversation(session, drill_id, identity.username, generation)
