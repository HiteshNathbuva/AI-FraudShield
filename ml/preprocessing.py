"""Behavioral feature contract. The fraud label is never a feature."""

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

FORBIDDEN_KEYS = {"fraud_label", "ground_truth", "label", "class", "Fraud_Label", "Class"}


def merchant_code(category: str) -> int:
    try:
        return MERCHANT_CATEGORIES.index(category)
    except ValueError:
        return 0


def to_frame(records: list[dict]) -> pd.DataFrame:
    clean = []
    for record in records:
        overlap = FORBIDDEN_KEYS.intersection(record)
        if overlap:
            raise ValueError(f"Refusing model input that includes label fields: {sorted(overlap)}")
        clean.append({name: float(record[name]) for name in FEATURES})
    return pd.DataFrame(clean, columns=FEATURES)


def explain(features: dict) -> list[str]:
    notes = []
    ratio = float(features["amount_to_avg"])
    if ratio >= 3:
        notes.append(f"Amount is {ratio:.1f}× this customer’s average purchase")
    if int(features["unusual_hour"]):
        notes.append("Time is outside the customer’s usual hours")
    if int(features["unfamiliar_location"]):
        notes.append("City does not match the customer’s usual city")
    if int(features["new_device"]):
        notes.append("Channel or device is new for this customer")
    if int(features["recent_count"]) >= 3:
        notes.append("Several transactions landed in a short window")
    category = MERCHANT_CATEGORIES[int(features["merchant_code"])] if float(features["merchant_code"]) < len(MERCHANT_CATEGORIES) else "Other"
    if category in {"Electronics", "Travel"} and ratio >= 2:
        notes.append(f"{category} spend is elevated versus the customer’s average")
    if not notes:
        notes.append("No behavioral anomaly versus this customer’s profile")
    return notes
