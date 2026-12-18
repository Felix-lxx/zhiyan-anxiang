"""Deterministic scoring for frozen exercise worlds.

The score is derived only from persisted domain events and the authoritative
simulation projection.  Keeping the calculation outside the HTTP route makes
previews, final reports and agent forecasts use the same rubric.
"""
from __future__ import annotations

from typing import Any
from app.services.score_evidence import attach_result_evidence


def score_patrol(history, patrol):
    milestones = {event.event_type: event for event in history}
    detected = milestones.get('hazard.detected')
    resolved = milestones.get('hazard.resolved')
    last = milestones.get('patrol.sampled')
    applicable = patrol['state'] not in {'ready', 'undetermined'}

    def item(name, value, maximum, evidence, event):
        return {'name': name, 'score': value, 'max_score': maximum, 'evidence': evidence,
                'event_ids': [event.id] if event else [], **({'at_seconds': event.elapsed_seconds} if event else {})}

    coverage = f"已扫 {patrol['covered_m2']} / {patrol['eligible_m2']} 平方米" if last else '等待首次采样'
    details = [item('限时发现隐患', 55 if detected else 0, 55 if applicable else 0,
                    f"第 {detected.elapsed_seconds} 秒确认" if detected else '暂无确认记录', detected),
               item('人工核验回执', 30 if resolved else 0, 30 if detected else 0,
                    '已提交核验结果' if resolved else '等待核验结果', resolved),
               item('巡检证据完整性', 15 if last else 0, 15 if applicable else 0, coverage, last),
               item('疏散与灭火处置', 0, 0, '场内尚无火情处置记录', None)]
    maximum = sum(entry['max_score'] for entry in details)
    score = round(sum(entry['score'] for entry in details)/maximum*100) if maximum else 0
    recommendations = (['按已确认位置提交核查回执，保留责任岗位和处置结果。'] if detected and not resolved else
                       ['选择有明显遮挡的对照点并复训，保留同一路线和时限。'] if resolved else
                       ['回放采样覆盖，核对是否有可达的观察位和连续有效读数。'])
    return {'total_score': score, 'details': details, 'recommendations': recommendations}


