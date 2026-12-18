"""Take a read-only snapshot of exactly the drills displayed on the selected page."""
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from hashlib import sha256
import json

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
    drill_id: str | None = None
    event_sequence: int = 0
    patrol: dict | None = None
    evacuation: dict | None = None


@dataclass
class Report:
    community: str
    generated: datetime
    runs: list[Run]

    def fingerprint(self):
        runs = [asdict(run) for run in self.runs]
        for run in runs:
            if run['evacuation'] is None:
                run.pop('evacuation')
        basis = {'version': 1, 'community': self.community, 'runs': runs}
        canonical = json.dumps(basis, ensure_ascii=False, sort_keys=True, separators=(',', ':'), default=str)
        return sha256(canonical.encode('utf-8')).hexdigest()

    @property
    def reference(self):
        return 'ZA-' + self.fingerprint()[:16].upper()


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
            drill_id=drill.id, event_sequence=limits[drill.id],
        )
    # Only project fields meant for readers. Never serialize a frozen world,
    # participant credentials or arbitrary command payloads into a PDF.
    payload = DrillEvent.payload
    events = select(
        DrillEvent.drill_session_id, DrillEvent.sequence, DrillEvent.elapsed_seconds,
        DrillEvent.event_type, DrillEvent.actor, DrillEvent.message,
        payload['world']['parameters']['resident_count'].as_integer().label('population'),
        payload['world']['parameters']['fire_source_type'].as_string().label('source'),
        payload['world']['patrol']['version'].as_string().label('patrol_version'),
        payload['world']['patrol']['detector'].label('detector'),
        payload['world']['community_version_id'].as_string().label('map_version'),
        payload['final_summary'].label('summary'), payload['task_summary'].label('tasks'),
        payload['evacuation_evidence'].label('evacuation'),
        payload['evidence'].as_string().label('evidence'),
        payload['role'].as_string().label('role'),
    ).where(DrillEvent.drill_session_id.in_(ids))
    # Sort the report projection in memory so MySQL never filesorts event JSON.
    for row in sorted(session.execute(events), key=lambda item: (item.elapsed_seconds, item.sequence)):
        if row.sequence > limits[row.drill_session_id]:
            continue
        run = runs[row.drill_session_id]
        message = row.message
        if row.event_type == 'drill.created':
            run.population = row.population
            run.name = drill_label(run.name, {'parameters': {'fire_source_type': row.source}})
            if row.patrol_version:
                detector = row.detector or {}
                run.patrol = {'model':row.patrol_version,'map_version_id':row.map_version,'samples':[],
                    'settings':{key:detector.get(key) for key in ('deadline_s','radius_m','fov_deg','sample_period_s','required_hits')}}
        elif row.event_type == 'drill.ended':
            run.summary, run.tasks = row.summary or {}, row.tasks or {}
            run.evacuation = row.evacuation
        elif row.event_type.startswith('task.') and isinstance(row.evidence, str) and row.evidence not in message:
            message += '  ' + row.evidence
        actor = row.role or '参演人员' if row.event_type.startswith(('participant.', 'task.')) else row.actor
        run.events.append(Entry(row.elapsed_seconds, row.sequence, row.event_type, actor, message))
        if run.patrol is not None and row.event_type in {'hazard.detected','hazard.resolved','fire.ignited'}:
            run.patrol[row.event_type] = {'seconds':row.elapsed_seconds,'sequence':row.sequence}
    patrol_ids = [key for key,run in runs.items() if run.patrol is not None]
    if patrol_ids:
        samples = select(DrillEvent.drill_session_id, DrillEvent.sequence, DrillEvent.elapsed_seconds,
            DrillEvent.payload).where(DrillEvent.drill_session_id.in_(patrol_ids),DrillEvent.event_type=='patrol.sampled')
        for drill_id, sequence, elapsed, sample in sorted(session.execute(samples), key=lambda item: item.sequence):
            survey = runs[drill_id].patrol
            if sequence > limits[drill_id]:
                continue
            keys = {'sample_index','sensor_xy_m','covered_m2','eligible_m2','coverage_delta','visible_polygon_xy_m'}
            if runs[drill_id].status=='ended' or 'hazard.detected' in survey or 'fire.ignited' in survey:
                keys.update({'target_xy_m','distance_m','reason','first_blocker_id','first_intersection_xy_m','consecutive_hits'})
            survey['samples'].append({'sequence':sequence,'seconds':elapsed,**{key:sample[key] for key in sorted(keys & sample.keys())}})
    return Report(rows[0][2], now, [runs[key] for key in ids])


def clock(seconds):
    hours, rest = divmod(int(seconds), 3600)
    return f'{hours:02}:{rest // 60:02}:{rest % 60:02}'


