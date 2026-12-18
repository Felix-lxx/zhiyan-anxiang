"""Bounded CP-SAT route and release proposals over authoritative route previews."""

from collections import defaultdict
from math import ceil

from app.services.agent_allocation import route_profile


SLOT_S = 10
WINDOW_S = 180
SOLVER_LIMIT_S = 1.0


def optimize(routes, population, edges, ids, *, forbidden, needs_assist, staff, at, seed):
    import ortools
    from ortools.sat.python import cp_model

    if not ids:
        return [], []
    by_edge = {edge['id']: edge for edge in edges}
    selected = set(ids)
    profiles = {pid: {exit: route_profile(routes[exit][pid], population[pid], by_edge)
        for exit in ('north','south') if exit not in forbidden} for pid in ids}
    choices, missing, edge_slots, helper_slots = defaultdict(list), {}, defaultdict(list), []
    model = cp_model.CpModel()
    horizon = WINDOW_S//SLOT_S
    for pid in sorted(ids):
        missing[pid] = model.new_bool_var('unassigned:'+pid)
        for exit, info in profiles[pid].items():
            assisted = pid in needs_assist
            if not info['reachable'] or assisted and staff <= 0:
                continue
            travel = max(1, ceil(info['travel']/SLOT_S))
            # Initial routing can be longer than the local planning horizon.
            # Such residents are reported as unassigned, even on a valid route.
            approach = 2 if assisted else 0
            segment_ids = info['edges']
            for start in range(horizon - travel - approach + 1):
                pick = model.new_bool_var(f'{pid}:{exit}:{start}')
                choices[pid].append((exit,start,pick,travel+approach,info))
                if assisted:
                    helper_slots.append(model.new_optional_fixed_size_interval_var(start, travel+approach, pick, f'escort:{pid}:{exit}:{start}'))
                for index, eid in enumerate(segment_ids):
                    slot = start+approach+(index*travel//max(1,len(segment_ids)))
                    edge_slots[eid,slot].append(pick)
        model.add_exactly_one([missing[pid], *(pick for _,_,pick,_,_ in choices[pid])])
    if helper_slots:
        model.add_cumulative(helper_slots, [1]*len(helper_slots), staff)
    load_penalties = []
    for (eid,slot), picks in edge_slots.items():
        edge = by_edge.get(eid,{})
        demand = sum(picks)
        flow = max(1, int(edge.get('flow_capacity_per_second', .35)*SLOT_S))
        standing = sum(1 for pid,p in population.items() if pid not in selected and p.get('waiting_for_edge')==eid) if slot==0 else 0
        cap = max(0,flow-standing)
        current = max(0, int(edge.get('live_occupancy') or 0)) if slot==0 else 0
        if edge.get('capacity_persons') is not None:
            cap = min(cap,max(0,int(edge['capacity_persons'])-current))
        model.add(demand<=cap)
        load = model.new_int_var(0,cap,f'load:{eid}:{slot}')
        model.add(load==demand)
        squared = model.new_int_var(0,cap*cap,f'concentration:{eid}:{slot}')
        model.add_multiplication_equality(squared,[load,load])
        load_penalties.append(squared)
    trips = [(pid, exit, start, pick, travel, info) for pid in choices for exit,start,pick,travel,info in choices[pid]]
    activity = sum((start+travel)*pick for _,_,start,pick,travel,_ in trips)
    exposure = sum(round(10*info['smoke'])*pick for _,_,_,pick,_,info in trips)
    wait = model.new_int_var(0,horizon,'longest_wait')
    finish = model.new_int_var(0,horizon,'last_arrival')
    for _,_,start,pick,travel,_ in trips:
        model.add(wait>=start).only_enforce_if(pick)
        model.add(finish>=start+travel).only_enforce_if(pick)
    candidates, outcomes = [], []
    for rule, cost in [('cp_exposure',exposure*10+activity+finish*3+wait*4),
                       ('cp_congestion',sum(load_penalties)*4+activity+finish*4+wait*4+exposure)]:
        # Protect coverage first. Only compare cost while the two unassigned
        # counts are identical; the maximum bounded cost is covered by weights.
        bound = (len(ids)+1)*(max(1,len(edges))+1)*100000
        model.minimize((len(ids)+1)*bound*sum(missing[p] for p in needs_assist)+bound*sum(missing.values())+cost)
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = SOLVER_LIMIT_S
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = seed & 2147483647
        status = solver.solve(model)
        receipt = {'engine':'OR-Tools CP-SAT','version':ortools.__version__,'status':solver.status_name(status),
                   'seed':seed,'slot_seconds':SLOT_S,'horizon_seconds':WINDOW_S,'time_limit_seconds':SOLVER_LIMIT_S,
                   'wall_seconds':round(solver.wall_time,4),'observed_at':at,'covered':0}
        outcomes.append(receipt)
        if status not in {cp_model.OPTIMAL,cp_model.FEASIBLE}:
            continue
        plan = {pid:{'exit':exit,'release_delay_s':start*SLOT_S,'arrival_estimate_s':at+(start+travel)*SLOT_S}
                for pid,exit,start,pick,travel,_ in trips if solver.boolean_value(pick)}
        receipt.update(covered=len(plan),unassigned_ids=sorted(set(ids)-plan.keys()),objective=round(solver.objective_value))
        candidates.append(({pid:plan.get(pid,{}).get('exit') for pid in ids},{'rule':rule,
            'description':'按冻结路线、通道流量与护送岗位计算放行批次。预计时刻须经连续空间与实际回执复核。',
            'solver':receipt,'planned_departures':plan,'bottlenecks':[],'changed_residents':0,'same_allocation':False,'peak_risk':0}))
    return candidates,outcomes