def score_frozen_world(world: dict[str, Any], history: list[Any], simulation: dict[str, Any]) -> dict[str, Any]:
    summary = simulation["summary"]
    residents = simulation["residents"]
    completed = {event.payload.get("task_id"): event for event in history if event.event_type == "task.completed"}
    total = max(1, summary["total"])
    alarm = next((event for event in history if event.event_type == "robot.alarm_confirmed"), None)
    acknowledgement = next(
        (event for event in history if event.event_type == "participant.acknowledge" and alarm and event.elapsed_seconds >= alarm.elapsed_seconds),
        None,
    )
    tasks = world.get("tasks", [])
    timely = sum(
        task["id"] in completed
        and alarm is not None
        and completed[task["id"]].elapsed_seconds - alarm.elapsed_seconds <= task["deadline_seconds"]
        for task in tasks
    )
    late_tasks = []
    if alarm is not None:
        for task in tasks:
            done = completed.get(task['id'])
            deadline = alarm.elapsed_seconds + task['deadline_seconds']
            if done is not None and done.elapsed_seconds > deadline:
                late_tasks.append({'task_id': task['id'], 'title': task.get('title', task['id']),
                                   'deadline_seconds': deadline, 'completed_seconds': done.elapsed_seconds,
                                   'late_seconds': done.elapsed_seconds - deadline, 'event_id': done.id})
    vulnerable = [person for person in residents if person["vulnerable"]]
    arrivals = [
        person.get("assembly_arrived_at_seconds", person.get("evacuated_at_seconds"))
        for person in residents
        if person.get("status") == "evacuated"
    ]
    arrivals = [int(value) for value in arrivals if value is not None]
    all_arrived = summary['total'] > 0 and summary['evacuated'] == summary['total'] and len(arrivals) == summary['total']
    completion_seconds = max(arrivals) if all_arrived else None
    indoor = world.get("parameters", {}).get("fire_source_type") == "kitchen" or bool(world.get("indoor_environment"))
    target_seconds = max(120, total * 3) + (40 if indoor else 0)
    reference = world.get('scoring_reference') or {}
    reference_applied = reference.get('version') == 1 and not reference.get('unreachable_resident_ids')
    if reference_applied:
        target_seconds = max(1, int(reference['target_seconds']))
    evacuated_ratio = min(1.0, summary["evacuated"] / total)
    # Apply the same delay penalty to unfinished runs: leaving one person
    # behind must not earn more speed points than finally bringing them out.
    observed_seconds = (float(simulation['elapsed_seconds']) if simulation.get('elapsed_seconds') is not None
                        else max((float(event.elapsed_seconds) for event in history), default=0))
    observed_seconds = max([observed_seconds, *arrivals])
    efficiency_seconds = completion_seconds if all_arrived else observed_seconds
    delay = max(0, efficiency_seconds - target_seconds)
    available_speed = max(0, 6 - int((delay + 14) // 15))
    speed_score = round(available_speed * evacuated_ratio) if arrivals else 0
    average_queue = round(sum(float(person.get("queue_seconds", 0)) for person in residents) / total, 1)
    # A stationary population has no queue, but has not demonstrated efficiency.
    queue_score = round(evacuated_ratio * max(0, 4 - max(0, int(average_queue) - 10 + 9) // 10))
    arrival_evidence = (f'全员到达 {completion_seconds} 秒' if all_arrived else
                        f"疏散未完成（已到达 {summary['evacuated']}/{summary['total']} 人）")
    assisted_score = 10 if not vulnerable else round(
        10 * sum(person["status"] == "evacuated" and person.get("assisted") for person in vulnerable) / len(vulnerable)
    )

    criteria = [
        ("疏散与清点", round((15 * summary["evacuated"] + 10 * summary.get("counted", summary["evacuated"])) / total), 25,
         "participant.resident_counted" if world.get("schema_version", 2) >= 3 else "resident.command",
         f"已到达 {summary['evacuated']}/{total} 人；已核验 {summary.get('counted', summary['evacuated'])}/{total} 人"),
        ("烟气与失联控制", max(0, round(20 * (1 - (summary["smoke_exposed"] + summary["missing"]) / total))), 20,
         "resident.command", f"暴露 {summary['smoke_exposed']} 人；失联 {summary['missing']} 人"),
        ("按时核验处置", round(20 * timely / max(1, len(tasks))), 20, "task.completed",
         f"按时完成 {timely}/{len(tasks)} 项，超时完成仍留证但不计此项"),
        ("重点人员护送", assisted_score, 10, "resident.command",
         "本场无重点人员，本项不扣分" if not vulnerable else "只计算护送会合后的真实到达，不按下达指令次数计分"),
        ("感知与响应", (5 if alarm else 0) + (5 if acknowledgement and acknowledgement.elapsed_seconds - alarm.elapsed_seconds <= 30 else 0),
         10, "robot.alarm_confirmed", "连续采样确认后 30 秒内回执告警"),
        ("决策效率", speed_score + queue_score, 10, "resident.command",
         f"{arrival_evidence}（参考 {target_seconds} 秒）；人均排队 {average_queue} 秒"),
        ("演练完整性", 5 if any(event.event_type == "drill.ended" for event in history) else 0, 5,
         "drill.ended", "场次结束并冻结结果"),
    ]
    details = [
        {
            "name": name,
            "score": value,
            "max_score": maximum,
            "evidence": explanation,
            "event_ids": [event.id for event in history if event.event_type == kind],
            "at_seconds": next((event.elapsed_seconds for event in reversed(history) if event.event_type == kind), 0),
        }
        for name, value, maximum, kind, explanation in criteria
    ]
    attach_result_evidence(details, history, simulation)
    if late_tasks:
        task_detail = details[2]
        task_detail['late_tasks'] = late_tasks
    if world.get("outdoor_smoke_domain") == "exterior_v1":
        details[1]["evidence"] += "；本场为室外烟羽模型，暴露从进入室外通道累计，不模拟楼内渗透"
    if reference_applied:
        details[5]['evidence'] += '；参考时长来自冻结路网、楼梯速度与护送接近时间，不是全场预测'
    metrics = {
        "completion_seconds": completion_seconds,
        "target_seconds": target_seconds,
        "average_queue_seconds": average_queue,
        "evacuated": summary["evacuated"],
        "counted": summary.get("counted", summary["evacuated"]),
    }
    recommendations = [item["name"] + "：" + item["evidence"] for item in details if item["score"] < item["max_score"]]
    if details[1]["score"] < details[1]["max_score"] and details[1].get("occurrences"):
        first_exposure = next((item.get("at_seconds") for item in details[1]["occurrences"]
                               if item.get("kind") == "smoke_exposure" and item.get("at_seconds") is not None), None)
        if first_exposure is not None:
            if indoor:
                timing = (f"烟气控制时序：首名居民在 {first_exposure:.1f} 秒越过暴露阈值；"
                          "下一分支应比较更早关闭起火房门、切断燃气与分层放行，而不是只更换出口。")
            else:
                suppression = next((event for event in history if event.event_type == "vehicle.action_started"
                                    and event.payload.get("action") == "spray"), None)
                if suppression and suppression.elapsed_seconds > first_exposure:
                    delay = suppression.elapsed_seconds - first_exposure
                    timing = (f"烟气控制时序：首名居民在 {first_exposure:.1f} 秒越过暴露阈值，消防车在 "
                              f"{suppression.elapsed_seconds} 秒开始喷水，晚 {delay:.1f} 秒；下一分支应比较提前部署或压制后分批放行。")
                elif suppression:
                    timing = (f"烟气控制时序：消防车在 {suppression.elapsed_seconds} 秒开始喷水，但首名居民仍在 "
                              f"{first_exposure:.1f} 秒出现累计暴露；下一分支应比较压制后分批放行。")
                else:
                    timing = (f"烟气控制时序：首名居民在 {first_exposure:.1f} 秒越过暴露阈值，本场没有喷水压制证据；"
                              "下一分支应比较提前部署消防车或延后受烟羽影响楼栋放行。")
            recommendations = [item for item in recommendations if not item.startswith("烟气与失联控制：")]
            recommendations.insert(0, timing)
    report = {
        "version": 4,
        "total_score": sum(item["score"] for item in details),
        "details": details,
        "metrics": metrics,
        "recommendations": recommendations or ["本轮所有结果指标已达标，可调整扰动重新验证。"],
    }
    if world.get('scoring_policy', {}).get('version') == 5:
        from app.services.scoring_policy import apply_policy
        report = apply_policy(report, world, history, simulation)
    if late_tasks:
        timing = '，'.join(f"「{task['title']}」第 {task['completed_seconds']} 秒完成，"
                          f"截止第 {task['deadline_seconds']} 秒，超时 {task['late_seconds']} 秒" for task in late_tasks)
        details[2]['evidence'] += '。' + timing + '。'
    return report
