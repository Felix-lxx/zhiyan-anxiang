"""Optional deep review of numeric candidates. This module cannot create or approve a route."""
import json
import re
import time

from app.services import review_model
from app.services.review_facts import number

FIELDS = {
    'estimated_duration_s': '预计历时秒', 'estimated_last_meeting_s': '末次接应秒',
    'arrived': '窗口内到场人数', 'exposed': '窗口内暴露超阈人数', 'queue_seconds': '窗口内排队人秒',
    'unreachable': '不可达人数', 'cumulative_exposure': '累计暴露量', 'escort_post_seconds': '接应占岗人秒',
}
PROMPT = """你是社区教学演练的独立评审。请按目标比较已通过仿真校验的备选方案。
找出有实际决策价值的差异或容易误读的数字，说明选择理由、代价和下一步要核实的风险。
注意预演窗口与预计全程历时口径不同。若无法区分，请明确说明，保留领域排序的首选。若只有一项，请如实说明。
只能给出建议，不得声称已批准、已下达或已完成。输出严格 JSON，只有 option 和 analysis 两键。
option 为给定字母编号。analysis 为一段不超过二百字的中文纯文本，若提到方案，用其字母。数字只引用原值，不能另算或取整。"""


def compare(proposal, report, settings):
    valid = [c for c in proposal['candidates'] if c.get('can_apply') and
             (c.get('draft_validation') or {}).get('valid', True)]
    if not valid:
        raise ValueError('无可比较的已校验方案')
    choices = {chr(65+i): c for i, c in enumerate(valid)}
    metrics = {}
    for key, c in choices.items():
        values = c.get('metrics', {})
        data = {label: values[k] for k, label in FIELDS.items() if number(values.get(k))}
        if number(c.get('forecast_seconds')):
            data['预演窗口秒'] = c['forecast_seconds']
        for field, label in [('capacity', '可用岗位'), ('required', '需接应人数'), ('waves', '分批次数')]:
            qty = (c.get('assist_resource') or {}).get(field)
            if number(qty):
                data[label] = qty
        metrics[key] = data
    preferred = next((k for k, c in choices.items() if c['id'] == report.get('recommended_candidate_id')), None)
    body = {'objective': report['objective_label'], 'candidates': metrics, 'preferred': preferred}
    messages = [{'role': 'system', 'content': PROMPT},
                {'role': 'user', 'content': json.dumps(body, ensure_ascii=False)}]
    t0 = time.monotonic()
    budget = min(32, settings.assistant_timeout_seconds)
    response = review_model.generate_deep(settings.model_copy(update={'assistant_timeout_seconds': budget}), messages)
    value = review_model.parse_json(response)
    if not isinstance(value, dict) or set(value) != {'option', 'analysis'} or not isinstance(value['option'], str):
        raise ValueError('不是候选比较')
    key = value['option']
    if key not in choices:
        raise ValueError('只能选择本版本已校验方案')
    facts = {k: {'values': m} for k, m in metrics.items()}
    analysis = review_model.checked_text(value['analysis'], 400, facts, facts)
    mapped = '、'.join(k + ' 为「' + item['title'] + '」' for k, item in choices.items())
    model = response.upstream_model or settings.assistant_model_for('deep')
    if not re.fullmatch(r'[\w./:+-]{1,128}', model):
        raise ValueError('无法识别模型名称')
    receipt = {'model': model, 'revision': None, 'elapsed_ms': round((time.monotonic()-t0)*1000)}
    report.update(mode='deep_comparison', model_receipt=receipt, recommended_candidate_id=choices[key]['id'],
                  explanation=f'{mapped}。{analysis}', notice=f"深度模型建议复核「{choices[key]['title']}」，等待人工批准。")
    report.setdefault('trace', []).append({'tool': 'compare_candidates', 'label': '匿名指标深度比较',
        'status': 'completed', 'summary': report['notice'], 'round': 1})
    return report