def evacuation_overview(evidence):
    def receipt(item):
        return f"第 {item['seconds']} 秒（事件 #{item['sequence']}）" if item else '暂无回执'

    for road in evidence['roads']:
        action = '封禁' if road['kind'] == 'inject.channel_blocked' else '复通'
        yield f"第 {road['seconds']} 秒{action}「{road['name']}」（事件 #{road['sequence']}）。"
    names = {item['id']: item['label'] for item in evidence['residents']}
    for plan in evidence['plans']:
        for revision in plan['revisions']:
            for candidate in revision['candidates']:
                horizon = (candidate['forecast_at'] or 0) + (candidate['forecast_seconds'] or 0)
                paths = []
                for assignment in candidate['assignments']:
                    exit_label = {'north':'北门', 'south':'南门'}.get(assignment['exit'], '无可用出口')
                    route = ' → '.join(assignment['roads'])
                    paths.append(f"{names.get(assignment['id'], assignment['id'])} {exit_label}" + (f"（{route}）" if route else ''))
                metrics = candidate['forecast']
                yield (f"方案 V{revision['revision']}「{candidate['title']}」"
                       f"{'可执行' if candidate['can_apply'] else '受阻'}。"
                       f"预演截至第 {horizon} 秒，到场 {metrics['arrived']} 人，暴露 {metrics['exposed']} 人，"
                       f"不可达 {metrics['unreachable']} 人，累计排队 {metrics['queue_seconds']} 秒。"
                       + ('；'.join(paths) + '。' if paths else ''))
        for approval in plan['approvals']:
            yield f"第 {approval['approved_at']} 秒批准 V{approval['revision']}「{approval['title']}」。"
    for person in evidence['residents']:
        need = '需陪同' if person['needs_assistance'] else '自主行动'
        yield f"{person['label']}，{person['age']} 岁，{person['household'] or str(person['floor']) + '层'}，{need}。通知收到 {receipt(person['notification'])}。"
        if person['needs_assistance']:
            meet = person['meet_seconds']
            yield (f"{person['label']} 接应指令 {receipt(person['assignment'])}，"
                   + (f"{person['staff']}于第 {meet:g} 秒会合。" if meet is not None else '演练截面暂无会合记录。'))
        if person['arrived_seconds'] is not None:
            location = {'north':'北侧集合点', 'south':'南侧集合点'}.get(person['assembly'], '集合点')
            action = '护送到达' if person['escorted'] else '到达'
            yield f"{person['label']} 第 {person['arrived_seconds']:g} 秒{action}{location}，人工清点 {receipt(person['rollcall'])}。"
        else:
            yield f"{person['label']} 暂无到场记录。"


def progression(run):
    """Describe recorded milestones only. Never infer an action from silence."""
    first = {}
    for event in run.events:
        first.setdefault(event.kind, event.seconds)
    milestones = {
        'drill.started': '启动', 'patrol.started': '开始巡检', 'hazard.detected': '发现隐患',
        'hazard.resolved': '核验隐患', 'fire.ignited': '超时起火', 'robot.alarm_confirmed': '确认告警',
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


PATROL_REASONS = {'hit':'命中','out_of_range':'超出量程','out_of_view':'超出视场',
                  'occluded':'视线遮挡','signal_missing':'信号缺失'}


def patrol_overview(survey):
    settings = survey['settings']
    yield (f"时限 {settings['deadline_s']} 秒，半径 {settings['radius_m']} 米，视场 {settings['fov_deg']} 度。"
           f"每 {settings['sample_period_s']} 秒采样，连续 {settings['required_hits']} 次有效才确认。")
    samples = survey['samples']
    if samples:
        last = samples[-1]
        total = last.get('eligible_m2', 0)
        covered = last.get('covered_m2', 0)
        yield f'覆盖 {covered} / {total} 平方米（{covered/total:.1%}），共记录 {len(samples)} 次采样。' if total else f'共记录 {len(samples)} 次采样，覆盖率不适用。'
    for event_type,label in [('hazard.detected','确认隐患'),('fire.ignited','超时起火'),('hazard.resolved','人工核验')]:
        event = survey.get(event_type)
        if event:
            yield f"{label}于第 {event['seconds']} 秒（事件 #{event['sequence']}）。"
    if 'hazard.detected' not in survey and 'fire.ignited' not in survey:
        yield '该报告截面尚无巡检结局记录。'


def sample_row(sample):
    distance = f"{sample['distance_m']:.2f}" if 'distance_m' in sample else '—'
    return (f"#{sample['sequence']}", clock(sample['seconds']), distance,
            PATROL_REASONS.get(sample.get('reason'), '—'), str(sample.get('consecutive_hits','—')))
