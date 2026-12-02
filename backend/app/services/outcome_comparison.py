"""Compare frozen training conditions without recalculating historical results."""
import hashlib
import json

from sqlalchemy import select

from app.models.operations import DrillEvent
from app.models.training import DrillArchive
from app.services.exercise_world import frozen_world


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode()).hexdigest()


def comparison_basis(session, drill):
    world = frozen_world(session, drill)
    if not world:
        return None
    archive = session.scalar(select(DrillArchive).where(DrillArchive.drill_session_id == drill.id))
    branch = session.scalar(select(DrillEvent).where(
        DrillEvent.drill_session_id == drill.id, DrillEvent.event_type == 'drill.branched'))
    return {
        'parameters': world.get('parameters'),
        'models': world.get('model_manifest'),
        'engine': archive.payload.get('engine_revision') if archive else None,
        'space': _digest({key: world.get(key) for key in (
            'objects', 'road_network', 'spatial_network', 'indoor_environment')}),
        'population': _digest(world.get('residents')),
        'resources': _digest({key: world.get(key) for key in (
            'response_staff', 'water_resources', 'vehicles', 'robot_origin')}),
        'tasks': _digest(world.get('tasks')),
        'start': branch.payload if branch else None,
    }


def assess_comparability(baseline, candidate):
    if not baseline or not candidate:
        return {'status': 'unverified', 'differences': [],
                'notice': '历史记录缺少冻结条件，仅展示结果，无法确认同条件。'}
    labels = {'parameters': '场景参数、人数或训练模式', 'models': '模型与评分版本',
              'engine': '仿真计算修订', 'space': '空间、道路或门控初态',
              'population': '居民画像与起点', 'resources': '岗位、车辆或供水资源',
              'tasks': '责任任务配置', 'start': '演练起点与历史分支'}
    differences = [label for key, label in labels.items() if baseline[key] != candidate[key]]
    unknown = any(not basis.get('models') or not basis.get('engine') for basis in (baseline, candidate))
    status = 'different' if differences else 'unverified' if unknown else 'matched'
    return {'status': status, 'differences': differences,
            'notice': '冻结初始条件与模型一致；仍须结合现场注入、人工回执和结束条件解读，不能据数值直接归因。'
            if status == 'matched' else '冻结条件存在差异，以下只展示结果差值，不判定方案改善。'
            if status == 'different' else '历史模型或计算修订未完整记录，无法确认同条件，仅展示结果差值。'}
