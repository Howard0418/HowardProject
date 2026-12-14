"""SQLite WAL Engine, PRAGMA Enforcement & Declarative Base."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy import Engine, MetaData, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from ims.config import Settings

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Shared SQLAlchemy Declarative Base with deterministic constraint naming."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def build_sqlite_engine(
    db_path: Path | str,
    *,
    busy_timeout_ms: int = 5000,
    echo: bool = False,
) -> Engine:
    """Create a SQLAlchemy engine enforcing WAL mode, foreign keys, and busy timeout."""
    if str(db_path) == ":memory:":
        url = "sqlite+pysqlite:///:memory:"
        is_memory = True
    else:
        resolved = Path(db_path)
        resolved.parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite+pysqlite:///{resolved.as_posix()}"
        is_memory = False

    engine = create_engine(
        url,
        echo=echo,
        future=True,
        connect_args={"check_same_thread": False, "timeout": busy_timeout_ms / 1000.0},
    )

    @event.listens_for(engine, "connect")
    def _configure_sqlite_pragmas(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        try:
            if not is_memory:
                cursor.execute("PRAGMA journal_mode=WAL;")
                cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute(f"PRAGMA busy_timeout={int(busy_timeout_ms)};")
            cursor.execute("PRAGMA temp_store=MEMORY;")
            cursor.execute("PRAGMA cache_size=-16000;")
        finally:
            cursor.close()

    return engine


def create_engine_from_settings(settings: Settings) -> Engine:
    """Build environment-isolated engine (`ims_mock.db` vs `ims_prod.db`)."""
    return build_sqlite_engine(
        settings.db_path,
        busy_timeout_ms=settings.sqlite_busy_timeout_ms,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a SQLAlchemy Session factory with explicit commit control."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
