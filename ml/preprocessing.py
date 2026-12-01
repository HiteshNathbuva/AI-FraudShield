"""Feature contract for the behavioral model, shared by training, scoring, and the UI.

Every model input is derived here from plain transaction and profile values, so the
single-transaction form and the CSV upload use exactly the same arithmetic. The fraud
label is never a feature.
"""

from __future__ import annotations

import pandas as pd

FEATURES = [
    "amount",
    "hour",
    "amount_to_avg",
    "unusual_hour",
    "unfamiliar_location",
    "new_device",
    "recent_count",
    "merchant_code",
]

MERCHANT_CATEGORIES = [
    "Groceries",
    "Food",
    "Fuel",
    "Pharmacy",
    "Utilities",
    "Shopping",
    "Electronics",
    "Travel",
]

CHANNELS = ["Mobile App", "Web", "POS Terminal", "UPI"]

FORBIDDEN_KEYS = {"fraud_label", "ground_truth", "label", "class", "Fraud_Label", "Class"}


def merchant_code(category: str) -> int:
    """Strict lookup: an unknown category is an input error, never a silent default."""
    try:
        return MERCHANT_CATEGORIES.index(category)
    except ValueError as exc:
        raise ValueError(f"Unknown merchant category: {category!r}") from exc


def _same_place(left: str, right: str) -> bool:
    return " ".join(left.split()).casefold() == " ".join(right.split()).casefold()


def build_features(
    *,
    amount: float,
    customer_avg_amount: float,
    hour_ist: int,
    usual_hour_start: int,
    usual_hour_end: int,
    transaction_city: str,
    home_city: str,
    channel: str,
    usual_channel: str,
    recent_count: int,
    merchant_category: str,
) -> dict:
    """Turn raw inputs into the 8 model features. Callers validate ranges first."""
    avg = float(customer_avg_amount)
    if avg <= 0:
        raise ValueError("Customer average amount must be positive.")
    hour = int(hour_ist)
    return {
        "amount": round(float(amount), 2),
        "hour": hour,
        "amount_to_avg": round(float(amount) / avg, 4),
        "unusual_hour": 0 if int(usual_hour_start) <= hour <= int(usual_hour_end) else 1,
        "unfamiliar_location": 0 if _same_place(transaction_city, home_city) else 1,
        "new_device": 0 if channel == usual_channel else 1,
        "recent_count": int(recent_count),
        "merchant_code": merchant_code(merchant_category),
    }


def to_frame(records: list[dict]) -> pd.DataFrame:
    clean = []
    for record in records:
        overlap = FORBIDDEN_KEYS.intersection(record)
        if overlap:
            raise ValueError(f"Refusing model input that includes label fields: {sorted(overlap)}")
        clean.append({name: float(record[name]) for name in FEATURES})
    return pd.DataFrame(clean, columns=FEATURES)


def explain(features: dict) -> list[str]:
    """Plain-language signals behind a score. These describe the inputs, not proof of fraud."""
    notes = []
    ratio = float(features["amount_to_avg"])
    if ratio >= 3:
        notes.append(f"Amount is {ratio:.1f}× the customer’s average purchase")
    if int(features["unusual_hour"]):
        notes.append("Transaction time is outside the customer’s usual hours")
    if int(features["unfamiliar_location"]):
        notes.append("Transaction city differs from the customer’s home city")
    if int(features["new_device"]):
        notes.append("Channel differs from the customer’s usual channel")
    if int(features["recent_count"]) >= 3:
        notes.append("Several purchases in the previous 30 minutes")
    index = int(features["merchant_code"])
    category = MERCHANT_CATEGORIES[index] if 0 <= index < len(MERCHANT_CATEGORIES) else "Other"
    if category in {"Electronics", "Travel"} and ratio >= 2:
        notes.append(f"{category} spend is elevated versus the customer’s average")
    if not notes:
        notes.append("No unusual behavioral signal compared with the customer’s profile")
    return notes
