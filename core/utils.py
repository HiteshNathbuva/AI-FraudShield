"""Small shared helpers. No database imports."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

IST = timezone(timedelta(hours=5, minutes=30))


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def ist_hour(dt: datetime) -> int:
    return as_utc(dt).astimezone(IST).hour


def fmt_dt(dt: datetime | None) -> str:
    if dt is None:
        return "—"
    return as_utc(dt).astimezone(IST).strftime("%d %b %Y, %H:%M:%S IST")


def money(value) -> Decimal:
    return Decimal(str(round(float(value), 2))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def probability(value) -> Decimal:
    return Decimal(f"{float(value):.4f}")


def inr(value) -> str:
    return f"₹{float(value):,.2f}"
