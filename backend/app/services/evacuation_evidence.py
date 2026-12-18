"""Freeze scoped plan and observed movement evidence before the report is exported."""
from copy import deepcopy

from sqlalchemy import select

from app.models.agent import AgentRun


def candidate_evidence(candidate):
    return {
        'id': candidate['id'], 'title': candidate['title'], 'can_apply': candidate.get('can_apply', False),
        'forecast_at': candidate.get('forecast_at'), 'forecast_seconds': candidate.get('forecast_seconds'),
        'forecast': {key: candidate.get('metrics', {}).get(key)
                     for key in ('arrived', 'exposed', 'queue_seconds', 'unreachable', 'estimated_duration_s',
                                 'estimated_last_meeting_s', 'escort_post_seconds', 'cumulative_exposure', 'timing_basis')},
        'support': [label for key,label in [('vehicle_support', '消防车'), ('robot_support', '巡检车')]
                    if candidate.get(key)],
        'assignments': [{key: person.get(key) for key in ('id', 'exit', 'route_edge_ids')}
                        for person in candidate.get('assignments', [])],
    }


def freeze_evacuation(session, drill, simulation, events):
    world = simulation.get('world') or {}
    people = simulation.get('residents', [])
    if not world or not people:
        return None
    resident_ids = {person['id'] for person in people}
    helpers = {helper['resident_id']: helper for helper in simulation.get('helpers', [])
               if helper.get('purpose') != 'household_visit'}

    def reference(event):
        return {'sequence': event.sequence, 'seconds': event.elapsed_seconds}

    def observed_event(kind, matches):
        return next((reference(event) for event in events if event.event_type == kind and matches(event.payload)), None)

    road_names = {edge['id']: edge['name'] for edge in world.get('road_network', {}).get('edges', [])}
    residents = []
    for person in people:
        pid = person['id']
        helper = helpers.get(pid, {})
        advised = observed_event('participant.household_confirmed',
                                 lambda payload: payload.get('household_id') == person.get('household_id'))
        assigned = observed_event('resident.command', lambda payload: payload.get('action') == 'priority_assist'
                                  and pid in payload.get('resident_ids', []))
        rollcall = observed_event('participant.resident_counted', lambda payload: pid in payload.get('resident_ids', []))
        arrived_at = person.get('assembly_arrived_at_seconds')
        residents.append({
            'id': pid, 'label': person['label'], 'age': person.get('age'), 'floor': person.get('floor'),
            'staff_started_s': helper.get('started_at_seconds'), 'staff_arrived_s': helper.get('arrived_at_seconds'),
            'escorted_departure_s': person.get('escorted_departure_s'),
            'queue_seconds': person.get('queue_seconds'), 'travelled_m': person.get('travelled'),
            'walked_roads': [road_names[key] for key in person.get('walked_road_ids', []) if key in road_names],
            'building_exited_at_s': person.get('building_exited_at_seconds'),
            'exposure': person.get('smoke_exposure'),
            'household': person.get('household_label'), 'needs_assistance': person['vulnerable'],
            'notification': advised, 'assignment': assigned, 'staff': helper.get('staff_name'),
            'meet_seconds': helper.get('met_at_seconds'), 'arrived_seconds': arrived_at,
            'escorted': bool(person['assisted'] and helper.get('state') == 'completed' and arrived_at is not None),
            'assembly': person.get('exit') if arrived_at is not None else None,
            'rollcall': rollcall if person['counted'] else None,
        })
    plans = []
    for run in session.scalars(select(AgentRun).where(AgentRun.drill_session_id == drill.id).order_by(AgentRun.created_at, AgentRun.id)):
        if run.scope.get('resident_ids') and not resident_ids.intersection(run.scope['resident_ids']):
            continue
        revisions = [{'revision': item['revision'], 'candidates': deepcopy(item['comparison'])}
                     for item in run.evidence if 'comparison' in item]
        revisions.append({'revision': run.revision, 'candidates': [candidate_evidence(c) for c in run.candidates]})
        for revision in revisions:
            for candidate in revision['candidates']:
                for assignment in candidate['assignments']:
                    assignment['roads'] = [road_names[eid] for eid in assignment['route_edge_ids'] or [] if eid in road_names]
        plans.append({
            'id': run.id, 'status': run.status, 'revisions': revisions,
            'approvals': [{key: item['decision'].get(key) for key in ('revision', 'candidate_id', 'title', 'approved_at')}
                          for item in run.evidence if 'decision' in item],
        })
    return {
        'residents': residents, 'plans': plans,
        'roads': [{**reference(event), 'name': event.payload.get('blocked_edge_name')
                   or road_names.get(event.payload.get('blocked_edge_id')), 'kind': event.event_type}
                  for event in events if event.event_type in {'inject.channel_blocked', 'road.reopened'}],
    }
