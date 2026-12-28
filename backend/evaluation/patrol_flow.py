"""Verify a single patrol scene before and after a missed detection.

Run from backend with python -m evaluation.patrol_flow --archive-local --output PATH.
The local run appends a labelled scene and three drills. TestClient deliberately
runs without application startup so only the new, selected drill is advanced.
"""
import argparse
import json
import os
from pathlib import Path
from uuid import uuid4

from evaluation.training_flow import TrainingTrial


TITLE = '实训验收 · 限时巡检'
MODES = {'early': '提前结束', 'normal': '按时发现并核验', 'missed': '漏检起火后处置'}


class PatrolTrial(TrainingTrial):
    def prepare_patrol(self):
        scene = self.api('POST', f'/communities/{self.community}/scenes',
                         dict(template_id=self.templates['outdoor_patrol'], name=TITLE))
        root = '/scenes/' + scene['id']
        site = self.api('GET', root + '/patrol-map')
        nodes = {n['name']: n['id'] for n in site['nodes']}
        params = dict(fire_source_type='outdoor_point', ground_point=dict(x=14, y=9),
                      start_time='20:15', wind_direction='微风', resident_count=4,
                      hydrant_status='available', south_lane_status='open',
                      detection_deadline_s=30, response_window_s=60,
                      patrol=dict(radius_m=5, start_node_id=nodes['北侧路口'],
                                  waypoint_node_ids=[nodes['北门出口']]))
        self.api('PATCH', root + '/parameters', params)
        assert self.api('POST', root + '/validate')['passed']
        self.api('POST', root + '/publish')
        return scene['id']

    def create(self, case, scene_id, mode):
        return self.api('POST', f'/scenes/{scene_id}/drills',
                        dict(name=f'{TITLE} · {MODES[mode]}', training_mode='teaching'))

    def detect(self, case):
        self.tick(1)
        assert self.sim['patrol']['state'] == 'surveying'
        assert self.sim['patrol']['target_xy_m'] is None
        assert self.live['journey']['actions'][0]['kind'] == 'patrol'

    def respond(self, case, mode):
        if mode == 'missed':
            # Abandon the original itinerary with an actual dispatch command.
            self.command('robot.command', command='move', x=48, y=38, target='中部路口')
            self.tick(self.sim['patrol']['deadline_s'] - self.now)
            assert self.sim['patrol']['state'] == 'ignited'
            assert not self.events('hazard.detected')
            assert len(self.events('fire.ignited')) == len(self.events('robot.alarm_confirmed')) == 1
            assert self.live['journey']['actions'][0]['kind'] == 'acknowledge'
            assert '(14.00, 9.00)' in self.live['journey']['summary']
            return self.handle_fire()

        self.tick(19)
        survey = self.sim['patrol']
        assert survey['state'] == 'detected' and survey['detected_s'] <= survey['deadline_s']
        task = next(t for t in self.live['tasks'] if t['trigger'] == 'hazard_check')
        assert self.live['journey']['actions'][0]['target_id'] == task['id']
        root = f"{self.root}/tasks/{task['id']}/actions"
        self.api('POST', root, dict(action='submit', evidence='未接收时提前提交的核验'), error=409)
        self.start_work()
        self.tick(task['duration_seconds'] + 1)
        self.post(f"/tasks/{task['id']}/actions", action='submit', evidence='已核对北门室外隐患位置并登记现场模拟处置结果')
        assert len(self.events('hazard.resolved')) == 1
        assert not self.events('fire.ignited') and not self.events('robot.alarm_confirmed')
        assert self.sim['patrol']['state'] == 'resolved'

    def handle_fire(self):
        for role in self.live['journey']['response']['pending']:
            self.post('/participant-actions', role=role, action='acknowledge', message=f'总控代办 · {role}已确认警报')
        people = self.sim['residents']
        group = [p['id'] for p in people if not p['vulnerable']]
        command_id = uuid4().hex
        self.api('POST', self.root + '/commands',
                 dict(command_id=command_id, kind='residents.assign',
                      arguments=dict(action='evacuate', resident_ids=group, exit='north')), error=409)
        rejected = self.api('GET', self.root)['commands'][0]
        assert rejected['id'] == command_id and rejected['status'] == 'failed'
        assert '明火' in rejected['reason'] and '出口' in rejected['reason']
        self.command('residents.assign', resident_ids=group, action='evacuate', exit='south')
        priority = [p['id'] for p in people if p['vulnerable']]
        if priority:
            self.command('residents.assign', resident_ids=priority, action='priority_assist', exit='south')
        self.start_work()
        self.tick(8)
        self.verify_work()
        self.vehicle(obstruct=True)
        for _ in range(18):
            if self.sim['summary']['evacuated'] == len(people):
                break
            self.tick(12)
        assert self.sim['summary']['evacuated'] == len(people), self.live['journey']['completion']
        self.post('/participant-actions', role='居民代表', action='resident_counted',
                  resident_ids=[p['id'] for p in people], message='已在南门集合点逐人核验')
        self.start_work()
        self.verify_work()

    def finish(self, mode):
        if mode == 'normal':
            # This branch never triggers evacuation or a roll call.
            assert self.live['journey']['completion']['ready']
            self.post('/state', action='end')
            assert self.live['status'] == 'ended' and self.live['score']['total_score'] == 100
            assert not self.live['journey']['completion']['blockers']
            tasks = self.live['tasks']
            assert all(t['status'] == 'completed' and t['evidence'] for t in tasks)
            report = self.api('GET', self.root + '/report')
            assert report['drill_id'] == self.did and report['evidence_sha256']
            summary = self.sim['summary']
            record = dict(id=self.did, status='ended', elapsed=self.now, score=self.live['score']['total_score'],
                          total=summary['total'], arrived=summary['evacuated'], counted=summary['counted'],
                          verified=len(tasks), tasks=len(tasks), fire=self.sim['fire']['intensity'], blockers=[],
                          evidence=report['evidence_sha256'])
        else:
            record = super().finish(mode)
        survey = self.sim['patrol']
        assert survey['state'] == {'early': 'undetermined', 'normal': 'resolved', 'missed': 'ignited'}[mode]
        replay = self.api('GET', self.root + f'/replay?at_seconds={self.now}')
        for key in ('detected_s', 'resolved_s', 'ignited_s', 'covered_m2'):
            assert replay['simulation']['patrol'][key] == survey[key]
        if mode == 'normal':
            assert [(t['id'], t.get('evidence')) for t in replay['tasks']] == [
                (t['id'], t.get('evidence')) for t in self.live['tasks']]
        if mode == 'missed':
            alarm = next(row for row in self.live['score']['details'] if row['name'] == '感知与响应')
            assert '0/1' in alarm['evidence'] and '起火' in alarm['evidence']
        for key in ('detected_s', 'resolved_s', 'ignited_s'):
            at = survey.get(key)
            if at is None:
                continue
            before = self.api('GET', self.root + f'/replay?at_seconds={at-1}')
            after = self.api('GET', self.root + f'/replay?at_seconds={at}')
            assert before['simulation']['patrol'][key] is None
            assert after['simulation']['patrol'][key] == at
        outcomes = {'hazard.detected', 'fire.ignited', 'hazard.resolved', 'robot.alarm_confirmed',
                    'vehicle.dispatched', 'inject.channel_blocked', 'road.reopened', 'vehicle.arrived',
                    'vehicle.action_completed', 'participant.resident_counted', 'task.completed'}
        milestones = [dict(sequence=e['sequence'], event=e['event_type'], at=e['elapsed_seconds'])
                      for e in self.live['events'] if e['event_type'] in outcomes]
        milestones.sort(key=lambda item: item['sequence'])
        return {**record, 'evacuation_required': mode == 'missed', 'milestones': milestones,
                'blockers': self.live['journey']['completion']['blockers'],
                'patrol': {k: survey[k] for k in ('state', 'detected_s', 'resolved_s', 'ignited_s', 'covered_m2')}}

    def exercise(self, save=lambda report: None):
        scene = self.prepare_patrol()
        runs = {}
        report = {'community': self.community, 'scene': scene, 'runs': runs}
        save(report)
        for mode in MODES:
            def checkpoint(record):
                runs[mode] = record
                save(report)
            checkpoint(self.run('patrol', scene, mode, checkpoint))
        # A successful patrol and a missed patrol have different objectives.
        for other in ('missed', 'early'):
            ids = f"baseline_id={runs[other]['id']}&candidate_id={runs['normal']['id']}"
            view = self.api('GET', f'/scenes/{scene}/outcome-comparison?{ids}')['comparison']
            conditions = view['comparability']
            assert conditions['status'] == 'matched'
            assert not conditions['can_rank'] and conditions['end_differences']
            assert not view['improvements'] and not view['regressions']
            report.setdefault('comparison', {})[other] = conditions
        save(report)
        return report


def archive_local():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive-local', action='store_true', required=True)
    parser.add_argument('--output', type=Path, required=True)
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

    def save(report):
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

    PatrolTrial(TestClient(app)).exercise(save)


if __name__ == '__main__':
    archive_local()
