"""Take a read-only snapshot of exactly the drills displayed on the selected page."""
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import func, select

from app.models.domain import Community, Scene, User
from app.models.operations import DrillEvent, DrillScore, DrillSession
from app.services.drill_history import elapsed_at
from app.services.presentation import drill_label


@dataclass
class Entry:
    seconds: int
    sequence: int
    kind: str
    actor: str
    message: str


@dataclass
class Run:
    name: str
    scene: str
    status: str
    created: datetime
    ended: datetime | None
    elapsed: int
    time_scale: float
    score: int | None
    details: list
    recommendations: list
    population: int | None = None
    summary: dict = field(default_factory=dict)
    tasks: dict = field(default_factory=dict)
    events: list[Entry] = field(default_factory=list)


@dataclass
class Report:
    community: str
    generated: datetime
    runs: list[Run]


def read_history_report(session, community_id, username, ids):
    # Capture a high-water mark with the score/status. An active session may
    # receive more commands while the second query is running.
    last_sequence = select(func.max(DrillEvent.sequence)).where(
        DrillEvent.drill_session_id == DrillSession.id).correlate(DrillSession).scalar_subquery()
    query = (select(DrillSession, Scene.name, Community.name, DrillScore, last_sequence)
             .join(Scene, Scene.id == DrillSession.scene_id)
             .join(Community, Community.id == Scene.community_id)
             .join(User, User.id == Community.owner_id)
             .outerjoin(DrillScore, DrillScore.drill_session_id == DrillSession.id)
             .where(User.username == username, Community.id == community_id, DrillSession.id.in_(ids)))
    rows = session.execute(query).all()
    if len(rows) != len(ids):
        return None
    now = datetime.now(UTC)
    runs, limits = {}, {}
    for drill, scene, _, score, last in rows:
        limits[drill.id] = last or 0
        runs[drill.id] = Run(
            drill.name, scene, drill.status, drill.created_at, drill.ended_at, elapsed_at(drill, now), drill.time_scale,
            score.total_score if score else None, score.details if score else [], score.recommendations if score else [],
        )
    # Only project fields meant for readers. Never serialize a frozen world,
    # participant credentials or arbitrary command payloads into a PDF.
    payload = DrillEvent.payload
    events = select(
        DrillEvent.drill_session_id, DrillEvent.sequence, DrillEvent.elapsed_seconds,
        DrillEvent.event_type, DrillEvent.actor, DrillEvent.message,
        payload['world']['parameters']['resident_count'].as_integer().label('population'),
        payload['world']['parameters']['fire_source_type'].as_string().label('source'),
        payload['final_summary'].label('summary'), payload['task_summary'].label('tasks'),
        payload['evidence'].as_string().label('evidence'),
        payload['role'].as_string().label('role'),
    ).where(DrillEvent.drill_session_id.in_(ids)).order_by(
        DrillEvent.drill_session_id, DrillEvent.elapsed_seconds, DrillEvent.sequence)
    for row in session.execute(events):
        if row.sequence > limits[row.drill_session_id]:
            continue
        run = runs[row.drill_session_id]
        message = row.message
        if row.event_type == 'drill.created':
            run.population = row.population
            run.name = drill_label(run.name, {'parameters': {'fire_source_type': row.source}})
        elif row.event_type == 'drill.ended':
            run.summary, run.tasks = row.summary or {}, row.tasks or {}
        elif row.event_type.startswith('task.') and isinstance(row.evidence, str) and row.evidence not in message:
            message += '  ' + row.evidence
        actor = row.actor
        if row.event_type.startswith(('participant.', 'task.')) and row.role and row.role != actor:
            actor = f'{row.role}（{actor}）'
        run.events.append(Entry(row.elapsed_seconds, row.sequence, row.event_type, actor, message))
    return Report(rows[0][2], now, [runs[key] for key in ids])


def clock(seconds):
    hours, rest = divmod(int(seconds), 3600)
    return f'{hours:02}:{rest // 60:02}:{rest % 60:02}'


def progression(run):
    """Describe recorded milestones only. Never infer an action from silence."""
    first = {}
    for event in run.events:
        first.setdefault(event.kind, event.seconds)
    milestones = {
        'drill.started': '启动', 'robot.alarm_confirmed': '确认告警',
        'participant.acknowledge': '首次回执', 'resident.command': '首次下达居民指令',
        'task.completed': '首次完成任务', 'drill.ended': '结束',
    }
    stages = [f'{clock(at)} {milestones[kind]}' for kind, at in first.items() if kind in milestones]
    if stages:
        yield '   /   '.join(stages)
    alarm = first.get('robot.alarm_confirmed')
    if alarm is not None:
        receipt = next((e.seconds for e in run.events if e.kind == 'participant.acknowledge' and e.seconds >= alarm), None)
        if receipt is not None:
            yield f'告警确认后 {receipt - alarm} 秒收到首条回执。'
        else:
            yield '告警确认后暂无回执记录。'
    if run.status != 'ended':
        yield {'ready': '本场尚未启动。', 'paused': '演练已暂停。', 'running': '演练仍在进行。'}.get(run.status, '') + '仅展示导出时已有的记录，暂无最终评分。'
    elif run.score is None:
        yield '本场已结束，未找到最终评分。'
    results = [f'{name} {run.summary[key]} 人' for key, name in (
        ('evacuated', '到达集合点'), ('counted', '已核验'), ('smoke_exposed', '烟气暴露'),
        ('missing', '失联')) if run.summary.get(key) is not None]
    if 'completed' in run.tasks and 'total' in run.tasks:
        results.append(f"完成任务 {run.tasks['completed']}/{run.tasks['total']} 项")
    if results:
        yield '，'.join(results) + '。'
