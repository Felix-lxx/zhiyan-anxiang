"""Copy a frozen SQLite backup into an empty, initialized MySQL database."""

import argparse
from datetime import UTC, datetime
import json
from math import isclose
from pathlib import Path
import sqlite3

from sqlalchemy import JSON, create_engine, func, inspect, select

from app.core.database import Base, engine, initialize_schema


def normalize(row):
    return tuple(
        (value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)).isoformat()
        if isinstance(value, datetime) else value for value in row
    )


def same_json(left, right):
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(same_json(value, right[key]) for key, value in left.items())
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(same_json(a, b) for a, b in zip(left, right))
    if isinstance(left, float) and isinstance(right, float):
        # MySQL's binary JSON encoder can round the final decimal digit on retrieval.
        return isclose(left, right, rel_tol=1e-15)
    return left == right and type(left) is type(right)


def columns_for(source, table, source_tables):
    if table.name not in source_tables:
        return []
    names = {column['name'] for column in source.get_columns(table.name)}
    removed = names - set(table.columns.keys())
    missing_required = {column.name for column in table.columns if column.name not in names
        and not column.nullable and column.default is None and column.server_default is None}
    if removed or missing_required:
        raise RuntimeError(f'{table.name} 不兼容，源库额外字段 {sorted(removed)}，缺少必需字段 {sorted(missing_required)}。')
    return [column for column in table.columns if column.name in names]


def copy_tables(source, target, *, apply):
    source_tables = set(inspect(source).get_table_names())
    tables = Base.metadata.sorted_tables
    unknown = source_tables - {table.name for table in tables} - {'schema_migrations'}
    if unknown:
        raise RuntimeError(f'源库存在未登记的业务表 {sorted(unknown)}。')
    source_columns = {table.name: columns_for(inspect(source), table, source_tables) for table in tables}
    source_counts = {table.name: source.scalar(select(func.count()).select_from(table))
                     if source_columns[table.name] else 0 for table in tables}
    counts = {table.name: target.scalar(select(func.count()).select_from(table)) for table in tables}
    has_data = any(counts.values())
    if has_data and counts != source_counts:
        raise RuntimeError('目标业务库已有数据且行数不同，请选择新的空库。')
    if apply:
        for table in tables:
            columns = source_columns[table.name]
            if not columns:
                continue
            statement = select(*columns).order_by(*table.primary_key.columns)
            if not has_data:
                for batch in source.execute(statement).mappings().partitions(200):
                    target.execute(table.insert(), [dict(row) for row in batch])
            actual = target.execute(statement)
            expected = source.execute(statement)
            for left, right in zip(expected, actual, strict=True):
                different = [column.name for column, before, after in zip(columns, normalize(left), normalize(right), strict=True)
                             if not (same_json(before, after) if isinstance(column.type, JSON) else before == after)]
                if different:
                    raise RuntimeError(f'{table.name} 数据核对失败，字段 {different}，迁移事务已取消。')
    return {'result': ('already_matched' if has_data else 'copied') if apply else 'preflight',
            'source_rows': source_counts, 'initial_target_rows': counts,
            'checked_fields': {key: [column.name for column in columns] for key, columns in source_columns.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('backup', type=Path, help='使用 SQLite 在线备份接口生成的文件')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--evidence', type=Path)
    args = parser.parse_args()
    if engine.dialect.name != 'mysql' or not args.backup.is_file():
        parser.error('需要 MySQL 目标配置和有效的 SQLite 备份文件。')
    if not initialize_schema():
        parser.error('目标 MySQL 结构初始化失败。')
    uri = args.backup.resolve().as_uri() + '?mode=ro'
    backup = create_engine('sqlite://', creator=lambda: sqlite3.connect(uri, uri=True))
    with backup.connect() as source, engine.begin() as target:
        result = copy_tables(source, target, apply=args.apply)
    evidence = json.dumps(result, ensure_ascii=False, indent=2)
    if args.evidence:
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(evidence + '\n', encoding='utf-8')
    print(result['result'], sum(result['source_rows'].values()), 'rows')


if __name__ == '__main__':
    main()
