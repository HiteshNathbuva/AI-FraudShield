"""Create scored transactions and drive the live purchase simulator."""

from __future__ import annotations

import json
import logging
import secrets
import threading
from datetime import datetime, timedelta

from faker import Faker

from core.activity import add_log
from core.authorization import AuthorizationError, require_role
from core.bank_routing import bank_for_customer
from core.fraud_detection import build_features
from core.settings import thresholds
from core.utils import fmt_dt, inr, ist_hour, money, probability, utcnow
from database.connection import db_session
from database.models import CustomerProfile, FraudPrediction, SimulationState, Transaction, User
from ml.predict import score_features
from ml.preprocessing import MERCHANT_CATEGORIES

_LOCK = threading.Lock()
_FAKER = Faker("en_IN")
_LOG = logging.getLogger("fraudshield")

CITIES = ["Mumbai", "Delhi", "Bengaluru", "Chennai", "Hyderabad", "Pune", "Jaipur", "Kolkata", "Overseas"]
DEVICES = ["Mobile App", "Web", "POS Terminal", "UPI", "New Device"]
PRODUCTS = {
    "Groceries": ["Weekly groceries", "Household staples"],
    "Food": ["Restaurant bill", "Cafe order"],
    "Fuel": ["Fuel", "EV charge"],
    "Pharmacy": ["Medicines", "Health supplies"],
    "Utilities": ["Electricity bill", "Broadband bill"],
    "Shopping": ["Apparel", "Home goods"],
    "Electronics": ["Laptop", "Headphones", "Phone accessory"],
    "Travel": ["Flight ticket", "Hotel stay"],
}


def create_transaction(
    user_id: int,
    *,
    amount,
    merchant_category: str,
    merchant_name: str,
    product_name: str,
    location: str,
    device_type: str,
    ground_truth: str,
    when: datetime | None = None,
    detected_at: datetime | None = None,
    source: str = "simulation",
    resolution: str | None = None,
) -> dict:
    """Persist a purchase, then score it. ground_truth is stored and never sent to the model."""
    if ground_truth not in {"NORMAL", "SUSPICIOUS", "FRAUD"}:
        raise ValueError("Unknown simulator label.")
    when = when or utcnow()
    detected = detected_at or when
    amount = money(amount)
    with db_session() as db:
        user = db.get(User, user_id)
        if user is None or user.role != "customer" or user.profile is None or user.account is None:
            raise ValueError("Customer account is not linked.")
        bank = bank_for_customer(db, user_id)
        since = when - timedelta(minutes=30)
        recent = (
            db.query(Transaction)
            .filter(Transaction.user_id == user_id, Transaction.txn_time >= since, Transaction.txn_time < when)
            .count()
        )
        features = build_features(
            user.profile,
            amount=float(amount),
            hour=ist_hour(when),
            location=location,
            device=device_type,
            category=merchant_category,
            recent_count=recent,
        )
        medium, high = thresholds(db)
        scored = score_features(features, medium, high)
        risk = scored["risk_category"]
        if resolution is None:
            payment = "COMPLETED" if risk == "LOW" else "PENDING_VERIFICATION"
        elif resolution == "confirmed":
            payment = "AUTHORIZED"
        elif resolution == "denied":
            payment = "DECLINED"
        elif resolution == "no_response":
            payment = "HELD_FOR_REVIEW" if risk == "HIGH" else ("PENDING_REVIEW" if risk == "MEDIUM" else "COMPLETED")
        else:
            raise ValueError("Unknown historical resolution.")
        txn = Transaction(
            txn_ref=f"TXN{secrets.token_hex(5).upper()}",
            user_id=user_id,
            bank_id=bank.id,
            account_id=user.account.id,
            amount=amount,
            merchant_name=merchant_name[:120],
            merchant_category=merchant_category,
            product_name=product_name[:80],
            location=location[:80],
            device_type=device_type[:40],
            txn_time=when,
            payment_status=payment,
            ground_truth=ground_truth,
            source=source,
            created_at=detected,
        )
        db.add(txn)
        db.flush()
        db.add(
            FraudPrediction(
                transaction_id=txn.id,
                probability=probability(scored["probability"]),
                risk_category=risk,
                model_prediction=scored["model_prediction"],
                indicators=json.dumps(scored["indicators"]),
                model_version=scored["model_version"][:80],
                created_at=detected,
            )
        )
        db.flush()
        if risk in {"MEDIUM", "HIGH"}:
            from core.verification_engine import open_verification

            open_verification(db, txn, user, risk, resolution=resolution, when=detected)
        if risk != "LOW":
            add_log(
                db,
                "FRAUD_ALERT",
                f"{txn.txn_ref} {risk} {inr(amount)} at {merchant_name}",
                actor_id=user_id,
                bank_id=bank.id,
            )
        db.flush()
        return _summary(db, txn, include_truth=True)


