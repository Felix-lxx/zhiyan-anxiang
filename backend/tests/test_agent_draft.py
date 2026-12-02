from copy import deepcopy

from app.services.agent_draft import check_draft
from app.services.agent_task_graph import candidate_signature, distinct_candidates, validate_graph


def fixture():
    staff = [{'id': 's1', 'name': '值守员1'}, {'id': 's2', 'name': '值守员2'}]
    data = {'elapsed_seconds': 0, 'latest_event_sequence': 1, 'robot': {'state': 'idle'},
            'simulation': {'world': {'response_staff': staff, 'road_network': {'nodes': [{'id': 'parking'}]}},
                'residents': [{'id': 'a'}, {'id': 'b'}, {'id': 'c'}], 'vehicles': [{'id': 'firetruck-1'}],
                'environment': {'response_staff': [{**s, 'state': 'available'} for s in staff],
                                'hydrants': [{'id': 'water'}], 'indoor': {'doors': [{'id': 'door'}]}}}}
    scope = {'resident_ids': ['a', 'b', 'c'], 'priority_assist': True, 'robot_broadcast': True}
    groups = [{'id': str(index), 'label': '接应', 'resident_ids': [pid], 'exit': 'north', 'action': 'priority_assist'}
              for index, pid in enumerate(scope['resident_ids'])]
    candidate = {'id': 'c1', 'title': '接应方案', 'groups': groups,
                 'assignments': [{'id': pid, 'exit': 'north'} for pid in scope['resident_ids']]}
    return candidate, data, scope


def codes(result):
    return {e['code'] for e in result['errors']}


def test_three_escorts_use_two_real_staff_with_visible_dependency_contract():
    candidate, data, scope = fixture()
    before = deepcopy((candidate, data, scope))
    result = check_draft(candidate, data, scope)
    assert result['valid'], result['errors']
    assert result['resources'][0]['total'] == 2
    assert result['resources'][0]['minimum_batches'] == 2
    assert result['nodes'][2]['depends_on'] == ['0']
    assert (candidate, data, scope) == before


def test_unknown_actions_targets_and_duplicate_commands_are_rejected():
    candidate, data, scope = fixture()
    candidate['groups'][0].update(command_id='duplicate', action='teleport')
    candidate['groups'][1].update(command_id='duplicate', resident_ids=['foreign'])
    result = check_draft(candidate, data, scope)
    assert codes(result) >= {'DUPLICATE_COMMAND', 'UNSUPPORTED_ACTION', 'INVALID_RESIDENT_SCOPE', 'INCOMPLETE_SCOPE'}


def test_acceptance_is_not_completion_for_robot_arrival_or_exclusive_use():
    candidate, data, scope = fixture()
    candidate['groups'] += [
        {'id': 'move', 'label': '前往楼门', 'kind': 'robot.command', 'resident_ids': [],
         'arguments': {'command': 'move', 'x': 20, 'y': 30}},
        {'id': 'broadcast', 'label': '到位广播', 'kind': 'robot.command', 'resident_ids': [],
         'arguments': {'command': 'broadcast'}, 'target_position': {'x': 20, 'y': 30}, 'release_after': ['move']}]
    failed = check_draft(candidate, data, scope)
    assert codes(failed) >= {'ARRIVAL_DEPENDENCY', 'EXCLUSIVE_RESOURCE'}
    candidate['groups'][-1]['depends_on'] = ['move']
    assert check_draft(candidate, data, scope)['valid']


def test_pending_household_cannot_escape_receipt_gate_by_omitting_metadata():
    candidate, data, scope = fixture()
    data['simulation']['world']['model_manifest'] = {'orchestration': 'notice_gates_v1'}
    data['simulation']['community'] = {'households': [{'id': 'house', 'resident_ids': ['a'], 'notification_state': 'sent'}]}
    assert 'NOTICE_DEPENDENCY' in codes(check_draft(candidate, data, scope))
    candidate['groups'].append({'id': 'notice', 'label': '核实本户', 'kind': 'community.notice',
                                'household_id': 'house', 'resident_ids': []})
    candidate['groups'][0].update(notification_household_id='house', depends_on=['notice'])
    assert check_draft(candidate, data, scope)['valid']


def test_capacity_and_vehicle_targets_are_checked_without_simulating_receipts():
    candidate, data, scope = fixture()
    candidate['groups'] = [{'id': 'escort', 'label': '护送', 'resident_ids': ['a', 'b', 'c'],
                            'action': 'priority_assist', 'exit': 'north'},
        {'id': 'spray', 'label': '喷水', 'kind': 'vehicle.command', 'resident_ids': [],
         'arguments': {'command': 'spray', 'vehicle_id': 'firetruck-1', 'water_source_id': 'foreign'}}]
    assert codes(check_draft(candidate, data, scope)) >= {'STAFF_CAPACITY', 'UNKNOWN_WATER_SOURCE'}


