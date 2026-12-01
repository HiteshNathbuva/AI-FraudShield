"""Test isolation: every session uses temporary database and model paths.

The repository's shipped model is copied into the temporary folder, so tests never
modify tracked artifacts.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_TMP = Path(tempfile.mkdtemp(prefix="fraudshield-tests-"))
_MODEL_DIR = _TMP / "models"
_MODEL_DIR.mkdir()
for name in ("behavior_model.joblib", "behavior_model.json"):
    shutil.copy(ROOT / "models" / name, _MODEL_DIR / name)
os.environ["FRAUDSHIELD_DB"] = str(_TMP / "test.db")
os.environ["FRAUDSHIELD_MODEL"] = str(_MODEL_DIR / "behavior_model.joblib")


@pytest.fixture()
def fresh_db():
    """Empty database for one test. Returns the engine-level helpers' module."""
    from database.connection import init_db, reset_engine
    from config import database_path

    reset_engine()
    for suffix in ("", "-wal", "-shm"):
        path = Path(str(database_path()) + suffix)
        if path.exists():
            path.unlink()
    init_db()
    yield
    reset_engine()


@pytest.fixture()
def model_env(monkeypatch):
    """Lets a test point FRAUDSHIELD_MODEL somewhere else and clears the cache."""
    from ml.predict import clear_model_cache

    clear_model_cache()
    yield monkeypatch
    clear_model_cache()
