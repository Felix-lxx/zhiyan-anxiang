"""Resolve text restrictions against this drill. Never mutate field road status here."""
import re

from fastapi import HTTPException


EXIT = re.compile(r'([南北])(?:门|侧出口|出口)')
CLOSE = re.compile(r'封禁|封闭|封锁|封堵|被封|关闭|堵塞|阻断|占用|堵住|不可(?:用|通行)|无法通行|禁行|禁止通行|不通')
BEFORE = re.compile(r'(?:禁止|禁用|不允许|不准|不要|不从|不走|不使用|避开|不得|封闭|封锁|封禁|关闭|绕开|停用)(?:再|经由|经过|使用|从|经|走|由|通行|通过|选择|往|向|前往|去|的|掉)*$')
NOT_CLOSED = re.compile(r'不(?:要|用|必|得|再|能)?(?:封禁|封闭|封锁|封堵|封|关闭|禁止|禁用)|未(?:被)?(?:封|关|堵|占)|解除封锁|恢复通行|取消封禁')
CLAUSE = re.compile(r'[，,。；;！？!?\n]|但是|同时|然后|并且|改为')


def parse_roads(goal):
    forbidden, preferred, risks, roads = set(), set(), set(), []
    for clause in CLAUSE.split(re.sub(r'\s+', '', goal)):
        mentions = list(EXIT.finditer(clause))
        for i, match in enumerate(mentions):
            side = 'south' if match[1] == '南' else 'north'
            left = clause[mentions[i-1].end() if i else 0:match.start()]
            right = clause[match.end():mentions[i+1].start() if i+1<len(mentions) else None]
            if re.search(r'(?:附近|周边|一带|处|有|出现|发现|存在|弥漫|大量|浓)*烟[雾气]?', right):
                risks.add(side)
            if NOT_CLOSED.search(left[-5:]) or NOT_CLOSED.search(right):
                continue
            if BEFORE.search(left) or CLOSE.search(right):
                forbidden.add(side)
            elif re.search(r'(?:优先|通过|走|从|选择|经由|向|前往|使用|经|由)$',left) or re.match('优先|疏散|撤离',right):
                preferred.add(side)
        if (CLOSE.search(clause) or BEFORE.search(re.split('消防通道|道路|通道',clause)[0])) and not NOT_CLOSED.search(clause):
            if re.search(r'消防通道|道路|通道|主通道|回路|连接路|巷道',clause):
                roads.append(clause)
    preferred -= forbidden | risks
    return dict(forbidden=sorted(forbidden), preference=next(iter(preferred)) if len(preferred)==1 else 'balanced',
                smoke_exits=sorted(risks), clauses=roads, hypothetical=bool(re.search('假设|假如|如果|模拟|假定',goal)))


def bind_roads(data, request):
    facts = parse_roads(request.goal)
    edges = data['simulation']['road_network']['edges']
    by_id = {e['id']:e for e in edges}
    ids = set(getattr(request, 'forbidden_edge_ids', []))
    if ids - by_id.keys():
        raise HTTPException(422,'禁行路段不属于本场冻结路网，请重新选路。')
    for clause in facts['clauses']:
        hits = {e['id'] for e in edges if e.get('name') and re.sub(r'\s+','',e['name']) in clause}
        if not hits:
            direction = EXIT.search(clause)
            if direction:
                hits = {e['id'] for e in edges if direction[1]+'门' in e['name']}
        if len(hits)==1:
            ids.update(hits)
        elif not ids or (hits and not hits.intersection(ids)):
            raise HTTPException(422,'无法唯一定位封禁道路，请在目标范围选择具体禁行路段，再核对目标。')
    return {'forbidden_edge_ids':sorted(ids),
            'road_constraints':[{'id':k,'name':by_id[k]['name'],'status':by_id[k]['status']} for k in sorted(ids)],
            'text_forbidden_exits':facts['forbidden'], 'reported_smoke_exits':facts['smoke_exits'],
            'road_assumption':'hypothesis' if facts['hypothetical'] else 'planning_only'}


def road_options(data):
    return [{key:edge[key] for key in ('id','name','status')} for edge in
            data['simulation'].get('road_network',{}).get('edges', [])]
