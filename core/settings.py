"""Key-value operational settings stored in SQLite."""

from __future__ import annotations

from config import (
    DEFAULT_REMINDER_SECONDS,
    DEFAULT_RISK_HIGH,
    DEFAULT_RISK_MEDIUM,
    DEFAULT_TIMEOUT_SECONDS,
)
from database.models import AppSetting

DEFAULTS = {
    "reminder_seconds": str(DEFAULT_REMINDER_SECONDS),
    "timeout_seconds": str(DEFAULT_TIMEOUT_SECONDS),
    "risk_medium": str(DEFAULT_RISK_MEDIUM),
    "risk_high": str(DEFAULT_RISK_HIGH),
}


def ensure_settings(db) -> None:
    for key, value in DEFAULTS.items():
        if db.get(AppSetting, key) is None:
            db.add(AppSetting(key=key, value=value))


def get_value(db, key: str) -> str:
    row = db.get(AppSetting, key)
    if row is None:
        return DEFAULTS[key]
    return row.value


def get_int(db, key: str) -> int:
    return int(float(get_value(db, key)))


def get_float(db, key: str) -> float:
    return float(get_value(db, key))


def thresholds(db) -> tuple[float, float]:
    return get_float(db, "risk_medium"), get_float(db, "risk_high")


def update_settings(db, values: dict) -> None:
    reminder = int(values["reminder_seconds"])
    timeout = int(values["timeout_seconds"])
    medium = float(values["risk_medium"])
    high = float(values["risk_high"])
    if not 10 <= reminder <= 3600:
        raise ValueError("Reminder must be between 10 and 3600 seconds.")
    if not reminder < timeout <= 86400:
        raise ValueError("Timeout must be longer than the reminder and at most one day.")
    if not 0.05 <= medium < high <= 0.95:
        raise ValueError("Risk bands must satisfy 0.05 ≤ medium < high ≤ 0.95.")
    for key, value in {
        "reminder_seconds": str(reminder),
        "timeout_seconds": str(timeout),
        "risk_medium": f"{medium:.2f}",
        "risk_high": f"{high:.2f}",
    }.items():
        row = db.get(AppSetting, key)
        row.value = value


def save_runtime_settings(actor: dict, values: dict) -> dict:
    from core.activity import add_log
    from core.authorization import require_role
    from database.connection import db_session

    require_role(actor, "admin")
    with db_session() as db:
        update_settings(db, values)
        add_log(db, "SETTINGS", "Updated verification timing or risk bands", actor_id=actor["id"])
        return public_settings(db)


def public_settings(db) -> dict:
    medium, high = thresholds(db)
    return {
        "reminder_seconds": get_int(db, "reminder_seconds"),
        "timeout_seconds": get_int(db, "timeout_seconds"),
        "risk_medium": medium,
        "risk_high": high,
    }
