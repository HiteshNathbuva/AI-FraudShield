"""SQLite engine and session scope. Schema creation is additive and never drops tables."""

from __future__ import annotations

import logging
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from config import DATA_DIR, LOG_DIR, MODEL_DIR, SYNTHETIC_DIR, database_path, database_url
from database.models import Base

_LOG = logging.getLogger("fraudshield.db")
_engine = None
_Session = None


def _enable_sqlite(dbapi_conn, _connection_record):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


def get_engine():
    global _engine, _Session
    if _engine is None:
        for folder in (DATA_DIR, SYNTHETIC_DIR, MODEL_DIR, LOG_DIR, database_path().parent):
            folder.mkdir(parents=True, exist_ok=True)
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
    """Create missing tables. Existing tables and rows are left untouched."""
    Base.metadata.create_all(get_engine())
    _LOG.info("Database ready at %s", database_path())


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
