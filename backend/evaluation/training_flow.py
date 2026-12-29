"""Exercise all three teaching paths using the application's actual API and clock.

Run as a module from backend with --archive-local to append labelled cases to
local MySQL. No schema changes, cleanup, or startup of the global scheduler.
Only the run created in this process receives accelerated simulation ticks.
"""
import argparse
import json
import os
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

CASES = {'shed': ('night_charging_shed_fire', '夜间充电棚'),
         'kitchen': ('kitchen_fire', '住宅厨房'), 'map': ('outdoor_patrol', '自定义布置')}
MODES = {'early': '提前结束', 'late': '受阻与超时补救', 'normal': '完整处置'}
EVIDENCE = {'power_off': '已核对充电棚断电回执及设备指示状态', 'gas_off': '已核对燃气阀位置与关闭回执',
            'containment': '已核对起火房间占用与房门关闭记录', 'broadcast': '已核对入口广播位置及完成记录',
            'escort': '已核对重点人员接应和集合清点记录', 'manual': '已复核现场布置及对应处置记录'}


class TrainingTrial:
    def __init__(self, client):
        from app.core.config import get_settings
        cfg = get_settings()
        self.client = client
        self.headers = {}
        login = self.api('POST', '/auth/login', {'username': cfg.bootstrap_admin_username,
                                                 'password': cfg.bootstrap_admin_password})
        self.headers = {'Authorization': 'Bearer ' + login['access_token']}
        self.community = self.api('POST', '/communities/demo')['id']
        self.templates = {t['code']: t['id'] for t in self.api('GET', '/scene-templates')}

    def api(self, method, path, body=None, *, error=None):
        response = self.client.request(method, '/api/v1' + path, headers=self.headers, json=body)
        if error is not None:
            assert response.status_code == error, (method, path, response.status_code)
            return
        if not response.is_success:
            raise RuntimeError((method, path, response.status_code, response.text[:260]))
        return response.json()

    def prepare(self, case):
        template, title = CASES[case]
        scene = self.api('POST', f'/communities/{self.community}/scenes',
                         dict(template_id=self.templates[template], name='实训验收 · ' + title))
        root = '/scenes/' + scene['id']
        if case == 'map':
            params = dict(fire_source_type='custom', resident_count=4, auto_evacuate=True,
                          placements=[dict(kind='elder', x=25, y=14, count=2),
                                      dict(kind='fire', x=43, y=30), dict(kind='tree_fire', x=5, y=8, at_s=45)])
        else:
            sources = self.api('GET', root + '/fire-sources')
            params = dict(fire_source_type='kitchen' if case == 'kitchen' else 'charging_shed',
                          fire_source_object_id=sources[0]['id'], start_time='20:15', wind_direction='微风',
                          resident_count=8, hydrant_status='available', south_lane_status='open', stair_width=1.2)
            if case == 'kitchen':
                params.update(fire_floor=2, fire_room='east', room_door_state='open')
        self.api('PATCH', root + '/parameters', params)
        assert self.api('POST', root + '/validate')['passed']
        self.api('POST', root + '/publish')
        return scene['id']

    def create(self, case, scene_id, mode):
        return self.api('POST', f'/scenes/{scene_id}/drills',
                        dict(name=f'实训验收 · {CASES[case][1]} · {MODES[mode]}', training_mode='teaching'))

    def compare(self, scene_id, baseline, candidate):
        result = self.api('GET', f'/scenes/{scene_id}/outcome-comparison?baseline_id={baseline}&candidate_id={candidate}')
        comparison = result['comparison']
        assert comparison['comparability']['status'] == 'matched', comparison['comparability']
        return comparison['delta']

    def run(self, case, scene_id, mode, checkpoint=None):
        from app.api.routes import operations
        self.now = 0
        self.live = self.create(case, scene_id, mode)
        self.did = self.live['id']
        self.root = '/drills/' + self.did
        if checkpoint:
            checkpoint({'id': self.did, 'status': 'ready'})
        real_elapsed = operations.wall_elapsed

        def clock(drill):
            if drill.id == self.did and drill.status == 'running':
                return self.now
            return real_elapsed(drill)

        with patch.object(operations, 'wall_elapsed', clock):
            assert self.live['journey']['phase'] == 'prepare'
            self.post('/state', action='start')
            try:
                self.detect(case)
                if mode == 'early':
                    if case == 'patrol':
                        # This branch ends during the initial survey, before
                        # detection or ignition can open an alarm window.
                        assert self.live['journey']['response']['deadline'] is None
                        return self.finish(mode)
                    # Keep both ends of a missed response window in the replay.
                    # No evacuation or task sign-off is performed on this path.
                    progress = self.live['journey']['response']
                    self.tick(max(1, progress['deadline'] + 1 - self.now))
                    role = progress['pending'][0]
                    self.post('/participant-actions', role=role, action='acknowledge',
                              message=f'总控代办 · {role}补交报警回执')
                    assert role in self.live['journey']['response']['late']
                else:
                    self.respond(case, mode)
                return self.finish(mode)
            except Exception:
                if self.live['status'] == 'running':
                    self.post('/state', action='pause')
                raise

    @property
    def sim(self):
        return self.live['simulation']

    def post(self, url, **args):
        self.live = self.api('PATCH' if url == '/state' else 'POST', self.root + url, args)

    def command(self, kind, **args):
        self.post('/commands', command_id=uuid4().hex, kind=kind, arguments=args)

    def tick(self, seconds):
        from app.api.routes import operations
        from app.models.operations import DrillSession
        self.now += int(seconds)
        with operations.SessionLocal() as session:
            operations.advance_engine(session, session.get(DrillSession, self.did))
        self.live = self.api('GET', self.root)
        assert self.live['elapsed_seconds'] == self.now

    def events(self, event):
        return [e for e in self.live['events'] if e['event_type'] == event]

    def detect(self, case):
        self.tick(0)
        if case == 'shed':
            self.tick(self.live['robot']['task_queue'][0]['ends_at_seconds'])
            self.tick(2)
            self.tick(2)
        elif case == 'kitchen':
            self.tick(35)
        assert self.events('robot.alarm_confirmed')
        assert any(a['kind'] == 'acknowledge' for a in self.live['journey']['actions'])

    def vehicle(self, obstruct):
        from app.services.vehicle_dispatch import plan_vehicle
        from app.services.vehicle_rescue import action_plan
        truck = self.sim['vehicles'][0]
        roads = self.sim['road_network']
        routes = []
        for node in roads['nodes']:
            plan = plan_vehicle(roads, truck, node['id'])
            if plan['can_apply'] and plan['planned_duration_seconds'] > 2:
                spray = action_plan(self.sim['world'], self.sim, {**truck, 'x': node['x'], 'y': node['y']}, 'spray')
                routes.append((not spray['can_apply'], plan['planned_duration_seconds'], node['id']))
        _, _, node_id = min(routes)
        arguments = dict(vehicle_id=truck['id'], command='dispatch', target_node_id=node_id)
        assert self.api('POST', self.root + '/vehicles/preview', arguments)['can_apply']
        self.command('vehicle.command', **arguments)
        assert self.live['commands'][0]['status'] == 'executing'
        self.tick(1)
        moving = self.sim['vehicles'][0]
        assert moving['state'] == 'moving'
        if obstruct:
            edge = moving['current_edge_id']
            self.post('/inject', event_type='channel_blocked', road_edge_id=edge)
            assert self.sim['vehicles'][0]['state'] == 'blocked'
            assert any(r['kind'] == 'vehicles' and r['severity'] == 'urgent' for r in self.live['journey']['waiting'])
            self.tick(4)
            self.post('/state', action='pause')
            assert self.live['journey']['paused']
            self.api('POST', self.root + '/roads/' + edge + '/reopen', error=409)
            self.post('/state', action='resume')
            self.post('/roads/' + edge + '/reopen')
        for _ in range(5):
            current = self.sim['vehicles'][0]
            if current['state'] == 'arrived':
                break
            self.tick((current.get('remaining_seconds') or 4) + 1)
        assert self.sim['vehicles'][0]['state'] == 'arrived'
        assert len(self.events('vehicle.arrived')) == 1
        if action_plan(self.sim['world'], self.sim, self.sim['vehicles'][0], 'spray')['can_apply']:
            self.command('vehicle.command', vehicle_id=truck['id'], command='spray')
            service = self.sim['vehicles'][0]['service']
            assert service and self.live['commands'][0]['status'] == 'executing'
            self.tick(service['ends_at_seconds'] - self.now + 1)
            assert self.events('vehicle.action_completed') and not self.sim['vehicles'][0]['service']

    def task(self, task_id):
        return next(t for t in self.live['tasks'] if t['id'] == task_id)

    def work(self, task_id, action):
        task = self.task(task_id)
        evidence = EVIDENCE.get(task['kind'], task['title'] + '，已核验现场记录')
        self.post(f'/tasks/{task_id}/actions', action=action,
                  evidence=evidence if action == 'submit' else '已反馈现场操作完成情况' if action == 'report' else '')

    def start_work(self):
        for task in self.live['tasks']:
            if self.task(task['id'])['status'] == 'pending' and self.task(task['id']).get('can_accept', True):
                self.work(task['id'], 'accept')
                self.work(task['id'], 'arrive')

    def verify_work(self):
        for task in self.live['tasks']:
            if self.task(task['id']).get('can_report'):
                self.work(task['id'], 'report')
            if self.task(task['id']).get('can_submit'):
                self.work(task['id'], 'submit')

    def respond(self, case, mode):
        progress = self.live['journey'].get('response') or {}
        for role in progress.get('pending') or ['应急指挥人员']:
            self.post('/participant-actions', role=role, action='acknowledge', message=f'总控代办 · {role}已确认警报')
        people = self.sim['residents']
        ids = [p['id'] for p in people]
        if mode == 'late':
            self.api('POST', self.root + '/participant-actions', dict(
                role='居民代表', action='resident_counted', resident_ids=ids, message='尝试提前清点'), error=409)
            assert self.api('GET', self.root)['simulation']['summary']['counted'] == 0
        if case != 'map':
            for priority, action in [(False, 'evacuate'), (True, 'priority_assist')]:
                group = [p['id'] for p in people if bool(p['vulnerable']) == priority]
                if group:
                    self.command('residents.assign', resident_ids=group, action=action, exit='north')
        self.start_work()
        self.tick(8)
        self.verify_work()
        broadcast = next((t for t in self.live['tasks'] if t['kind'] == 'broadcast'), None)
        if broadcast:
            self.post('/robot', command='move', target='广播入口', **broadcast['target_position'])
            self.tick(self.live['robot']['task_queue'][-1]['ends_at_seconds'] + 1 - self.now)
            self.post('/robot', command='broadcast')
            self.verify_work()
        self.vehicle(mode == 'late')
        if case == 'kitchen':
            indoor = self.sim['environment']['indoor']
            door = next(d for d in indoor['doors'] if d['room_id'] == indoor['source_zone_id'])
            self.command('indoor.door.set', door_id=door['id'], state='closed')
        if mode == 'late':
            due = [t['deadline_at_seconds'] for t in self.live['tasks']
                   if t['status'] != 'completed' and t['deadline_at_seconds'] is not None]
            if due:
                self.tick(max(due) - self.now + 1)
            else:
                self.tick(350)
                self.tick(1)
            assert self.events('task.overdue'), [(t['title'], t['status']) for t in self.live['tasks']]
        for _ in range(18):
            self.start_work()
            self.verify_work()
            if self.sim['summary']['evacuated'] == len(ids) and not any(
                    a['id'] == 'schedule' for a in self.live['journey']['completion']['checks']):
                break
            self.tick(12)
        assert self.sim['summary']['evacuated'] == len(ids), self.live['journey']['completion']
        self.post('/participant-actions', role='居民代表', action='resident_counted',
                  resident_ids=ids, message='已在集合点逐人核对身份及状态')
        for _ in range(3):
            self.start_work()
            self.verify_work()
            if all(t['status'] == 'completed' for t in self.live['tasks']):
                break
            self.tick(8)

    def finish(self, mode):
        completion = self.live['journey']['completion']
        assert completion['ready'] == (mode != 'early'), (completion, [
            (t['title'], t['status'], t.get('blockers')) for t in self.live['tasks']])
        if mode == 'late':
            self.post('/state', action='end')
        else:
            self.command('state', action='end')
        assert self.live['status'] == 'ended' and self.live['score']
        archive = self.api('GET', self.root + '/archive')['archive']['data']
        assert archive['completion_blockers'] == self.live['journey']['completion']['blockers']
        assert archive['experience_basis']['event_sequence_to'] == self.live['latest_event_sequence']
        assert bool(self.live['journey']['completion']['blockers']) == (mode == 'early')
        replay = self.api('GET', self.root + f'/replay?at_seconds={self.now}')
        assert replay['simulation']['summary'] == self.sim['summary']
        assert [(t['id'], t.get('evidence')) for t in replay['tasks']] == [
            (t['id'], t.get('evidence')) for t in self.live['tasks']]
        report = self.api('GET', self.root + '/report')
        assert report['drill_id'] == self.did and report['evidence_sha256']
        summary = self.sim['summary']
        tasks = self.live['tasks']
        if mode != 'early':
            assert summary['evacuated'] == summary['counted'] == summary['total']
            assert all(t['status'] == 'completed' and t['evidence'] for t in tasks)
        return dict(id=self.did, status='ended', elapsed=self.now, score=self.live['score']['total_score'],
                    total=summary['total'], arrived=summary['evacuated'], counted=summary['counted'],
                    verified=sum(t['status'] == 'completed' for t in tasks), tasks=len(tasks),
                    late=sum(t.get('completed_on_time') is False for t in tasks),
                    fire=self.sim['fire']['intensity'], blockers=completion['blockers'],
                    road_reopened=bool(self.events('road.reopened')), spray=bool(self.events('vehicle.action_completed')),
                    evidence=report['evidence_sha256'])


