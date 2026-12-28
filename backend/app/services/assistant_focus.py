"""Resolve UI selection against the authorized snapshot, never client assertions."""
import re

from fastapi import HTTPException


def resolve_focus(data, selection):
    if not selection:
        return None
    kind, key = selection['kind'], selection.get('id')
    sim = data['simulation']
    candidates, type_label = [], kind
    if kind == 'resident':
        candidates, type_label = sim.get('residents', []), '居民'
    elif kind == 'road':
        candidates, type_label = sim.get('road_network', {}).get('edges', []), '道路'
    elif kind == 'object':
        indoor = sim.get('environment', {}).get('indoor') or {}
        devices = {device['id']: device for device in indoor.get('devices', [])}
        for layout in indoor.get('equipment_layouts', []):
            valve = layout.get('gas_valve')
            if valve and key and valve.get('id') == key and key in devices:
                state = devices[key].get('state')
                detail = {'closed': '已关闭，演练回执已核验', 'open': '打开，尚未核验关闭'}.get(state, '状态待核对')
                return {'kind': kind, 'id': key, 'label': valve['label'], 'type': 'gas_valve', 'detail': detail}
        candidates = [*sim.get('world', {}).get('objects', []), *sim.get('vehicles', []),
                      *indoor.get('doors', [])]
        type_label = '场景对象'
    elif kind == 'robot':
        robot = data.get('robot')
        if robot:
            return {'kind': kind, 'id': robot.get('id') or 'R-01', 'label': '巡检广播机器人', 'type': '机器人',
                    'detail': f"状态 {robot.get('state', '未知')}；{robot.get('reason') or '暂无回执'}"}
    elif kind == 'command':
        candidates, type_label = data.get('commands', []), '指令执行回执'
    elif kind == 'score':
        score = None if data.get('status') == 'replay' else data.get('score') or data.get('score_preview')
        return {'kind': kind, 'label': '规则评分', 'type': '服务端评分',
                'detail': f"本时刻得分 {score['total_score']}" if score else '本时刻没有可用评分，不能引用未来成绩'}
    elif kind == 'replay':
        return {'kind': kind, 'label': f"历史时刻 {data['elapsed_seconds']}秒", 'type': '只读历史快照',
                'detail': '依据指定时刻的快照，不引用后续现场结果'}
    item = next((item for item in candidates if key and item.get('id') == key), None)
    if item is None:
        raise HTTPException(422, '关注对象不属于本时刻场景或已不可用，请重新选择对象。')
    return {'kind': kind, 'id': key, 'label': str(item.get('label') or item.get('name') or key)[:200],
            'type': str(item.get('type') or item.get('kind') or type_label),
            'detail': str(item.get('reason') or item.get('last_location') or item.get('status') or item.get('state') or type_label)[:500]}


def retrieval_terms(question, selection, data):
    """Only clarify deictic questions. Never redirect an unrelated explicit query."""
    if not selection or not re.fullmatch(r'(?:这个|这条|这段|这里|当前|对象|它|他|她|该|道路|通道|人|设备|怎么|为什么|怎么办|处理|状态|情况|如何|了|呢|没动|不动|受阻|[？?。！!\s])+', question):
        return []
    kind, object_type = selection['kind'], selection.get('type')
    if kind == 'resident':
        person = next(p for p in data['simulation']['residents'] if p['id'] == selection['id'])
        return ['重点人员', '护送', '集合清点'] if person.get('vulnerable') else ['居民疏散', '集合清点']
    if kind == 'road':
        return ['通道堵塞', '路线调整']
    if kind == 'robot':
        return ['机器人', '到位广播', '任务核验']
    return {'gas_valve': ['厨房', '燃气阀', '任务核验'], 'fire_hydrant': ['消火栓', '水源', '供水'], 'charging_shed': ['充电棚', '断电'],
            'firetruck': ['消防车', '供水'], 'building': ['居民疏散', '房门'],
            'residential_door': ['房门', '控烟']}.get(object_type, [])