def test_dedup_ignores_random_ids_but_preserves_completion_and_acceptance_semantics():
    original, _, _ = fixture()
    original['groups'] = [dict(original['groups'][0]), dict(original['groups'][1], depends_on=['0'])]
    renamed = deepcopy(original)
    renamed.update(id='c2', title='相同安排')
    renamed['groups'][0]['id'] = 'new-first'
    renamed['groups'][1].update(id='new-second', depends_on=['new-first'])
    assert candidate_signature(original) == candidate_signature(renamed)
    assert len(distinct_candidates([original, renamed])) == 1
    acceptance = deepcopy(renamed)
    acceptance['id'] = 'c3'
    acceptance['groups'][1].update(depends_on=[], release_after=['new-first'])
    assert candidate_signature(original) != candidate_signature(acceptance)


def test_forecast_and_action_must_agree_and_arrived_people_stay_out_of_revised_commands():
    candidate, data, scope = fixture()
    candidate['groups'][0]['exit'] = 'south'
    assert 'FORECAST_ACTION' in codes(check_draft(candidate, data, scope))
    candidate['groups'] = candidate['groups'][1:]
    candidate['assignments'] = candidate['assignments'][1:]
    data['simulation']['residents'][0]['status'] = 'evacuated'
    assert check_draft(candidate, data, scope)['valid']


def test_conditional_wave_inherits_completed_prerequisites_without_faking_parent_completion():
    candidate, data, scope = fixture()
    candidate['release_policy'] = {'requires_active_suppression': True}
    for step in candidate['groups']:
        step.update(depends_on=['spray'], release_condition='active_suppression', release_water_source_id='water')
    candidate['groups'] += [
        {'id': 'dispatch', 'label': '车辆到场', 'kind': 'vehicle.command', 'resident_ids': [],
         'arguments': {'command': 'dispatch', 'vehicle_id': 'firetruck-1', 'target_node_id': 'parking'}},
        {'id': 'spray', 'label': '喷水开始', 'kind': 'vehicle.command', 'resident_ids': [], 'depends_on': ['dispatch'],
         'arguments': {'command': 'spray', 'vehicle_id': 'firetruck-1', 'water_source_id': 'water'}},
        {'id': 'next-spray', 'label': '下一批核对喷水', 'kind': 'vehicle.command', 'resident_ids': [], 'release_after': ['0'],
         'arguments': {'command': 'spray', 'vehicle_id': 'firetruck-1', 'water_source_id': 'water'}}]
    result = check_draft(candidate, data, scope)
    assert result['valid'], result['errors']
    candidate['groups'][0]['depends_on'] = []
    invalid = check_draft(candidate, data, scope)
    assert codes(invalid) >= {'SUPPRESSION_DEPENDENCY', 'ARRIVAL_DEPENDENCY'}


def test_large_graph_is_iterative_and_malformed_graph_has_stable_errors():
    chain = [{'id': str(i), 'depends_on': [str(i - 1)] if i else []} for i in range(1500)]
    assert len(validate_graph(chain)) == 1500
    candidate, data, scope = fixture()
    candidate['groups'][0]['depends_on'] = 'bad-dependency'
    assert 'INVALID_NODE' in codes(check_draft(candidate, data, scope))


def test_non_scalar_object_identifiers_return_errors_instead_of_crashing_validation():
    candidate, data, scope = fixture()
    candidate['groups'].append({'id': 'bad-vehicle', 'label': '非法车辆对象', 'kind': 'vehicle.command',
        'resident_ids': [], 'arguments': {'command': 'spray', 'vehicle_id': ['foreign']}})
    assert 'INVALID_ARGUMENTS' in codes(check_draft(candidate, data, scope))
    candidate['groups'][-1] = {'id': 'bad-house', 'label': '非法住户对象', 'kind': 'community.notice',
                              'household_id': ['foreign'], 'resident_ids': []}
    assert 'INVALID_NODE' in codes(check_draft(candidate, data, scope))


def test_contract_digest_binds_command_arguments_not_only_display_labels():
    candidate, data, scope = fixture()
    data['simulation']['world']['road_network']['nodes'].append({'id': 'other-parking'})
    candidate['groups'].append({'id': 'dispatch', 'label': '车辆到场', 'kind': 'vehicle.command', 'resident_ids': [],
        'arguments': {'command': 'dispatch', 'vehicle_id': 'firetruck-1', 'target_node_id': 'parking'}})
    first = check_draft(candidate, data, scope)
    candidate['groups'][-1]['arguments']['target_node_id'] = 'other-parking'
    second = check_draft(candidate, data, scope)
    assert first['valid'] and second['valid']
    assert first['nodes'] == second['nodes']
    assert first['contract_hash'] != second['contract_hash']