def purchase_as_customer(actor: dict, kind: str) -> dict:
    if actor["role"] != "customer":
        raise AuthorizationError("Access denied.")
    with db_session() as db:
        profile = db.query(CustomerProfile).filter_by(user_id=actor["id"]).one()
        avg = float(profile.avg_amount)
        home = profile.home_city
        device = profile.usual_device
        start = int(profile.typical_hour_start)
    if kind == "normal":
        result = create_transaction(
            actor["id"],
            amount=round(avg * 0.92, 2),
            merchant_category="Groceries",
            merchant_name="Daily Basket",
            product_name="Weekly groceries",
            location=home,
            device_type=device,
            ground_truth="NORMAL",
            when=_today_at_hour(start),
            detected_at=utcnow(),
            source="customer",
        )
    elif kind == "laptop":
        other = next(city for city in CITIES if city != home)
        result = create_transaction(
            actor["id"],
            amount=75000,
            merchant_category="Electronics",
            merchant_name="Tech Store",
            product_name="Laptop",
            location=other,
            device_type="New Device",
            ground_truth="FRAUD",
            when=_today_at_hour(2),
            detected_at=utcnow(),
            source="customer",
        )
    else:
        raise ValueError("Unknown purchase scenario.")
    result.pop("ground_truth", None)
    return result


def _today_at_hour(hour: int) -> datetime:
    """UTC timestamp whose IST hour matches the behavioral feature, never in the future."""
    from datetime import timezone

    from core.utils import IST

    local_now = datetime.now(IST)
    local = local_now.replace(hour=hour, minute=15, second=0, microsecond=0)
    if local > local_now:
        local -= timedelta(days=1)
    return local.astimezone(timezone.utc).replace(tzinfo=None)


def simulation_status() -> dict:
    with db_session() as db:
        state = db.get(SimulationState, 1)
        return {
            "running": state.running,
            "paused": state.paused,
            "interval_seconds": state.interval_seconds,
            "batch_size": state.batch_size,
            "last_tick": state.last_tick.isoformat() + "Z" if state.last_tick else None,
        }


def set_simulation(actor: dict, *, running: bool, paused: bool, interval_seconds: int, batch_size: int) -> dict:
    require_role(actor, "admin")
    interval_seconds = int(interval_seconds)
    batch_size = int(batch_size)
    if not 2 <= interval_seconds <= 30:
        raise ValueError("Speed must be between 2 and 30 seconds.")
    if not 1 <= batch_size <= 3:
        raise ValueError("Batch size must be 1, 2, or 3.")
    with db_session() as db:
        state = db.get(SimulationState, 1)
        state.running = running
        state.paused = paused
        state.interval_seconds = interval_seconds
        state.batch_size = batch_size
        state.updated_at = utcnow()
        label = "paused" if paused else ("running" if running else "stopped")
        add_log(db, "SIMULATION", f"Simulator {label}", actor_id=actor["id"])
        return simulation_status()


def simulation_tick() -> int:
    if not _LOCK.acquire(blocking=False):
        return 0
    try:
        with db_session() as db:
            state = db.get(SimulationState, 1)
            if not state.running or state.paused:
                return 0
            now = utcnow()
            if state.last_tick and (now - state.last_tick).total_seconds() < state.interval_seconds:
                return 0
            state.last_tick = now
            batch = state.batch_size
        created = 0
        for _ in range(batch):
            try:
                _generate_one()
                created += 1
            except Exception:
                _LOG.exception("Could not simulate a purchase")
        return created
    finally:
        _LOCK.release()


