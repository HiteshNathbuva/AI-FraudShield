"""Dashboard numbers. Everything is computed from stored analyses; nothing is invented."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta

from core.analysis import to_result
from core.utils import IST_OFFSET, utcnow
from database.connection import db_session
from database.models import TransactionAnalysis

TREND_DAYS = 60


def dashboard_stats() -> dict:
    with db_session() as db:
        rows = db.query(TransactionAnalysis).order_by(TransactionAnalysis.id.desc()).all()
        total = len(rows)
        verdicts = Counter(r.verdict for r in rows)
        risks = Counter(r.risk_category for r in rows)
        flagged = verdicts.get("POTENTIAL_FRAUD", 0)
        legit = verdicts.get("LEGITIMATE", 0)

        cutoff = utcnow() - timedelta(days=TREND_DAYS)
        daily: dict = defaultdict(lambda: {"count": 0, "amount": 0.0, "flagged": 0})
        distinct_days = set()
        for r in rows:
            if r.transaction_at < cutoff:
                continue
            day = (r.transaction_at + IST_OFFSET).date()
            distinct_days.add(day)
            daily[day]["count"] += 1
            daily[day]["amount"] += float(r.amount)
            daily[day]["flagged"] += 1 if r.verdict == "POTENTIAL_FRAUD" else 0
        recent = [to_result(r) for r in rows[:8]]

    trend = [
        {"date": day, "count": v["count"], "amount": round(v["amount"], 2), "flagged": v["flagged"]}
        for day, v in sorted(daily.items())
    ]
    return {
        "total": total,
        "legitimate": legit,
        "potential_fraud": flagged,
        "flag_rate": (flagged / total) if total else None,
        "risk_counts": {level: risks.get(level, 0) for level in ("LOW", "MEDIUM", "HIGH")},
        "recent": recent,
        "trend": trend,
        "trend_valid": len(distinct_days) >= 2,
        "trend_days": TREND_DAYS,
        "average_amount": round(sum(float(r.amount) for r in rows) / total, 2) if total else None,
    }
