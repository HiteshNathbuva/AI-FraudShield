"""Validate one transaction. The form and CSV rows both pass through this module.

Validation returns human-readable messages. It never raises for bad user input and
never touches the database, so an invalid transaction cannot create a record.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Mapping

from config import MAX_AMOUNT_INR, TRAINING_AMOUNT_MAX_INR
from core.utils import IST, ist_now
from ml.preprocessing import CHANNELS, MERCHANT_CATEGORIES

FIELD_LABELS = {
    "transaction_id": "Transaction ID",
    "amount": "Transaction amount (INR)",
    "customer_avg_amount": "Customer's typical purchase (INR)",
    "transaction_time": "Transaction date and time (IST)",
    "usual_hour_start": "Usual activity starts (hour)",
    "usual_hour_end": "Usual activity ends (hour)",
    "merchant_category": "Merchant category",
    "transaction_city": "Transaction city",
    "home_city": "Customer's home city",
    "channel": "Channel used",
    "usual_channel": "Customer's usual channel",
    "recent_count": "Purchases in the previous 30 minutes",
}

_ID_PATTERN = re.compile(r"^[A-Za-z0-9._\-]{1,64}$")
_TIME_FORMATS = ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%d-%m-%Y %H:%M", "%d/%m/%Y %H:%M")
_MAX_PAST = timedelta(days=3650)


@dataclass(frozen=True)
class TransactionInput:
    amount: float
    customer_avg_amount: float
    transaction_time: datetime  # naive IST
    usual_hour_start: int
    usual_hour_end: int
    merchant_category: str
    transaction_city: str
    home_city: str
    channel: str
    usual_channel: str
    recent_count: int
    external_id: str | None = None

    @property
    def transaction_hour(self) -> int:
        return self.transaction_time.hour


@dataclass
class Validation:
    value: TransactionInput | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.value is not None and not self.errors


def _clean_text(raw: Any) -> str:
    return " ".join(str(raw if raw is not None else "").split())


def _parse_number(raw: Any) -> float:
    if isinstance(raw, bool):
        raise ValueError
    if isinstance(raw, (int, float)):
        return float(raw)
    text = _clean_text(raw).replace("₹", "").replace(",", "").replace("INR", "").strip()
    if not text:
        raise ValueError
    return float(text)


def _parse_int(raw: Any) -> int:
    value = _parse_number(raw)
    if value != int(value):
        raise ValueError
    return int(value)


def parse_time(raw: Any) -> datetime:
    """Accept datetimes, ISO strings, or common day-first formats. Result is naive IST."""
    if isinstance(raw, datetime):
        if raw.tzinfo is not None:
            return raw.astimezone(IST).replace(tzinfo=None, second=0, microsecond=0)
        return raw.replace(second=0, microsecond=0)
    text = _clean_text(raw)
    for fmt in _TIME_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError from exc
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(IST).replace(tzinfo=None)
    return parsed.replace(second=0, microsecond=0)


def validate_transaction(raw: Mapping[str, Any], now: datetime | None = None) -> Validation:
    now = now or ist_now()
    errors: list[str] = []
    warnings: list[str] = []
    values: dict[str, Any] = {}

    def label(key: str) -> str:
        return FIELD_LABELS[key]

    def number(key: str, minimum: float, maximum: float, *, integer: bool = False) -> float | int | None:
        try:
            value = _parse_int(raw.get(key)) if integer else _parse_number(raw.get(key))
        except (ValueError, TypeError):
            errors.append(f"{label(key)} must be a number.")
            return None
        if not minimum <= value <= maximum:
            errors.append(f"{label(key)} must be between {minimum:,.0f} and {maximum:,.0f}.")
            return None
        return value

    def choice(key: str, options: list[str]) -> str | None:
        value = _clean_text(raw.get(key))
        if value not in options:
            errors.append(f"{label(key)} must be one of: {', '.join(options)}.")
            return None
        return value

    def text(key: str, minimum: int = 2, maximum: int = 80) -> str | None:
        value = _clean_text(raw.get(key))
        if not minimum <= len(value) <= maximum:
            errors.append(f"{label(key)} must be {minimum}–{maximum} characters.")
            return None
        return value

    values["amount"] = number("amount", 1, MAX_AMOUNT_INR)
    if values["amount"] is not None and values["amount"] > TRAINING_AMOUNT_MAX_INR:
        warnings.append(
            f"The amount is above ₹{TRAINING_AMOUNT_MAX_INR:,.0f}, the largest value in the model's training range. "
            "The score is less reliable for this amount."
        )
    values["customer_avg_amount"] = number("customer_avg_amount", 1, MAX_AMOUNT_INR)
    values["usual_hour_start"] = number("usual_hour_start", 0, 23, integer=True)
    values["usual_hour_end"] = number("usual_hour_end", 0, 23, integer=True)
    if values["usual_hour_start"] is not None and values["usual_hour_end"] is not None:
        if values["usual_hour_start"] >= values["usual_hour_end"]:
            errors.append("Usual activity must end after it starts (for example 10 to 19).")
    values["recent_count"] = number("recent_count", 0, 100, integer=True)

    try:
        time_value = parse_time(raw.get("transaction_time"))
    except (ValueError, TypeError):
        errors.append(f"{label('transaction_time')} must look like 2026-12-01 14:30.")
        time_value = None
    if time_value is not None:
        if time_value > now + timedelta(minutes=5):
            errors.append("The transaction time cannot be in the future.")
        elif now - time_value > _MAX_PAST:
            errors.append("The transaction time is more than 10 years in the past.")
        else:
            values["transaction_time"] = time_value

    values["merchant_category"] = choice("merchant_category", MERCHANT_CATEGORIES)
    values["channel"] = choice("channel", CHANNELS)
    values["usual_channel"] = choice("usual_channel", CHANNELS)
    values["transaction_city"] = text("transaction_city")
    values["home_city"] = text("home_city")

    external = _clean_text(raw.get("transaction_id"))
    if external and not _ID_PATTERN.match(external):
        errors.append("Transaction ID may use letters, numbers, dots, dashes, and underscores (max 64).")
        external = ""
    values["external_id"] = external or None

    if errors or any(values.get(key) is None for key in (
        "amount", "customer_avg_amount", "usual_hour_start", "usual_hour_end", "recent_count",
        "transaction_time", "merchant_category", "channel", "usual_channel", "transaction_city", "home_city",
    )):
        return Validation(None, errors, warnings)

    value = TransactionInput(
        amount=float(values["amount"]),
        customer_avg_amount=float(values["customer_avg_amount"]),
        transaction_time=values["transaction_time"],
        usual_hour_start=int(values["usual_hour_start"]),
        usual_hour_end=int(values["usual_hour_end"]),
        merchant_category=values["merchant_category"],
        transaction_city=values["transaction_city"],
        home_city=values["home_city"],
        channel=values["channel"],
        usual_channel=values["usual_channel"],
        recent_count=int(values["recent_count"]),
        external_id=values["external_id"],
    )
    return Validation(value, [], warnings)
