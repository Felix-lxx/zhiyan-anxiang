import logging
from collections.abc import Generator
from datetime import UTC

from sqlalchemy import DateTime, Float, create_engine, event, text
from sqlalchemy.dialects.mysql import DATETIME, DOUBLE
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from app.core.config import get_settings


settings = get_settings()
_url = make_url(settings.database_connection)
_dialect = _url.get_backend_name()
_sqlite = _dialect == 'sqlite'
_mysql = _dialect == 'mysql'
engine = create_engine(
    _url,
    pool_pre_ping=True,
    hide_parameters=True,
    connect_args={"timeout": 30} if _sqlite else {},
    **({'isolation_level': 'READ COMMITTED', 'pool_recycle': 1800} if _mysql else {}),
)


if _sqlite:
    @event.listens_for(engine, "connect")
    def configure_sqlite_connection(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()
elif _mysql:
    @event.listens_for(engine, "connect")
    def configure_mysql_connection(dbapi_connection, _connection_record) -> None:
        with dbapi_connection.cursor() as cursor:
            cursor.execute("SET time_zone = '+00:00'")
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
logger = logging.getLogger(__name__)


class UTCDateTime(TypeDecorator):
    """Keep microseconds and restore UTC on drivers with naive DATETIME."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == 'mysql':
            return dialect.type_descriptor(DATETIME(fsp=6))
        return dialect.type_descriptor(self.impl)

    def process_bind_param(self, value, dialect):
        if value is not None and value.tzinfo is not None and dialect.name == 'mysql':
            return value.astimezone(UTC).replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None and dialect.name == 'mysql':
            return value.replace(tzinfo=UTC)
        return value


class Base(DeclarativeBase):
    """所有业务实体共享的 ORM 基类。"""

    type_annotation_map = {float: Float().with_variant(DOUBLE(asdecimal=False), 'mysql')}


def get_db() -> Generator[Session, None, None]:
    """为一次 API 请求提供独立数据库会话。"""

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def initialize_schema() -> bool:
    """Create new tables, then apply idempotent upgrades for existing deployments."""

    # 延迟导入可确保所有模型已注册到 Base.metadata。
    import app.models.domain  # noqa: F401
    import app.models.operations  # noqa: F401
    import app.models.tasks  # noqa: F401
    import app.models.account  # noqa: F401
    import app.models.auth  # noqa: F401
    import app.models.agent  # noqa: F401
    import app.models.knowledge  # noqa: F401
    import app.models.training  # noqa: F401

    try:
        Base.metadata.create_all(bind=engine)
        from app.core.migrations import run_schema_migrations
        run_schema_migrations(engine)
        return True
    except SQLAlchemyError as error:
        # Parameterized statements can contain personal information.
        code = getattr(error, 'orig', None)
        args = getattr(code, 'args', ())
        number = args[0] if args and isinstance(args[0], int) else None
        logger.warning("数据库表结构初始化失败（%s，数据库错误码 %s）。", type(error).__name__, number)
        return False


def database_health() -> dict[str, str]:
    """检查数据库连通性；服务本身不因数据库暂不可用而无法启动。"""

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT version FROM schema_migrations LIMIT 1"))
        return {"status": "healthy", "dialect": _dialect}
    except SQLAlchemyError:
        return {"status": "degraded", "dialect": _dialect}
