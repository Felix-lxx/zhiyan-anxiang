from types import SimpleNamespace

from app.services.agent_preview import resident_batches


def test_preview_releases_second_escort_only_after_first_arrives():
    def simulation(drill, events, elapsed, **kwargs):
        people, helpers = [], []
        for pid in ('a', 'b'):
            event = next((e for e in events if pid in e.payload['resident_ids']), None)
            arrived = event is not None and elapsed >= event.elapsed_seconds + 10
            people.append({'id': pid, 'status': 'evacuated' if arrived else 'walking', 'assisted': arrived,
                           'assembly_arrived_at_seconds': event.elapsed_seconds + 10 if arrived else None})
            if event and not arrived:
                helpers.append({'resident_id': pid, 'state': 'escorting'})
        return {'residents': people, 'helpers': helpers}
    groups = [{'id': pid, 'resident_ids': [pid], 'action': 'priority_assist', 'exit': 'south'} for pid in ('a', 'b')]
    events, report = resident_batches(SimpleNamespace(simulation_state=simulation), None, None,
        {'elapsed_seconds': 0}, [], groups, [], 1, 25)
    assert [(e.payload['resident_ids'], e.elapsed_seconds) for e in events] == [(['a'], 0), (['b'], 10)]
    assert report['dispatched_groups'] == 2 and report['pending_groups'] == 0
    assert len({e.sequence for e in events}) == 2


def test_preview_does_not_invent_a_human_notification_to_release_a_household():
    notice = {'id': 'notice-h', 'kind': 'community.notice', 'household_id': 'h', 'resident_ids': []}
    group = {'id': 'escort', 'resident_ids': ['a'], 'action': 'priority_assist', 'exit': 'south', 'depends_on': ['notice-h']}
    data = {'elapsed_seconds': 0, 'simulation': {'community': {'households': [
        {'id': 'h', 'label': '301户', 'notification_state': 'sent', 'direct_contact_required': True}]}}}
    simulator = SimpleNamespace(simulation_state=lambda *a, **kw: {'residents': [{'id': 'a', 'status': 'waiting'}]})
    events, report = resident_batches(simulator, None, None, data, [], [group], [notice], 1, 25)
    assert events == [] and report['pending_groups'] == 1
