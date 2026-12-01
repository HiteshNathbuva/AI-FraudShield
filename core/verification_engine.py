"""Cardholder verification, one reminder, and elapsed-time timeout."""

from __future__ import annotations

from datetime import timedelta

from core.activity import add_log
from core.authorization import AuthorizationError, enforce_bank, require_role
from core.notification_engine import add_notification, notify_bank_staff
from core.settings import get_int
from core.utils import fmt_dt, inr, utcnow
from database.connection import db_session
from database.models import Bank, Investigation, Transaction, User, VerificationRequest

AWAITING = "AWAITING_RESPONSE"
CONFIRMED = "CONFIRMED_BY_CUSTOMER"
DENIED = "DENIED_BY_CUSTOMER"
NO_RESPONSE = "NO_RESPONSE"


def open_verification(db, txn: Transaction, user: User, risk: str, resolution: str | None = None, when=None) -> VerificationRequest:
    when = when or txn.created_at or utcnow()
    status = AWAITING
    reminder = None
    responded = None
    timeout_at = None
    escalated = False
    if resolution == "confirmed":
        status = CONFIRMED
        responded = when
    elif resolution == "denied":
        status = DENIED
        responded = when
    elif resolution == "no_response":
        status = NO_RESPONSE
        reminder = when - timedelta(minutes=3)
        timeout_at = when
        escalated = True
    elif resolution is not None:
        raise ValueError("Unknown verification resolution.")

    row = VerificationRequest(
        transaction_id=txn.id,
        user_id=user.id,
        bank_id=txn.bank_id,
        status=status,
        created_at=when,
        reminder_sent_at=reminder,
        responded_at=responded,
        timeout_at=timeout_at,
        escalated=escalated,
    )
    db.add(row)
    db.flush()
    if resolution is None:
        add_notification(
            db,
            user.id,
            "Confirm this transaction",
            _question(txn),
            "VERIFICATION",
            verification_id=row.id,
        )
    elif resolution == "no_response":
        _escalate(db, row, txn, risk, when, historical=True)
    elif resolution == "denied":
        _denied_case(db, row, txn, when, actor_id=user.id)
    return row


def respond(actor: dict, verification_id: int, accept: bool, now=None) -> dict:
    if actor["role"] != "customer":
        raise AuthorizationError("Access denied.")
    now = now or utcnow()
    with db_session() as db:
        row = db.get(VerificationRequest, verification_id)
        if row is None or row.user_id != actor["id"]:
            raise AuthorizationError("Access denied.")
        if row.status != AWAITING:
            raise ValueError("This verification is no longer waiting for a response.")
        txn = row.transaction
        if accept:
            row.status = CONFIRMED
            row.responded_at = now
            txn.payment_status = "AUTHORIZED"
            add_notification(
                db,
                actor["id"],
                "Transaction confirmed",
                f"You confirmed {txn.txn_ref}. The simulated bank may continue its authorization workflow. This does not change the model score.",
                "STATUS",
                verification_id=row.id,
            )
            notify_bank_staff(
                db,
                row.bank_id,
                "Customer confirmed a transaction",
                f"{txn.txn_ref} for {inr(txn.amount)} was confirmed by the cardholder. Model risk is unchanged.",
                "BANK_ALERT",
                verification_id=row.id,
            )
            add_log(db, "VERIFICATION_YES", txn.txn_ref, actor_id=actor["id"], bank_id=row.bank_id)
        else:
            row.status = DENIED
            row.responded_at = now
            txn.payment_status = "DECLINED"
            _denied_case(db, row, txn, now, actor_id=actor["id"])
            add_notification(
                db,
                actor["id"],
                "Transaction denied",
                f"You denied {txn.txn_ref}. The simulated payment was declined. You can file a complaint for this transaction.",
                "STATUS",
                verification_id=row.id,
            )
            notify_bank_staff(
                db,
                row.bank_id,
                "Customer denied a transaction",
                f"{txn.txn_ref} for {inr(txn.amount)} was denied. A bank review case was opened.",
                "BANK_ALERT",
                verification_id=row.id,
            )
            add_log(db, "VERIFICATION_NO", txn.txn_ref, actor_id=actor["id"], bank_id=row.bank_id)
        return _public(db, row, include_customer=True)


