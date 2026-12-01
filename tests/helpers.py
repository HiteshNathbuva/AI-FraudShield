"""Shared transaction builders for the tests."""

from __future__ import annotations

from datetime import datetime, timedelta

from core.utils import ist_now


def yesterday_at(hour: int, minute: int = 0) -> datetime:
    base = (ist_now() - timedelta(days=1)).date()
    return datetime(base.year, base.month, base.day, hour, minute)


def typical_raw(**overrides) -> dict:
    raw = {
        "transaction_id": "",
        "transaction_time": yesterday_at(13, 15),
        "amount": 850,
        "customer_avg_amount": 900,
        "usual_hour_start": 9,
        "usual_hour_end": 21,
        "merchant_category": "Groceries",
        "transaction_city": "Pune",
        "home_city": "Pune",
        "channel": "Mobile App",
        "usual_channel": "Mobile App",
        "recent_count": 0,
    }
    raw.update(overrides)
    return raw


def risk_raw(**overrides) -> dict:
    raw = typical_raw(
        transaction_time=yesterday_at(3, 40),
        amount=95000,
        customer_avg_amount=1200,
        merchant_category="Electronics",
        transaction_city="Mumbai",
        channel="Web",
        recent_count=5,
    )
    raw.update(overrides)
    return raw
