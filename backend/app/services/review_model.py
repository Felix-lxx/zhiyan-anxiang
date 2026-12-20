"""Generate a new, cited report without feeding the provider a preferred conclusion."""
import json
import re
from decimal import Decimal
from threading import Event
from unicodedata import normalize

import httpx

from app.services.assistant_stream import stream_request
from app.services.scene_assistant import model_request, send_model_request


INSTRUCTIONS = """你是社区应急教学演练的独立复盘分析师。只阅读本场冻结的模拟数据，写给负责下一轮演练设计的人。
从本场记录出发，独立选择对下一轮决策影响最大的问题。开篇直接写明你从数据中发现了什么，哪些不同来源的证据支持或质疑这个发现。考虑替代解释，说明怎样用最少的改动检验判断，选取可与本场基线量化比较的指标，观察什么结果会推翻它。明确本场评价范围，不适用的项目不要列为缺陷。若证据薄弱，直接写最关键的未知量。无需凑数，避免逐项汇报、套话和重复。
原场是模拟回放。预估是当时的预测。对照是条件改变后的计算，只支持它实际比较的范围。分清三者，避免把相关性写成因果。不可臆测人员动机、地点或设备故障，不提供现场救援指令，不引入模型外常识数值或标准。
直接输出一个 JSON 对象，无 Markdown。键为 title（本场判断标题），lead（一段核心判断），findings（按价值排序的分析数组），decision（具体的下轮取舍及理由），limits（最重要的边界）。
每项分析包含 title、analysis（一段连贯论证）、evidence（支撑本项所有数字的事实编号字符串数组）、check（一句可证伪的试验）。每项需有来源。所有值为中文纯文本，数组除外。
请简练，全文约四百至七百字，标题不超过三十字。数字只用资料中的原值，阿拉伯数字，不新算、不取整、不加千分位。不要把编号写进正文。时间戳均为从开场起计的模拟秒，等待总量单位为人秒。每个间隔是两个时间戳之差，可能包含行进、等待和记录延迟，不代表纯操作耗时或失误。请勿将数字单位、统计对象混用。不重复建议已经做过且条件完全相同的对照。"""


class InvalidReview(ValueError):
    """Only safe local error messages may be sent back for correction."""


_FORBIDDEN = re.compile(
    r'[<>\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069\[\]{}|#' + chr(96)
    + r']|://|www\.|(?:sk-|Bearer\s|javascript:|data:|@)|\bF\d{2,}\b', re.I)
_NUMBER = re.compile(r'\d+(?:\.\d+)?')


def checked_text(value, max_len, facts, ids):
    if not isinstance(value, str) or not value.strip() or len(value) > max_len:
        raise InvalidReview('请输出简短、非空的中文正文和标题。')
    value = value.strip()
    plain = normalize('NFKC', value)
    if _FORBIDDEN.search(plain):
        raise InvalidReview('请去掉正文里的编号、链接、标记和控制字符。')
    numbers = {abs(Decimal(str(number))) for key in ids for number in facts[key]['values'].values()
               if type(number) in (float, int)}
    for n in _NUMBER.findall(plain):
        if Decimal(n) not in numbers:
            sources = [k for k, f in facts.items() if any(type(v) in (float, int) and
                       abs(Decimal(str(v))) == Decimal(n) for v in f['values'].values())]
            issue = f'数字 {n[:15]} 的来源需包含 {"、".join(sources)} 中的对应事实。' if sources else (
                f'请删去无原值支持的数字 {n[:15]}，改为定性表述。')
            raise InvalidReview(issue + '请逐项检查引用，勿新增数值。')
    return value


def checked_review(data, facts):
    if not isinstance(data, dict) or not isinstance(data.get('findings'), list) or not 1 <= len(data['findings']) <= 6:
        raise InvalidReview('需要包含 findings 分析数组的 JSON 对象。')
    entries = []
    for finding in data['findings']:
        ids = finding.get('evidence') if isinstance(finding, dict) else None
        if not isinstance(ids, list) or not ids or any(not isinstance(i, str) or i not in facts for i in ids):
            raise InvalidReview('请为每一项填写有效的 evidence 编号数组。')
        entries.append({'title': checked_text(finding.get('title'), 60, facts, ids),
                        'analysis': checked_text(finding.get('analysis'), 540, facts, ids),
                        'evidence': list(dict.fromkeys(ids)),
                        'check': checked_text(finding.get('check'), 260, facts, ids)})
    return {'title': checked_text(data.get('title'), 65, facts, facts),
            'lead': checked_text(data.get('lead'), 440, facts, facts), 'findings': entries,
            'decision': checked_text(data.get('decision'), 400, facts, facts),
            'limits': checked_text(data.get('limits'), 300, facts, facts)}


def parse_json(text):
    body = re.fullmatch(r'\s*' + chr(96) * 3 + r'(?:json)?\s*(.*?)\s*' + chr(96) * 3 + r'\s*', text, re.S | re.I)
    try:
        return json.loads(body.group(1) if body else text)
    except (ValueError, TypeError):
        raise InvalidReview('请严格输出合法 JSON，不要前后说明。') from None


def generate_deep(settings, messages):
    path, headers, body = model_request(settings, '', [], {'residents': []}, answer_mode='deep')
    body['messages'] = messages
    if settings.assistant_provider == 'ollama':
        body['options']['num_predict'] = 3000
        body['format'] = 'json'
    else:
        body['max_tokens'] = 3000
    try:
        return stream_request(settings, path, headers.copy(), {**body, 'stream': True},
                              lambda *_: None, Event(), answer_mode='deep')
    except (httpx.RemoteProtocolError, httpx.ReadError, ValueError):
        # Some compatible providers only support non-streaming completions.
        # Discard any partial text, and require a new, complete response.
        return send_model_request(settings, path, {**headers, 'Accept-Encoding': 'identity'}, body)


def infer(settings, facts):
    messages = [{'role': 'system', 'content': INSTRUCTIONS},
                {'role': 'user', 'content': json.dumps(facts, ensure_ascii=False, separators=(',', ':'))}]
    for attempt in range(2):
        try:
            response = generate_deep(settings, messages)
            return checked_review(parse_json(response), facts), response.upstream_model
        except (httpx.RemoteProtocolError, httpx.ReadError):
            if attempt:
                raise
        except InvalidReview as exc:
            if attempt:
                raise
            messages.append({'role': 'user', 'content': '请按以下核验意见重新撰写。' + str(exc)})
