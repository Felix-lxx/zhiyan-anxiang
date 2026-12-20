"""Offline consistency checks for 智演安巷 report.json v1 (standard library only).

This compares a canonical digest and cross-references. It is neither proof of
authenticity nor a semantic judgement of a model response. No network access.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys


def digest(community, runs):
    evidence = []
    for source in runs:
        run = {k: v for k, v in source.items() if k not in ('analysis', 'review')}
        if run.get('evacuation') is None:
            run.pop('evacuation', None)
        evidence.append(run)
    basis = {'version': 1, 'community': community, 'runs': evidence}
    data = json.dumps(basis, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return sha256(data.encode('utf8')).hexdigest()


def _check_run(run, community, require_ai):
    sequence = run['event_sequence']
    events = run['events']
    if type(sequence) is not int or sequence != len(events):
        raise ValueError('末事件序号与事件总数不符')
    by_id = {}
    previous = (-1, 0)
    for event in events:
        seq, t = event['sequence'], event['seconds']
        if type(seq) is not int or not 1 <= seq <= sequence or seq in by_id:
            raise ValueError('事件号重复或越界')
        if type(t) not in (int, float) or not 0 <= t <= run['elapsed'] or (t, seq) < previous:
            raise ValueError('时间轴越界或乱序')
        previous = (t, seq)
        by_id[seq] = event
    for sample in (run.get('patrol') or {}).get('samples', []):
        event = by_id.get(sample['sequence'])
        if not event or event['kind'] != 'patrol.sampled' or event['seconds'] != sample['seconds']:
            raise ValueError('采样与事件的序号、类型或时间不一致')
    analysis = run.get('analysis') or {}
    if analysis.get('status') != 'ready':
        if require_ai:
            raise ValueError('AI 结论未就绪')
        return
    if analysis.get('source_sequence') != sequence or analysis.get('basis_sha256') != digest(community, [run]):
        raise ValueError('AI 引用的事件范围或单场摘要与本次导出不一致')
    facts = analysis.get('facts')
    findings = (analysis.get('review') or {}).get('findings')
    if not isinstance(facts, dict) or not isinstance(findings, list) or not findings:
        raise ValueError('AI 缺少分析或证据索引')
    for finding in findings:
        refs = finding.get('evidence')
        if not isinstance(refs, list) or not refs or not all(ref in facts for ref in refs):
            raise ValueError('AI 发现缺少有效证据引用')


def verify(report, require_ai=False):
    if report.get('schema_version') != 1 or not report.get('runs'):
        raise ValueError('仅支持含场次的 v1 报告 JSON')
    community, runs = report['community'], report['runs']
    actual = digest(community, runs)
    if actual != report.get('evidence_sha256'):
        raise ValueError('原始证据摘要不匹配')
    if report.get('report_id') != 'ZA-' + actual[:16].upper():
        raise ValueError('报告编号不匹配')
    for index, run in enumerate(runs, 1):
        try:
            _check_run(run, community, require_ai)
        except ValueError as exc:
            raise ValueError(f'第 {index} 场 · {exc}') from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description='离线核对报告证据、事件和 AI 引用，不验证文件来源或模型推断。')
    parser.add_argument('paths', type=Path, nargs='+', help='报告 JSON 或递归查找 ZA-*.json 的文件夹')
    parser.add_argument('--require-ai', action='store_true', help='要求每场均有已完成的专业结论')
    args = parser.parse_args(argv)
    failed = False
    for path in args.paths:
        files = sorted(path.rglob('ZA-*.json')) if path.is_dir() else [path]
        if not files:
            failed = True
            print(f'{path} · 找不到报告', file=sys.stderr)
        for file in files:
            try:
                data = json.loads(file.read_text('utf-8-sig'))
                verify(data, args.require_ai)
            except (KeyError, ValueError, TypeError, AttributeError, OSError, RecursionError) as exc:
                print(f'{file} · 核验失败 · {exc}', file=sys.stderr)
                failed = True
                continue
            ready = sum((r.get('analysis') or {}).get('status') == 'ready' for r in data['runs'])
            print(f"{data['report_id']} · 证据一致 · AI 就绪 {ready}/{len(data['runs'])} 场")
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
