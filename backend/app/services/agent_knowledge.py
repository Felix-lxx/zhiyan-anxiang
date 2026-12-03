"""Task-scoped retrieval over the existing published, permission-filtered corpus."""
from copy import deepcopy
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.services.knowledge_applicability import assessment


class TaskKnowledgeQuery(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    query: str = Field(min_length=2, max_length=300)
    target_kind: Literal['household', 'task']
    target_id: str = Field(min_length=1, max_length=180)


def targets(proposal):
    houses = (proposal.get('responsibilities') or {}).get('households', [])
    tasks = (proposal.get('task_graph') or {}).get('case_tasks', []) if proposal.get('scope', {}).get('include_case_tasks') else []
    return ([{'kind': 'household', 'id': h['id'], 'label': h['label']} for h in houses[:100]]
            + [{'kind': 'task', 'id': t['id'], 'label': t['label']}
               for t in tasks[:100]])


def resolve_target(data, scope, request):
    """Resolve IDs only from this scene and the approved planning scope."""
    if request.target_kind == 'household':
        selected = set(scope['resident_ids'])
        house = next((h for h in (data['simulation'].get('community') or {}).get('households', [])
                      if h['id'] == request.target_id and selected.intersection(h.get('resident_ids', []))), None)
        if house is None:
            raise ValueError('UNKNOWN_TARGET：住户不属于本次目标范围。')
        terms = ['住户', '通知', '接应']
        if house.get('direct_contact_required'):
            terms += ['直接联系', '到户核查']
        label = house.get('label', house['id'])
    else:
        task = next((t for t in data.get('tasks', []) if t['id'] == request.target_id), None)
        if task is None or not scope.get('include_case_tasks'):
            raise ValueError('UNKNOWN_TARGET：任务不属于本次责任范围。')
        label = task.get('title', task['id'])
        terms = [{'gas_off': '燃气切断', 'power_off': '切断电源', 'broadcast': '广播通知',
                  'escort': '重点人员护送', 'rollcall': '集合清点', 'close_door': '房门控烟'}
                 .get(task.get('kind'), label)]
    return {'kind': request.target_kind, 'id': request.target_id, 'label': label}, terms


def merge_retrieval(knowledge, result, request):
    """Stable plan-wide citation IDs; each source retains its own retrieval mapping."""
    merged = deepcopy(knowledge)
    if len(merged.get('searches', [])) >= 8:
        raise ValueError('EVIDENCE_LIMIT：本版计划的对象检索已达上限，请重新比较。')
    hits = merged.setdefault('hits', [])
    index = {(h.get('version_id'), h.get('chunk_id'), h.get('content_hash')): h
             for h in hits if h.get('chunk_id')}
    next_id = max((int(h['id'][1:]) for h in hits if h.get('id', '').startswith('K')
                   and h['id'][1:].isdigit()), default=0)
    citation_map = {}
    for source in result.get('hits', []):
        key = (source['version_id'], source['chunk_id'], source['content_hash'])
        existing = index.get(key)
        if existing is None:
            if len(hits) >= 20:
                raise ValueError('EVIDENCE_LIMIT：本版计划的引用已达上限，请缩小问题范围。')
            next_id += 1
            existing = {**deepcopy(source), 'id': f'K{next_id}'}
            index[key] = existing
            hits.append(existing)
        citation_map[source['id']] = existing['id']
    search = {'query': request.query, 'target': result['target'],
              'at_seconds': result['at_seconds'], 'event_sequence': result['event_sequence'],
              'retrieval_id': result['retrieval_id'], 'retrieved_at': result['retrieved_at'],
              'method': result['method'], 'notice': result['notice'],
              'citation_ids': list(dict.fromkeys(citation_map.values())), 'citation_map': citation_map,
              'support_notice': '命中资料供该对象的安排参考；检索命中不等于原文已证明建议，执行条件仍需工具核对。'}
    merged.setdefault('searches', []).append(search)
    merged['assessment'] = assessment(hits)
    return merged, search
