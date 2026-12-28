from app.services.training_journey import project_journey
from evaluation.patrol_flow import PatrolTrial
from test_training_journey import state


def test_patrol_training_branches(client):
    runs = PatrolTrial(client).exercise()['runs']
    assert runs['early']['blockers'] and runs['early']['patrol']['detected_s'] is None
    assert not runs['early']['milestones']
    assert runs['normal']['verified'] == runs['normal']['tasks'] == 1
    assert runs['normal']['patrol']['detected_s'] < runs['normal']['patrol']['resolved_s']
    assert runs['normal']['fire'] == 0 and not runs['normal']['evacuation_required']
    assert runs['missed']['patrol']['ignited_s'] == 30
    assert runs['missed']['arrived'] == runs['missed']['counted'] == runs['missed']['total'] == 4
    assert runs['missed']['verified'] == runs['missed']['tasks'] == 1
    assert runs['missed']['road_reopened'] and runs['missed']['spray']
    assert runs['missed']['fire'] == 0


def test_patrol_guidance_pairs_the_next_deadline_with_its_actual_task():
    data = state(events=[], elapsed=20)
    data['world']['ignition_mode'] = 'patrol_timeout'
    survey = data['simulation']['patrol'] = dict(
        state='surveying', covered_m2=30, deadline_s=80, target_xy_m=[5, 9],
        hazards=[dict(id='a', state='surveying', deadline_s=80),
                 dict(id='b', state='surveying', deadline_s=27)])
    view = project_journey(**data)
    assert '还剩 7 秒' in view['summary']
    assert view['briefing']['fire_location'] == '等待巡检确认'
    survey['state'] = 'detected'
    survey['hazards'][0].update(state='detected', response_due_s=70, target_xy_m=[5, 9])
    survey['hazards'][1].update(state='detected', response_due_s=36, target_xy_m=[13, 16])
    data['tasks'] = [dict(id='check-' + h, title='核查', status='pending', hazard_id=h) for h in ('a', 'b')]
    view = project_journey(**data)
    assert view['actions'][0]['target_id'] == view['completion']['checks'][0]['target_id'] == 'check-b'
    assert '(13.00, 16.00)' in view['briefing']['fire_location']
    assert '还剩 16 秒' in view['summary']
    data['tasks'][1]['status'] = 'completed'
    survey['hazards'][1]['state'] = 'resolved'
    view = project_journey(**data)
    assert view['actions'][0]['target_id'] == 'check-a'
    assert '(5.00, 9.00)' in view['briefing']['fire_location']
    assert '还剩 50 秒' in view['summary']
