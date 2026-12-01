"""Dashboard aggregates. Bank staff totals never cross Bank IDs."""

from __future__ import annotations

from core.authorization import AuthorizationError, require_role
from core.fraud_detection import model_report
from core.settings import public_settings
from database.connection import db_session
from database.models import (
    Bank,
    Complaint,
    CustomerProfile,
    Investigation,
    Transaction,
    User,
    VerificationRequest,
)
from ml.predict import load_metrics


def customer_home(actor: dict) -> dict:
    if actor["role"] != "customer":
        raise AuthorizationError("Access denied.")
    with db_session() as db:
        txns = db.query(Transaction).filter(Transaction.user_id == actor["id"]).all()
        awaiting = (
            db.query(VerificationRequest)
            .filter(VerificationRequest.user_id == actor["id"], VerificationRequest.status == "AWAITING_RESPONSE")
            .count()
        )
        complaints = db.query(Complaint).filter(Complaint.user_id == actor["id"]).count()
        high = sum(1 for txn in txns if txn.prediction and txn.prediction.risk_category == "HIGH")
        return {
            "transactions": len(txns),
            "awaiting": awaiting,
            "complaints": complaints,
            "high_risk": high,
            "spend": round(sum(float(txn.amount) for txn in txns), 2),
        }


def bank_home(actor: dict) -> dict:
    require_role(actor, "bank_staff")
    bank_id = actor["bank_id"]
    with db_session() as db:
        bank = db.get(Bank, bank_id)
        customers = db.query(User).filter(User.role == "customer", User.bank_id == bank_id).count()
        txns = db.query(Transaction).filter(Transaction.bank_id == bank_id).all()
        suspicious = sum(1 for txn in txns if txn.prediction and txn.prediction.model_prediction == "SUSPICIOUS")
        pending = (
            db.query(VerificationRequest)
            .filter(VerificationRequest.bank_id == bank_id, VerificationRequest.status == "AWAITING_RESPONSE")
            .count()
        )
        unresponsive = (
            db.query(Investigation)
            .filter(Investigation.bank_id == bank_id, Investigation.case_type.in_(["UNRESPONSIVE", "POST_TXN_REVIEW"]))
            .count()
        )
        reported = db.query(Complaint).filter(Complaint.bank_id == bank_id).count()
        risk = {"LOW": 0, "MEDIUM": 0, "HIGH": 0}
        for txn in txns:
            category = txn.prediction.risk_category if txn.prediction else "LOW"
            risk[category] = risk.get(category, 0) + 1
        return {
            "risk": [{"risk": key, "count": risk.get(key, 0)} for key in ("LOW", "MEDIUM", "HIGH")],
            "bank_code": bank.code,
            "bank_name": bank.name,
            "email": bank.email,
            "phone": bank.phone,
            "address": bank.address,
            "customers": customers,
            "transactions": len(txns),
            "suspicious": suspicious,
            "pending_verifications": pending,
            "unresponsive": unresponsive,
            "complaints": reported,
        }


def admin_home(actor: dict) -> dict:
    require_role(actor, "admin")
    with db_session() as db:
        banks = db.query(Bank).order_by(Bank.code).all()
        complaint_rows = []
        for bank in banks:
            complaint_rows.append(
                {"bank": f"{bank.code} · {bank.name}", "complaints": db.query(Complaint).filter_by(bank_id=bank.id).count()}
            )
        txns = db.query(Transaction).all()
        risk = {"LOW": 0, "MEDIUM": 0, "HIGH": 0}
        daily: dict[str, dict] = {}
        for txn in txns:
            category = txn.prediction.risk_category if txn.prediction else "LOW"
            risk[category] = risk.get(category, 0) + 1
            day = txn.txn_time.strftime("%d %b")
            bucket = daily.setdefault(day, {"day": day, "transactions": 0, "high": 0, "sort": txn.txn_time.strftime("%Y-%m-%d")})
            bucket["transactions"] += 1
            if category == "HIGH":
                bucket["high"] += 1
        verifications = db.query(VerificationRequest).all()
        verification = {}
        for row in verifications:
            verification[row.status] = verification.get(row.status, 0) + 1
        settings = public_settings(db)
        return {
            "banks": len(banks),
            "customers": db.query(User).filter(User.role == "customer").count(),
            "transactions": len(txns),
            "alerts": sum(1 for txn in txns if txn.prediction and txn.prediction.model_prediction == "SUSPICIOUS"),
            "suspicious": risk.get("MEDIUM", 0) + risk.get("HIGH", 0),
            "verifications": len(verifications),
            "unresponsive": db.query(Investigation).filter(Investigation.case_type.in_(["UNRESPONSIVE", "POST_TXN_REVIEW"])).count(),
            "complaints": db.query(Complaint).count(),
            "profiles": db.query(CustomerProfile).count(),
            "by_bank": complaint_rows,
            "risk": [{"risk": key, "count": risk.get(key, 0)} for key in ("LOW", "MEDIUM", "HIGH")],
            "daily": [daily[key] for key in sorted(daily, key=lambda item: daily[item]["sort"])],
            "verification": [{"status": key, "count": value} for key, value in sorted(verification.items())],
            "settings": settings,
            "model": load_metrics(),
        }


def model_page(actor: dict) -> dict:
    require_role(actor, "admin")
    report = model_report()
    report.setdefault("feature_importance", [])
    return report
