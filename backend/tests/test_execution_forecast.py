from copy import deepcopy
from types import SimpleNamespace

from sqlalchemy import select

from app.api.routes import operations
from app.bootstrap.commands import command_application
from app.models.agent import AgentRun
from app.services.agent_outcomes import capture_execution_forecast
from app.services.agent_workflow import advance_run
from test_kitchen_fire import kitchen


def test_receipt_anchored_prediction_is_prospective_and_preserves_reviewed_estimate(kitchen, monkeypatch):
    client,headers,_,_,_,root,tick=kitchen
    clock={'t':40}
    monkeypatch.setattr(operations,'effective_elapsed',lambda d:clock['t'] if d.status!='ready' else 0)
    assert client.patch(root+'/state',headers=headers,json={'action':'start'}).status_code==200
    initial=client.get(root,headers=headers).json()
    door=next(d for d in initial['simulation']['environment']['indoor']['doors']
              if d['room_id']==initial['simulation']['environment']['indoor']['source_zone_id'])
    opened=client.post(root+'/commands',headers=headers,json={'command_id':'open-forecast-door-001',
        'kind':'indoor.door.set','arguments':{'door_id':door['id'],'state':'open'}})
    assert opened.status_code==200,opened.text
    plan=client.post(root+'/agent/runs',headers=headers,json={'request_id':'receipt-forecast-kitchen-01',
        'goal':'组织居民撤离并护送重点人员','pause_for_review':True}).json()
    candidate=next(c for c in plan['candidates'] if c['can_apply']
                   and not any(s.get('kind')=='indoor.door.set' for s in c['groups']))
    original=deepcopy(candidate['metrics'])
    app=command_application();execute=app.execute
    def delayed(*args,**kwargs):
        clock['t']+=2  # Simulate real per-command handling time without changing the predictor.
        return execute(*args,**kwargs)
    monkeypatch.setattr(app,'execute',delayed)
    response=client.post(root+'/agent/runs/'+plan['id']+'/actions',headers=headers,
        json={'action':'approve','revision':1,'candidate_id':candidate['id']})
    assert response.status_code==200,response.text
    prediction=response.json()['outcomes'][0]['execution_forecast']
    assert prediction and prediction['at_seconds']<prediction['due_seconds']
    frozen=deepcopy(prediction)
    assert response.json()['decision']['metrics']==original
    # No future command is introduced. Both projections now share the actual
    # receipt times, not the candidate's assumed simultaneous dispatch time.
    clock['t']=prediction['due_seconds']+5
    with operations.SessionLocal()as session:
        run=session.get(AgentRun,plan['id'])
        from app.services.agent_outcomes import settle_checks
        settle_checks(session,run,operations)
        # A late callback cannot silently recalculate the earlier prediction.
        capture_execution_forecast(session,run,operations.snapshot(session,
            operations.require_drill(session,run.drill_session_id,'admin')),operations)
        session.commit()
    outcome=client.get(root+'/agent/runs',headers=headers).json()['runs'][0]['outcomes'][0]
    assert outcome['execution_forecast']==frozen
    assert outcome['result']['execution_delta']=={'arrived':0,'exposed':0,'queue_seconds':0}
    assert outcome['predicted']=={k:original[k]for k in ('arrived','exposed','queue_seconds')}


def test_unaccepted_steps_never_create_a_complete_execution_prediction():
    class NoReads:
        def scalar(self,*args):raise AssertionError('Pending steps are not eligible')
    run=SimpleNamespace(steps=[{'kind':'residents.assign','status':'waiting'}])
    capture_execution_forecast(NoReads(),run,{'elapsed_seconds':10},operations)
