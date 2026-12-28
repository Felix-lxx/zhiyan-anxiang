"""The archived and in-memory acceptance passes use the same paths."""
import pytest

from evaluation.training_flow import CASES, TrainingTrial


@pytest.mark.parametrize('case', list(CASES))
def test_three_training_outcomes(client, case):
    trial = TrainingTrial(client)
    scene_id = trial.prepare(case)
    early = trial.run(case, scene_id, 'early')
    assert early['blockers'] and early['counted'] < early['total']
    response = next(row for row in trial.live['score']['details'] if row['name'] == '感知与响应')
    assert response['score'] < response['max_score']
    assert trial.events('participant.acknowledge') and trial.events('robot.alarm_confirmed')
    delayed = trial.run(case, scene_id, 'late')
    assert delayed['road_reopened'] and delayed['late'] > 0
    normal = trial.run(case, scene_id, 'normal')
    assert normal['late'] == 0
    delta = trial.compare(scene_id, delayed['id'], normal['id'])
    assert delta['elapsed_seconds'] < 0 and delta['score'] >= 0
