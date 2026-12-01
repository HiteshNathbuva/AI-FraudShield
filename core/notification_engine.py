"""In-app notifications. Nothing is sent to a real phone, email, or bank."""

from __future__ import annotations

from core.authorization import AuthorizationError
from core.utils import fmt_dt
from database.connection import db_session
from database.models import Notification, User


def add_notification(
    db,
    user_id: int,
    title: str,
    body: str,
    kind: str,
    verification_id: int | None = None,
    complaint_id: int | None = None,
) -> None:
    db.add(
        Notification(
            user_id=user_id,
            title=title,
            body=body,
            kind=kind,
            verification_id=verification_id,
            complaint_id=complaint_id,
        )
    )


def notify_bank_staff(db, bank_id: int, title: str, body: str, kind: str, verification_id=None, complaint_id=None) -> None:
    staff = db.query(User).filter(User.role == "bank_staff", User.bank_id == bank_id, User.is_active.is_(True)).all()
    for person in staff:
        add_notification(db, person.id, title, body, kind, verification_id, complaint_id)


def list_notifications(actor: dict, limit: int = 40) -> list[dict]:
    with db_session() as db:
        rows = (
            db.query(Notification)
            .filter(Notification.user_id == actor["id"])
            .order_by(Notification.id.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "id": row.id,
                "title": row.title,
                "body": row.body,
                "kind": row.kind,
                "is_read": row.is_read,
                "when": fmt_dt(row.created_at),
                "verification_id": row.verification_id,
                "complaint_id": row.complaint_id,
            }
            for row in rows
        ]


def unread_count(actor: dict) -> int:
    with db_session() as db:
        return db.query(Notification).filter(Notification.user_id == actor["id"], Notification.is_read.is_(False)).count()


def mark_all_read(actor: dict) -> None:
    with db_session() as db:
        db.query(Notification).filter(Notification.user_id == actor["id"], Notification.is_read.is_(False)).update(
            {"is_read": True}
        )


def mark_read(actor: dict, notification_id: int) -> None:
    with db_session() as db:
        row = db.get(Notification, notification_id)
        if row is None or row.user_id != actor["id"]:
            raise AuthorizationError("Access denied.")
        row.is_read = True
