"""Complaint capture and routing by the linked Bank ID."""

from __future__ import annotations

import secrets

from core.activity import add_log
from core.authorization import AuthorizationError
from core.bank_routing import bank_for_customer
from core.notification_engine import add_notification, notify_bank_staff
from core.utils import fmt_dt, utcnow
from database.connection import db_session
from database.models import Complaint, Investigation, Transaction

REASONS = [
    "Unauthorized transaction",
    "Card not present",
    "Duplicate charge",
    "Goods or service not received",
    "Suspected account takeover",
    "Other",
]


def submit_complaint(actor: dict, transaction_id: int, reason: str, description: str, supporting_info: str = "") -> dict:
    if actor["role"] != "customer":
        raise AuthorizationError("Access denied.")
    description = description.strip()
    supporting_info = supporting_info.strip()
    if reason not in REASONS:
        raise ValueError("Select a complaint reason.")
    if len(description) < 10:
        raise ValueError("Describe what happened in at least 10 characters.")
    with db_session() as db:
        txn = db.get(Transaction, transaction_id)
        if txn is None or txn.user_id != actor["id"]:
            raise AuthorizationError("Access denied.")
        if db.query(Complaint).filter(Complaint.transaction_id == txn.id).first():
            raise ValueError("A complaint already exists for this transaction.")
        bank = bank_for_customer(db, actor["id"])
        if bank.id != txn.bank_id:
            raise AuthorizationError("Access denied.")
        now = utcnow()
        complaint = Complaint(
            complaint_ref=f"CMP{secrets.token_hex(4).upper()}",
            transaction_id=txn.id,
            user_id=actor["id"],
            bank_id=bank.id,
            reason=reason,
            description=description[:2000],
            supporting_info=supporting_info[:1000],
            status="ROUTED_TO_BANK",
            created_at=now,
            updated_at=now,
        )
        db.add(complaint)
        db.flush()
        db.add(
            Investigation(
                bank_id=bank.id,
                complaint_id=complaint.id,
                case_type="COMPLAINT",
                status="OPEN",
                notes="Complaint routed from the customer’s linked bank account.",
                created_at=now,
                updated_at=now,
            )
        )
        add_notification(
            db,
            actor["id"],
            "Complaint submitted",
            f"{complaint.complaint_ref} was routed to {bank.name} ({bank.code}). This is a simulation.",
            "COMPLAINT",
            complaint_id=complaint.id,
        )
        notify_bank_staff(
            db,
            bank.id,
            "New fraud complaint",
            f"{complaint.complaint_ref} · {txn.txn_ref} · {reason}",
            "BANK_ALERT",
            complaint_id=complaint.id,
        )
        add_log(
            db,
            "COMPLAINT",
            f"{complaint.complaint_ref} routed to {bank.code}",
            actor_id=actor["id"],
            bank_id=bank.id,
        )
        db.flush()
        return _public(complaint, txn)


def list_complaints(actor: dict) -> list[dict]:
    with db_session() as db:
        query = db.query(Complaint).order_by(Complaint.created_at.desc())
        if actor["role"] == "customer":
            query = query.filter(Complaint.user_id == actor["id"])
        elif actor["role"] == "bank_staff":
            query = query.filter(Complaint.bank_id == actor["bank_id"])
        elif actor["role"] != "admin":
            raise AuthorizationError("Access denied.")
        rows = query.limit(200).all()
        return [_public(row, row.transaction) for row in rows]


def get_complaint(actor: dict, complaint_id: int) -> dict:
    with db_session() as db:
        row = db.get(Complaint, complaint_id)
        if row is None:
            raise AuthorizationError("Access denied.")
        if actor["role"] == "customer" and row.user_id != actor["id"]:
            raise AuthorizationError("Access denied.")
        if actor["role"] == "bank_staff" and row.bank_id != actor["bank_id"]:
            raise AuthorizationError("Access denied.")
        if actor["role"] not in {"customer", "bank_staff", "admin"}:
            raise AuthorizationError("Access denied.")
        return _public(row, row.transaction)


def _public(row: Complaint, txn: Transaction) -> dict:
    return {
        "id": row.id,
        "ref": row.complaint_ref,
        "transaction_id": txn.id,
        "txn_ref": txn.txn_ref,
        "amount": float(txn.amount),
        "merchant_name": txn.merchant_name,
        "user_id": row.user_id,
        "bank_id": row.bank_id,
        "reason": row.reason,
        "description": row.description,
        "supporting_info": row.supporting_info,
        "status": row.status,
        "created_at": fmt_dt(row.created_at),
        "updated_at": fmt_dt(row.updated_at),
    }
