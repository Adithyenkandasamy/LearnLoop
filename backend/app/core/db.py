"""SQLAlchemy 2.0 database engine, session management, and declarative Base."""

from collections.abc import Generator
from functools import lru_cache
from typing import Any

from sqlalchemy import Engine, MetaData, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings, normalize_database_url

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base declarative class with deterministic constraint naming."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def create_db_engine(database_url: str | None = None, *, echo: bool = False) -> Engine:
    """Create a SQLAlchemy 2.0 engine configured for Postgres or SQLite."""
    url = normalize_database_url(database_url or get_settings().database_url)
    connect_args: dict[str, Any] = {}
    is_sqlite = url.startswith("sqlite")
    engine_kwargs: dict[str, Any] = {
        "echo": echo,
        "future": True,
        "pool_pre_ping": not is_sqlite,
    }

    if is_sqlite:
        connect_args["check_same_thread"] = False
    elif url.startswith("postgresql"):
        connect_args["connect_timeout"] = 5
        engine_kwargs["pool_size"] = 5
        engine_kwargs["max_overflow"] = 10

    engine = create_engine(url, connect_args=connect_args, **engine_kwargs)

    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the singleton application engine."""
    settings = get_settings()
    return create_db_engine(settings.database_url, echo=settings.debug)


def get_sessionmaker(engine: Engine | None = None) -> sessionmaker[Session]:
    """Return a configured sessionmaker bound to the provided or default engine."""
    target_engine = engine or get_engine()
    return sessionmaker(
        bind=target_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


SessionLocal: sessionmaker[Session] = sessionmaker(
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def configure_session_local(engine: Engine | None = None) -> None:
    """Bind the module-level SessionLocal factory to an engine."""
    SessionLocal.configure(bind=engine or get_engine())


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    factory = get_sessionmaker()
    db = factory()
    try:
        yield db
    finally:
        db.close()