def _generate_one() -> None:
    with db_session() as db:
        profiles = db.query(CustomerProfile).all()
        if not profiles:
            return
        profile = profiles[secrets.randbelow(len(profiles))]
        user_id = profile.user_id
        home = profile.home_city
        usual = profile.usual_device
        avg = float(profile.avg_amount)
    roll = secrets.randbelow(100)
    if roll < 72:
        category = MERCHANT_CATEGORIES[secrets.randbelow(6)]
        create_transaction(
            user_id,
            amount=round(avg * (0.45 + secrets.randbelow(160) / 100), 2),
            merchant_category=category,
            merchant_name=_merchant(category),
            product_name=PRODUCTS[category][secrets.randbelow(len(PRODUCTS[category]))],
            location=home,
            device_type=usual,
            ground_truth="NORMAL",
            when=_near_typical(user_id),
            detected_at=utcnow(),
            source="simulator",
        )
    elif roll < 90:
        category = MERCHANT_CATEGORIES[secrets.randbelow(len(MERCHANT_CATEGORIES))]
        create_transaction(
            user_id,
            amount=round(avg * (3.2 + secrets.randbelow(20) / 10), 2),
            merchant_category=category,
            merchant_name=_merchant(category),
            product_name=PRODUCTS[category][0],
            location=home,
            device_type=usual,
            ground_truth="SUSPICIOUS",
            when=utcnow(),
            detected_at=utcnow(),
            source="simulator",
        )
    else:
        category = "Electronics" if secrets.randbelow(2) == 0 else "Travel"
        other = CITIES[secrets.randbelow(len(CITIES))]
        if other == home:
            other = "Overseas"
        create_transaction(
            user_id,
            amount=round(avg * (8 + secrets.randbelow(20)), 2),
            merchant_category=category,
            merchant_name="Tech Store" if category == "Electronics" else _merchant(category),
            product_name="Laptop" if category == "Electronics" else "Flight ticket",
            location=other,
            device_type="New Device",
            ground_truth="FRAUD",
            when=_today_at_hour(secrets.choice([0, 1, 2, 3, 23])),
            detected_at=utcnow(),
            source="simulator",
        )


def _near_typical(user_id: int) -> datetime:
    with db_session() as db:
        profile = db.query(CustomerProfile).filter_by(user_id=user_id).one()
        hour = profile.typical_hour_start
    return _today_at_hour(hour)


def _merchant(category: str) -> str:
    return f"{_FAKER.last_name()} {category}"[:120]


def list_transactions(actor: dict, *, search: str = "", risk: str = "All", limit: int = 200) -> list[dict]:
    with db_session() as db:
        query = db.query(Transaction).order_by(Transaction.txn_time.desc())
        query = _scope(query, actor)
        if search:
            query = query.filter(Transaction.merchant_name.ilike(f"%{search[:40]}%"))
        rows = query.limit(800).all()
        items = [_summary(db, row, include_truth=actor["role"] != "customer") for row in rows]
    if risk != "All":
        items = [item for item in items if item["risk_category"] == risk]
    return items[:limit]


def get_transaction(actor: dict, transaction_id: int) -> dict:
    with db_session() as db:
        txn = db.get(Transaction, transaction_id)
        if txn is None:
            raise AuthorizationError("Access denied.")
        _assert_txn(actor, txn)
        return _summary(db, txn, include_truth=actor["role"] != "customer")


def _scope(query, actor: dict):
    if actor["role"] == "customer":
        return query.filter(Transaction.user_id == actor["id"])
    if actor["role"] == "bank_staff":
        return query.filter(Transaction.bank_id == actor["bank_id"])
    if actor["role"] == "admin":
        return query
    raise AuthorizationError("Access denied.")


def _assert_txn(actor: dict, txn: Transaction) -> None:
    if actor["role"] == "customer" and txn.user_id != actor["id"]:
        raise AuthorizationError("Access denied.")
    if actor["role"] == "bank_staff" and txn.bank_id != actor["bank_id"]:
        raise AuthorizationError("Access denied.")
    if actor["role"] not in {"customer", "bank_staff", "admin"}:
        raise AuthorizationError("Access denied.")


def _summary(db, txn: Transaction, include_truth: bool) -> dict:
    from database.models import Bank

    pred = txn.prediction
    verification = txn.verification
    bank = db.get(Bank, txn.bank_id)
    user = db.get(User, txn.user_id)
    item = {
        "id": txn.id,
        "ref": txn.txn_ref,
        "user_id": txn.user_id,
        "customer": user.full_name,
        "bank_id": txn.bank_id,
        "bank_code": bank.code,
        "bank_name": bank.name,
        "amount": float(txn.amount),
        "merchant_name": txn.merchant_name,
        "merchant_category": txn.merchant_category,
        "product_name": txn.product_name,
        "location": txn.location,
        "device_type": txn.device_type,
        "txn_time": txn.txn_time.isoformat() + "Z",
        "txn_time_display": fmt_dt(txn.txn_time),
        "payment_status": txn.payment_status,
        "source": txn.source,
        "probability": float(pred.probability) if pred else None,
        "risk_category": pred.risk_category if pred else None,
        "model_prediction": pred.model_prediction if pred else None,
        "indicators": json.loads(pred.indicators) if pred else [],
        "verification_status": verification.status if verification else "NOT_REQUIRED",
        "verification_id": verification.id if verification else None,
    }
    if include_truth:
        item["ground_truth"] = txn.ground_truth
    return item
