from copy import deepcopy
from sqlalchemy import select

from app.api.routes import operations
from app.models.agent import AgentRun, AgentResourceClaim
from app.models.operations import DrillCommand
from test_exercise_world import exercise


def test_approval_rechecks_draft_and_persists_actionable_rejection_without_commands(exercise):
    client, headers, _, root, _, _, _, _, start = exercise
    data = start()
    person = next(p for p in data['simulation']['residents'] if not p['vulnerable'])
    response = client.post(root + '/agent/runs', headers=headers, json={
        'request_id': 'draft-approval-001', 'goal': '疏散选中居民', 'resident_ids': [person['id']],
        'priority_assist': False, 'pause_for_review': True})
    assert response.status_code == 201, response.text
    run = response.json()
    candidate = next(c for c in run['candidates'] if c['can_apply'] and not c.get('vehicle_support'))
    assert candidate['draft_validation']['valid']
    with operations.SessionLocal() as session:
        stored = session.get(AgentRun, run['id'])
        modified = deepcopy(stored.candidates)
        next(c for c in modified if c['id'] == candidate['id'])['groups'][0]['action'] = 'teleport'
        stored.candidates = modified
        session.commit()
        before = list(session.scalars(select(DrillCommand.command_id)))
    result = client.post(root + '/agent/runs/' + run['id'] + '/actions', headers=headers,
        json={'action': 'approve', 'revision': 1, 'candidate_id': candidate['id']})
    assert result.status_code == 409, result.text
    assert result.json()['detail']['code'] == 'DRAFT_INVALID'
    with operations.SessionLocal() as session:
        assert list(session.scalars(select(DrillCommand.command_id))) == before
        assert not list(session.scalars(select(AgentResourceClaim).where(AgentResourceClaim.run_id == run['id'])))
    restored = client.get(root + '/agent/runs', headers=headers).json()['runs'][0]
    assert restored['status'] == 'needs_review'
    assert not next(c for c in restored['candidates'] if c['id'] == candidate['id'])['draft_validation']['valid']
