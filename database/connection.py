"""SQLite engine and session scope."""

from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from config import DATA_DIR, MODEL_DIR, SYNTHETIC_DIR, database_url
from database.models import Base

_engine = None
_Session = None


def _enable_sqlite(dbapi_conn, _connection_record):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


def get_engine():
    global _engine, _Session
    if _engine is None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        SYNTHETIC_DIR.mkdir(parents=True, exist_ok=True)
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(database_url(), connect_args={"check_same_thread": False}, future=True)
        event.listen(_engine, "connect", _enable_sqlite)
        _Session = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False, future=True)
    return _engine


def reset_engine() -> None:
    global _engine, _Session
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _Session = None


def init_db() -> None:
    from core.settings import ensure_settings

    engine = get_engine()
    Base.metadata.create_all(engine)
    with db_session() as db:
        ensure_settings(db)
        _ensure_simulation_row(db)


def _ensure_simulation_row(db) -> None:
    from database.models import SimulationState

    if db.get(SimulationState, 1) is None:
        db.add(SimulationState(id=1, running=False, paused=False, interval_seconds=4, batch_size=1))


@contextmanager
def db_session():
    get_engine()
    session = _Session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
