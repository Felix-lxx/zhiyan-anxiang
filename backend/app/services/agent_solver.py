"""Optional interval CP-SAT scheduling over routes computed by the spatial engine."""
from collections import defaultdict
from math import ceil, dist
import heapq

from app.services.agent_allocation import route_profile


SLOT_S = 10
MIN_SLOTS = 18
MAX_SLOTS = 720
SOLVER_LIMIT_S = 1.0
DIAGNOSIS = {'unreachable':'路网不通', 'staff_shortage':'缺少接应岗位',
             'horizon_exceeded':'超出排程时域', 'resource_conflict':'通道或接应资源冲突',
             'solver_timeout':'求解到时，尚未证实可行', 'solver_error':'求解器未给出可用解'}


def approach_times(simulation, people, forbidden=()):
    """Free-flow lower bound from staff origins. Actual meetings require simulation."""
    spatial = simulation.get('spatial_network') or {}
    nodes = {n['id']:n for n in spatial.get('nodes', [])}
    outdoor = [n for n in nodes.values() if n['kind']=='outdoor']
    if not outdoor or not people:
        return {}
    adjacent = defaultdict(list)
    for e in spatial.get('edges', []):
        if e['id'] in forbidden or e.get('status')=='blocked' or e.get('geometry_blocked'):
            continue
        a, b = e['start_node_id'], e['end_node_id']
        cost = e.get('length',0)/(1.6*(.65 if e.get('kind')=='stairs' else 1))
        adjacent[a].append((b,cost))
        adjacent[b].append((a,cost))
    costs, queue = {}, []
    for staff in simulation.get('environment',{}).get('response_staff', []):
        if not staff.get('available',True) or staff.get('state')=='task' or staff.get('activity')=='household_visit':
            continue
        origin = staff.get('origin') or simulation['world']['robot_origin']
        last = next((h for h in reversed(simulation.get('helpers',[])) if h.get('staff_id')==staff['id']),None)
        start = (last or {}).get('node_id')
        if start not in nodes:
            start = min(outdoor,key=lambda n:dist((n['x'],n['y']),(origin['x'],origin['y'])))['id']
        costs[start] = 0
        heapq.heappush(queue,(0,start))
    while queue:
        cost, node = heapq.heappop(queue)
        if cost != costs[node]:
            continue
        for other, length in adjacent[node]:
            if cost+length < costs.get(other,float('inf')):
                costs[other] = cost+length
                heapq.heappush(queue,(cost+length,other))
    return {pid:ceil(costs[p['node_id']]) for pid,p in people.items() if p.get('node_id') in costs}


