from app.services.agent_solver import optimize
from app.services.agent_task_graph import compile_graph


def test_approval_batches_preserve_constraints_and_keep_unassigned_people_visible():
    people = {key:{'id':key,'vulnerable':key in {'a','b'}, 'walking_speed':1.0} for key in ('a','b','c')}
    edges = [{'id':'north','length':12,'flow_capacity_per_second':.1,'capacity_persons':1},
             {'id':'south','length':12,'flow_capacity_per_second':.3}]
    routes = {exit:{key:{'route_reachable':key!='c','route_edge_ids':[exit],'route_points':[]}
                    for key in people} for exit in ('north','south')}
    proposals, receipts = optimize(routes, people, edges, list(people), forbidden={'south'},
                                    needs_assist={'a','b'}, staff=1, at=25, seed=7)
    assert len(proposals)==2 and all(result['status']=='OPTIMAL' for result in receipts)
    for assignment, info in proposals:
        assert assignment=={'a':'north','b':'north','c':None}
        assert info['solver']['unassigned_ids']==['c']
        waits = sorted(p['release_delay_s'] for p in info['planned_departures'].values())
        assert waits[1]-waits[0]>=40
        steps = compile_graph([{'id':'later','resident_ids':['a'],'release_delay_s':waits[1]}], at=25)
        assert steps[0]['not_before_seconds']==25+waits[1]