def archive_local():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive-local', action='store_true', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cases', nargs='+', choices=CASES, default=list(CASES))
    parser.add_argument('--modes', nargs='+', choices=MODES, default=list(MODES))
    args = parser.parse_args()
    if args.output.exists() or not __debug__:
        parser.error('请使用新的结果文件路径，并启用 Python 断言。')
    os.environ.update(ASSISTANT_PROVIDER='offline', DECISION_INTENT_URL='', KNOWLEDGE_EMBEDDING_URL='',
                      SPEECH_PROVIDER='disabled', TTS_PROVIDER='disabled')
    from fastapi.testclient import TestClient
    from app.core.database import engine
    from app.main import app
    if engine.url.get_backend_name() != 'mysql' or engine.url.host not in {'localhost', '127.0.0.1', '::1'}:
        parser.error('仅在本机 MySQL 环境追加验收场次。')
    args.output.parent.mkdir(exist_ok=True, parents=True)
    trial = TrainingTrial(TestClient(app))
    report = {'community': trial.community, 'scenes': {}}

    def save():
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

    for case in args.cases:
        row = report['scenes'][case] = {'id': trial.prepare(case), 'runs': {}}
        save()
        for mode in args.modes:
            print(case, mode, flush=True)

            def checkpoint(record):
                row['runs'][mode] = record
                save()

            checkpoint(trial.run(case, row['id'], mode, checkpoint))
        if {'normal', 'late'} <= set(row['runs']):
            row['delta'] = trial.compare(row['id'], row['runs']['late']['id'], row['runs']['normal']['id'])
        save()


if __name__ == '__main__':
    archive_local()