def optimize(routes, population, edges, ids, *, forbidden, needs_assist, staff, at, seed, approaches=None):
    import ortools
    from ortools.sat.python import cp_model

    if not ids:
        return [], []
    by_edge = {e['id']:e for e in edges}
    selected = set(ids)
    profiles, reasons, upper = {}, {}, {}
    for pid in sorted(ids):
        approach = ceil((approaches or {}).get(pid,20)/SLOT_S) if pid in needs_assist else 0
        profiles[pid] = {}
        for exit in ('north','south'):
            if exit in forbidden:
                continue
            info = route_profile(routes[exit][pid], population[pid], by_edge)
            if not info['reachable']:
                continue
            travel = max(1,ceil(info['travel']/SLOT_S))
            profiles[pid][exit] = (approach,travel,info)
        if not profiles[pid]:
            reasons[pid] = 'unreachable'
        elif pid in needs_assist and staff<=0:
            reasons[pid] = 'staff_shortage'
        elif min(a+t for a,t,_ in profiles[pid].values())>MAX_SLOTS:
            reasons[pid] = 'horizon_exceeded'
        else:
            upper[pid] = max(a+t for a,t,_ in profiles[pid].values() if a+t<=MAX_SLOTS)
    longest = max(upper.values(),default=0)
    escort_work = sum(v for k,v in upper.items() if k in needs_assist)
    horizon = min(MAX_SLOTS,max(MIN_SLOTS,longest+len(ids)+ceil(escort_work/max(1,staff))))
    model = cp_model.CpModel()
    finish = model.new_int_var(0,horizon,'last_arrival')
    wait = model.new_int_var(0,horizon,'longest_wait')
    slots, staff_slots, trips, missing = defaultdict(list), [], [], {}
    activity, exposure = [], []
    for pid in sorted(ids):
        missing[pid] = model.new_bool_var('unassigned:'+pid)
        options = [missing[pid]]
        if pid not in reasons:
            for exit,(approach,travel,info) in profiles[pid].items():
                duration = travel+approach
                if duration>horizon:
                    continue
                name = pid+':'+exit
                pick = model.new_bool_var(name)
                start = model.new_int_var(0,horizon-duration,'start:'+name)
                model.add(start==0).only_enforce_if(pick.Not())
                model.add(finish>=start+duration).only_enforce_if(pick)
                model.add(wait>=start)
                options.append(pick)
                if pid in needs_assist:
                    staff_slots.append(model.new_optional_fixed_size_interval_var(start,duration,pick,'escort:'+name))
                for index,eid in enumerate(info['edges']):
                    offset = approach+index*travel//max(1,len(info['edges']))
                    slots[eid].append(model.new_optional_fixed_size_interval_var(start+offset,1,pick,'pass:'+name+':'+eid))
                activity.append(start+duration*pick)
                exposure.append(round(10*info['smoke'])*pick)
                trips.append((pid,exit,pick,start,duration,approach))
        model.add_exactly_one(options)
    if staff_slots:
        model.add_cumulative(staff_slots,[1]*len(staff_slots),staff)
    peaks = []
    for eid,intervals in slots.items():
        edge = by_edge.get(eid,{})
        cap = max(1,int(edge.get('flow_capacity_per_second',.35)*SLOT_S))
        if edge.get('capacity_persons') is not None:
            cap = min(cap,max(0,int(edge['capacity_persons'])))
        external = sum(p.get('waiting_for_edge')==eid for k,p in population.items() if k not in selected)
        occupied = min(cap,external+int(edge.get('live_occupancy') or 0))
        demands = [1]*len(intervals)
        if occupied:
            intervals.append(model.new_fixed_size_interval_var(0,1,'live:'+eid))
            demands.append(occupied)
        peak = model.new_int_var(0,cap,'peak:'+eid)
        model.add_cumulative(intervals,demands,peak)
        peaks.append(peak)
    candidates, outcomes = [], []
    for rule,cost in [('cp_exposure',sum(exposure)*10+sum(activity)+finish*3+wait*4),
                      ('cp_congestion',sum(peaks)*4+sum(activity)+finish*4+wait*4+sum(exposure))]:
        bound = 1+(len(ids)+10)*horizon*101 + 4*len(ids)*len(peaks)
        model.minimize((len(ids)+1)*bound*sum(missing[p] for p in needs_assist if p in missing)
                       +bound*sum(missing.values())+cost)
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = SOLVER_LIMIT_S
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = seed & 2147483647
        status = solver.solve(model)
        receipt = {'engine':'OR-Tools CP-SAT','version':ortools.__version__,'status':solver.status_name(status),
                   'seed':seed,'slot_seconds':SLOT_S,'horizon_seconds':horizon*SLOT_S,'time_limit_seconds':SOLVER_LIMIT_S,
                   'wall_seconds':round(solver.wall_time,4),'observed_at':at,'covered':0,
                   'longest_trip_seconds':longest*SLOT_S,'escort_work_seconds':escort_work*SLOT_S,
                   'capacity':staff,'unassigned_reasons':dict(reasons)}
        outcomes.append(receipt)
        if status not in {cp_model.OPTIMAL,cp_model.FEASIBLE}:
            receipt['failure'] = 'solver_timeout' if status==cp_model.UNKNOWN else 'solver_error'
            receipt['unassigned_reasons'].update({k:receipt['failure'] for k in upper})
            continue
        plan = {pid:{'exit':exit,'release_delay_s':solver.value(start)*SLOT_S,
                     'approach_estimate_s':approach*SLOT_S,'arrival_estimate_s':at+(solver.value(start)+duration)*SLOT_S}
                for pid,exit,pick,start,duration,approach in trips if solver.boolean_value(pick)}
        receipt.update(covered=len(plan),unassigned_ids=sorted(selected-plan.keys()),objective=round(solver.objective_value))
        for pid in receipt['unassigned_ids']:
            receipt['unassigned_reasons'].setdefault(pid,'resource_conflict' if status==cp_model.OPTIMAL else 'solver_timeout')
        candidates.append(({pid:plan.get(pid,{}).get('exit') for pid in ids},{'rule':rule,
            'description':'按冻结路线、通道流量与接应岗位排程。按路段次序近似入段时隙，接应采用自由流估算，实际会合与到达以连续仿真为准。',
            'solver':receipt,'planned_departures':plan,'bottlenecks':[],'changed_residents':0,'same_allocation':False,'peak_risk':0}))
    return candidates,outcomes
