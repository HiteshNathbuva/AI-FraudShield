"""Append-only platform activity log."""

from __future__ import annotations

from core.authorization import AuthorizationError, require_role
from core.utils import fmt_dt
from database.connection import db_session
from database.models import ActivityLog, User


def add_log(db, action: str, details: str, actor_id: int | None = None, bank_id: int | None = None) -> None:
    db.add(ActivityLog(actor_user_id=actor_id, bank_id=bank_id, action=action, details=details[:500]))


def list_activity(actor: dict, limit: int = 150) -> list[dict]:
    require_role(actor, "admin")
    with db_session() as db:
        rows = db.query(ActivityLog).order_by(ActivityLog.id.desc()).limit(limit).all()
        names = {u.id: u.username for u in db.query(User).all()}
        return [
            {
                "id": row.id,
                "when": fmt_dt(row.created_at),
                "action": row.action,
                "actor": names.get(row.actor_user_id, "system"),
                "details": row.details,
            }
            for row in rows
        ]


def assert_admin(actor: dict) -> None:
    try:
        require_role(actor, "admin")
    except AuthorizationError:
        raise
