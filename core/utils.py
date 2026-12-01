"""Small shared helpers: time zones, money, and display formats. No database imports."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from config import IST_OFFSET

IST = timezone(IST_OFFSET)


def utcnow() -> datetime:
    """Naive UTC timestamp. All stored times are UTC and converted to IST for display."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def ist_now() -> datetime:
    """Naive IST timestamp used as the default transaction time in forms."""
    return datetime.now(IST).replace(tzinfo=None, second=0, microsecond=0)


def ist_to_utc(naive_ist: datetime) -> datetime:
    return (naive_ist - IST_OFFSET).replace(tzinfo=None)


def utc_to_ist(naive_utc: datetime) -> datetime:
    return (naive_utc + IST_OFFSET).replace(tzinfo=None)


def format_ist(naive_utc: datetime | None) -> str:
    if naive_utc is None:
        return "—"
    return utc_to_ist(naive_utc).strftime("%d %b %Y, %H:%M IST")


def format_ist_naive(naive_ist: datetime | None) -> str:
    if naive_ist is None:
        return "—"
    return naive_ist.strftime("%d %b %Y, %H:%M IST")


def money(value) -> Decimal:
    return Decimal(str(round(float(value), 2))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def inr(value) -> str:
    return f"₹{float(value):,.2f}"


def percent(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "Not available"
    return f"{value * 100:.{digits}f}%"


def days_ago(days: int) -> datetime:
    return utcnow() - timedelta(days=days)