def process_timeouts(now=None) -> int:
    """Apply the reminder and timeout using stored timestamps. Safe to call repeatedly."""
    now = now or utcnow()
    with db_session() as db:
        reminder_after = get_int(db, "reminder_seconds")
        timeout_after = get_int(db, "timeout_seconds")
        rows = db.query(VerificationRequest).filter(VerificationRequest.status == AWAITING).all()
        changes = 0
        for row in rows:
            elapsed = (now - row.created_at).total_seconds()
            if elapsed >= timeout_after:
                txn = row.transaction
                risk = txn.prediction.risk_category if txn.prediction else "MEDIUM"
                row.status = NO_RESPONSE
                row.timeout_at = now
                row.escalated = True
                if risk == "HIGH" and txn.payment_status != "COMPLETED":
                    txn.payment_status = "HELD_FOR_REVIEW"
                elif risk == "MEDIUM" and txn.payment_status != "COMPLETED":
                    txn.payment_status = "PENDING_REVIEW"
                _escalate(db, row, txn, risk, now, historical=False)
                changes += 1
            elif row.reminder_sent_at is None and elapsed >= reminder_after:
                row.reminder_sent_at = now
                add_notification(
                    db,
                    row.user_id,
                    "Reminder: confirm this transaction",
                    _question(row.transaction) + " This is the only reminder for this request.",
                    "REMINDER",
                    verification_id=row.id,
                )
                add_log(db, "VERIFICATION_REMINDER", row.transaction.txn_ref, actor_id=row.user_id, bank_id=row.bank_id)
                changes += 1
        return changes


def list_verifications(actor: dict) -> list[dict]:
    with db_session() as db:
        query = db.query(VerificationRequest).order_by(VerificationRequest.created_at.desc())
        if actor["role"] == "customer":
            query = query.filter(VerificationRequest.user_id == actor["id"])
        elif actor["role"] == "bank_staff":
            query = query.filter(VerificationRequest.bank_id == actor["bank_id"])
        elif actor["role"] != "admin":
            raise AuthorizationError("Access denied.")
        return [_public(db, row, include_customer=actor["role"] != "customer") for row in query.limit(200).all()]


def verification_signature(user_id: int) -> str:
    with db_session() as db:
        rows = (
            db.query(VerificationRequest)
            .filter(VerificationRequest.user_id == user_id)
            .order_by(VerificationRequest.id)
            .all()
        )
        return "|".join(f"{row.id}:{row.status}:{row.reminder_sent_at}:{row.timeout_at}" for row in rows)


def list_cases(actor: dict, case_types: tuple[str, ...] | None = None) -> list[dict]:
    require_role(actor, "bank_staff", "admin")
    with db_session() as db:
        query = db.query(Investigation).order_by(Investigation.created_at.desc())
        if actor["role"] == "bank_staff":
            query = query.filter(Investigation.bank_id == actor["bank_id"])
        if case_types:
            query = query.filter(Investigation.case_type.in_(case_types))
        return [_case_public(db, row) for row in query.limit(200).all()]


def update_case(actor: dict, investigation_id: int, status: str, note: str, outcome: str) -> dict:
    require_role(actor, "bank_staff")
    allowed = {"OPEN", "UNDER_INVESTIGATION", "ACTION_TAKEN", "RESOLVED"}
    if status not in allowed:
        raise ValueError("Unknown case status.")
    note = note.strip()
    outcome = outcome.strip()
    if status == "RESOLVED" and len(outcome) < 3:
        raise ValueError("Record a resolution outcome before closing the case.")
    with db_session() as db:
        row = db.get(Investigation, investigation_id)
        if row is None or row.bank_id != actor["bank_id"]:
            raise AuthorizationError("Access denied.")
        row.status = status
        row.updated_by = actor["id"]
        row.updated_at = utcnow()
        if note:
            stamp = fmt_dt(row.updated_at)
            line = f"[{stamp}] {actor['full_name']}: {note}"
            row.notes = f"{row.notes}\n{line}".strip()
        if outcome:
            row.outcome = outcome
        if row.complaint is not None:
            row.complaint.status = _complaint_status(status)
            row.complaint.updated_at = row.updated_at
            add_notification(
                db,
                row.complaint.user_id,
                "Complaint update",
                f"{row.complaint.complaint_ref} is now {row.complaint.status.replace('_', ' ').title()}.",
                "STATUS",
                complaint_id=row.complaint.id,
            )
        add_log(db, "CASE_UPDATE", f"Case {row.id} -> {status}", actor_id=actor["id"], bank_id=row.bank_id)
        return _case_public(db, row)


def _escalate(db, row: VerificationRequest, txn: Transaction, risk: str, when, historical: bool) -> None:
    existing = db.query(Investigation).filter(Investigation.verification_id == row.id).one_or_none()
    if existing is None:
        case_type = "POST_TXN_REVIEW" if risk == "HIGH" and txn.payment_status == "COMPLETED" else "UNRESPONSIVE"
        db.add(
            Investigation(
                bank_id=row.bank_id,
                verification_id=row.id,
                case_type=case_type,
                status="OPEN",
                notes="Opened because the cardholder did not answer. Silence is not a yes or a no.",
                created_at=when,
                updated_at=when,
            )
        )
    if historical:
        return
    add_notification(
        db,
        row.user_id,
        "Verification closed without a response",
        f"No answer was received for {txn.txn_ref}. This was not treated as approval or denial. Your bank can review it.",
        "TIMEOUT",
        verification_id=row.id,
    )
    notify_bank_staff(
        db,
        row.bank_id,
        "Unresponsive cardholder",
        f"{txn.txn_ref} · {inr(txn.amount)} · {risk} risk · no cardholder response. Payment status: {txn.payment_status}.",
        "BANK_ALERT",
        verification_id=row.id,
    )
    add_log(db, "VERIFICATION_TIMEOUT", f"{txn.txn_ref} {risk}", actor_id=row.user_id, bank_id=row.bank_id)


