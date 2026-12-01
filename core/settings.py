"""Small key-value preferences stored in SQLite (currently the colour theme)."""

from __future__ import annotations

from database.connection import db_session
from database.models import AppSetting

THEMES = ("dark", "light")


def get_setting(key: str, default: str) -> str:
    try:
        with db_session() as db:
            row = db.get(AppSetting, key)
            return row.value if row else default
    except Exception:  # noqa: BLE001 - a preference must never block the app from starting
        return default


def set_setting(key: str, value: str) -> None:
    with db_session() as db:
        row = db.get(AppSetting, key)
        if row is None:
            db.add(AppSetting(key=key, value=value))
        else:
            row.value = value


def get_theme() -> str:
    value = get_setting("theme", "dark")
    return value if value in THEMES else "dark"


def save_theme(theme: str) -> None:
    if theme not in THEMES:
        raise ValueError("Unknown theme.")
    set_setting("theme", theme)
