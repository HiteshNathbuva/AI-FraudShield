"""Test isolation: every run uses a temporary SQLite database and model file."""

from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session", autouse=True)
def runtime(tmp_path_factory):
    base = tmp_path_factory.mktemp("fraudshield-runtime")
    previous = {key: os.environ.get(key) for key in ("FRAUDSHIELD_DB", "FRAUDSHIELD_MODEL")}
    os.environ["FRAUDSHIELD_DB"] = str(base / "test.db")
    os.environ["FRAUDSHIELD_MODEL"] = str(base / "behavior_model.joblib")

    import ml.train as train
    from database.connection import reset_engine
    from ml.predict import clear_model_cache

    # Keep the regenerated synthetic CSV out of the repository during tests.
    train.SYNTHETIC_DIR = base / "synthetic"
    reset_engine()
    clear_model_cache()
    yield base
    reset_engine()
    clear_model_cache()
    for key, value in previous.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


@pytest.fixture(scope="session")
def seeded(runtime):
    from database.seed import seed_if_empty

    seed_if_empty()
    return True


@pytest.fixture()
def actor_of(seeded):
    from core.authentication import get_actor
    from database.connection import db_session
    from database.models import User

    def _actor(username: str) -> dict:
        with db_session() as db:
            user = db.query(User).filter_by(username=username).one()
            user_id = user.id
        actor = get_actor(user_id)
        assert actor is not None
        return actor

    return _actor


@pytest.fixture()
def new_customer(seeded):
    """Register a fresh customer with a unique username so tests stay independent."""
    from core.authentication import register_customer

    def _make(avg: float = 2000, start: int = 10, end: int = 19, city: str = "Pune", device: str = "Mobile App"):
        suffix = uuid.uuid4().hex[:8]
        return register_customer(
            {
                "full_name": f"Test Customer {suffix}",
                "username": f"cust_{suffix}",
                "email": f"cust_{suffix}@example.test",
                "phone": "9000000000",
                "bank_id": _bank_id("BANK001"),
                "home_city": city,
                "usual_device": device,
                "avg_amount": avg,
                "typical_hour_start": start,
                "typical_hour_end": end,
                "password": "Test@12345",
                "confirm_password": "Test@12345",
            }
        )

    return _make


def _bank_id(code: str) -> int:
    from database.connection import db_session
    from database.models import Bank

    with db_session() as db:
        return db.query(Bank).filter_by(code=code).one().id