def _denied_case(db, row: VerificationRequest, txn: Transaction, when, actor_id: int) -> None:
    if db.query(Investigation).filter(Investigation.verification_id == row.id).one_or_none():
        return
    db.add(
        Investigation(
            bank_id=row.bank_id,
            verification_id=row.id,
            case_type="CUSTOMER_DENIED",
            status="OPEN",
            notes="Cardholder reported they did not make this transaction.",
            created_at=when,
            updated_at=when,
        )
    )


def _question(txn: Transaction) -> str:
    return (
        f"Did you make this transaction of {inr(txn.amount)} at {txn.merchant_name} "
        f"for {txn.product_name}?"
    )


def _complaint_status(case_status: str) -> str:
    return {
        "OPEN": "ROUTED_TO_BANK",
        "UNDER_INVESTIGATION": "UNDER_INVESTIGATION",
        "ACTION_TAKEN": "ACTION_TAKEN",
        "RESOLVED": "RESOLVED",
    }[case_status]


def _public(db, row: VerificationRequest, include_customer: bool) -> dict:
    txn = row.transaction
    pred = txn.prediction
    bank = db.get(Bank, row.bank_id)
    user = db.get(User, row.user_id)
    item = {
        "id": row.id,
        "transaction_id": txn.id,
        "ref": txn.txn_ref,
        "amount": float(txn.amount),
        "merchant_name": txn.merchant_name,
        "product_name": txn.product_name,
        "location": txn.location,
        "payment_status": txn.payment_status,
        "probability": float(pred.probability) if pred else None,
        "risk_category": pred.risk_category if pred else None,
        "model_prediction": pred.model_prediction if pred else None,
        "status": row.status,
        "created_at": fmt_dt(row.created_at),
        "reminder_sent_at": fmt_dt(row.reminder_sent_at),
        "responded_at": fmt_dt(row.responded_at),
        "timeout_at": fmt_dt(row.timeout_at),
        "escalated": row.escalated,
        "bank_code": bank.code,
        "question": _question(txn),
    }
    if include_customer:
        item["customer"] = user.full_name
        item["user_id"] = user.id
    return item


def _case_public(db, row: Investigation) -> dict:
    bank = db.get(Bank, row.bank_id)
    txn = None
    verification = None
    if row.verification_id:
        verification = db.get(VerificationRequest, row.verification_id)
        txn = verification.transaction if verification else None
    elif row.complaint is not None:
        txn = row.complaint.transaction
    pred = txn.prediction if txn else None
    user = db.get(User, txn.user_id) if txn else None
    return {
        "id": row.id,
        "bank_id": row.bank_id,
        "bank_code": bank.code,
        "case_type": row.case_type,
        "status": row.status,
        "notes": row.notes,
        "outcome": row.outcome,
        "created_at": fmt_dt(row.created_at),
        "updated_at": fmt_dt(row.updated_at),
        "complaint_id": row.complaint_id,
        "complaint_ref": row.complaint.complaint_ref if row.complaint else None,
        "complaint_status": row.complaint.status if row.complaint else None,
        "transaction_id": txn.id if txn else None,
        "ref": txn.txn_ref if txn else None,
        "user_id": user.id if user else None,
        "customer": user.full_name if user else None,
        "amount": float(txn.amount) if txn else None,
        "merchant_name": txn.merchant_name if txn else None,
        "payment_status": txn.payment_status if txn else None,
        "probability": float(pred.probability) if pred else None,
        "risk_category": pred.risk_category if pred else None,
        "verification_status": verification.status if verification else None,
        "notified_at": fmt_dt(verification.created_at) if verification else None,
        "reminder_sent_at": fmt_dt(verification.reminder_sent_at) if verification else None,
        "timeout_at": fmt_dt(verification.timeout_at) if verification else None,
    }


def assert_case_hidden_from_other_bank(actor: dict, investigation_id: int) -> None:
    """Used by tests. Staff from another bank cannot load the case."""
    with db_session() as db:
        row = db.get(Investigation, investigation_id)
        if row is None:
            raise AuthorizationError("Access denied.")
        enforce_bank(actor, row.bank_id)
