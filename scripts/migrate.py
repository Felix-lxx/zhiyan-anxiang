"""Apply the application's idempotent schema upgrades without starting a server."""
from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    os.chdir(ROOT / 'backend')
    sys.path.insert(0, str(ROOT / 'backend'))
    from sqlalchemy import inspect, text
    from app.core.database import engine, initialize_schema

    def versions():
        if not inspect(engine).has_table('schema_migrations'):
            return set()
        with engine.connect() as conn:
            return set(conn.scalars(text('SELECT version FROM schema_migrations')))

    before = versions()
    if not initialize_schema():
        raise RuntimeError('Schema upgrade failed')
    after = versions()
    if not before <= after or not inspect(engine).has_table('professional_reviews'):
        raise RuntimeError('Schema verification failed')
    print('Database:', engine.dialect.name, '| Tables:', len(inspect(engine).get_table_names()))
    print('Applied:', ', '.join(sorted(after-before)) or 'up to date')
    print('Recorded upgrades:', len(after))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('Migration failed. Check database access and local configuration.', type(exc).__name__, file=sys.stderr)
        raise SystemExit(1) from None
