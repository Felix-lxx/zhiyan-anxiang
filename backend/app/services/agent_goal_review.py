"""Review a goal without pausing time, reserving resources or creating a plan."""
from hashlib import sha256
import json
import re

from fastapi import HTTPException

from app.services.agent_contract import OBJECTIVES, validate_goal_capabilities
from app.services.community_priorities import responsibility_view


def normalized_request(request):
    """Recognize explicit broadcast intent; never let text silently lose an action."""
    broadcast = request.robot_broadcast
    for clause in re.split(r'[，,。；;！？!?\n]', request.goal):
        if re.search(r'机器人.{0,12}广播|广播机器人', clause):
            negative = r'(?:不要|无需|不需要|不安排|禁止|暂不|不用)'
            broadcast = not bool(re.search(negative + r'.{0,2}(?:机器人|广播机器人)|机器人.{0,3}' + negative + r'.{0,4}广播', clause))
    return request.model_copy(update={'robot_broadcast': broadcast})


def review_goal(data, request, interpretation):
    from app.services.agent_workflow import resolve_scope

    validate_goal_capabilities(request.goal)
    if not any(word in request.goal for word in ('疏散', '撤离', '分流', '护送')):
        raise HTTPException(422, '目标计划请明确疏散或接应对象；一般问题使用场景对话。')
    normalized = normalized_request(request)
    if request.building_id and interpretation.get('building_id') and request.building_id != interpretation['building_id']:
        raise HTTPException(422, '目标文字与所选楼栋不一致，请修改文字或范围后重新核对。')
    scope = resolve_scope(data, normalized, interpretation)
    scope['include_case_tasks'] = normalized.include_case_tasks
    selected = set(scope['resident_ids'])
    people = [p for p in data['simulation']['residents'] if p['id'] in selected]
    task_ids = sorted(t['id'] for t in data.get('tasks', [])) if normalized.include_case_tasks else []
    contract = {'version': 1, 'scene_version_id': scope['scene_version_id'],
                'resident_ids': sorted(selected), 'building_id': scope['building_id'],
                'floors': scope['floors'], 'objective': scope['objective'],
                'forbidden_exits': scope['forbidden_exits'], 'priority_assist': scope['priority_assist'],
                'robot_broadcast': normalized.robot_broadcast, 'exit_preference': scope['exit_preference'],
                'vehicle_suppression': scope.get('vehicle_suppression', False),
                'vehicle_suppression_forbidden': scope.get('vehicle_suppression_forbidden', False),
                'include_case_tasks': normalized.include_case_tasks, 'task_ids': task_ids,
                'completion': scope['completion']}
    contract.update(forbidden_edge_ids=scope['forbidden_edge_ids'], reported_smoke_exits=scope['reported_smoke_exits'],
                    road_assumption=scope['road_assumption'])
    if normalized.auto_replan:
        contract['auto_replan'] = True
    contract.update(household_ids=scope['household_ids'], priority_household_ids=scope['priority_household_ids'])
    # A confirmation fingerprint is not an authorization credential. All scope,
    # access and command checks still run again when a plan is created/approved.
    digest = sha256(json.dumps({'goal': request.goal, 'contract': contract}, sort_keys=True,
                             ensure_ascii=False).encode()).hexdigest()
    warnings = []
    if scope['forbidden_edge_ids'] or scope['forbidden_exits']:
        warnings.append('假设或文字禁行只约束本计划。现场封路与复通请在路网操作中单独确认。')
    if scope['reported_smoke_exits']:
        labels = '、'.join('南门' if e=='south' else '北门' for e in scope['reported_smoke_exits'])
        warnings.append(labels+'附近报告有烟，尚未作为实测烟气写入环境。请复核该出口的可用性和现场风险。')
    if any(p.get('vulnerable') for p in people) and not scope['priority_assist']:
        warnings.append('范围内存在重点人员，但本计划未安排护送；请确认其行动条件或启用护送。')
    children=sum('child' in p.get('traits',[]) for p in people)
    elderly=sum(p.get('age',0)>=60 for p in people)
    if children:
        warnings.append(f'选中 {children} 位未成年人，按本场模型占用陪同岗位，与行动受限分别计数。')
    if elderly:
        mobility=sum(p.get('age',0)>=60 and 'mobility' in p.get('traits',[]) for p in people)
        warnings.append(f'有年龄记录的老人 {elderly} 位，其中 {mobility} 位行动受限。请核对文字描述与本场记录。')
    if normalized.robot_broadcast != request.robot_broadcast:
        warnings.append('已按目标文字识别机器人广播要求，请核对下方动作范围。')
    if re.search(r'(?:优先|先).{0,16}(?:层|户|楼)', request.goal):
        warnings.append('已确认优先住户参与排序，通知与岗位条件仍优先核对。' if scope['priority_household_ids'] else
                        '楼层约束限定目标范围；需要优先接应的住户请在住户选择中确认，未确认时仍按火层、风险与资源规则编排。')
    gaps = responsibility_view(data, scope['resident_ids'])
    if gaps['counts']['unconfirmed']:
        warnings.append(f"范围内 {gaps['counts']['unconfirmed']} 户尚未确认收到；计划只能等待实际回执，电话与到户核查由参演人员安排。")
    if not normalized.include_case_tasks:
        warnings.append('本计划未纳入案例责任任务；断气、断电和任务核验仍需单独处理。')
    if scope.get('vehicle_suppression'):
        warnings.append('压制后放行仍等待车辆真实到位、有效供水与喷水事件。')
    return {'version': 1, 'fingerprint': digest, 'at_seconds': data['elapsed_seconds'],
            'event_sequence': data['latest_event_sequence'], 'scope': scope, 'contract': contract,
            'summary': {'total': len(people), 'priority': sum(bool(p.get('vulnerable')) for p in people),
                        'building_name': scope['building_name'], 'objective_label': OBJECTIVES[scope['objective']]},
            'warnings': warnings, 'responsibilities': gaps,
            'notice': '仅核对目标范围，不暂停、不派遣、不确认住户回执。生成方案时重新校验，实际行动仍需批准。'}
