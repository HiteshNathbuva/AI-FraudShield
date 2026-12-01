"""Read-only queries over saved analyses: filtering, sorting, paging, and lookup."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import or_

from core.analysis import to_result
from core.utils import ist_to_utc
from database.connection import db_session
from database.models import TransactionAnalysis

SORT_OPTIONS = {
    "Newest first": (TransactionAnalysis.transaction_at.desc(), TransactionAnalysis.id.desc()),
    "Oldest first": (TransactionAnalysis.transaction_at.asc(), TransactionAnalysis.id.asc()),
    "Highest score": (TransactionAnalysis.probability.desc(), TransactionAnalysis.id.desc()),
    "Lowest score": (TransactionAnalysis.probability.asc(), TransactionAnalysis.id.asc()),
    "Highest amount": (TransactionAnalysis.amount.desc(), TransactionAnalysis.id.desc()),
}
VERDICT_FILTERS = {"All results": None, "Legitimate": "LEGITIMATE", "Potential fraud": "POTENTIAL_FRAUD"}
RISK_FILTERS = {"All risk levels": None, "LOW": "LOW", "MEDIUM": "MEDIUM", "HIGH": "HIGH"}


@dataclass
class HistoryFilters:
    search: str = ""
    verdict: str | None = None
    risk: str | None = None
    date_from: date | None = None  # IST calendar dates, inclusive
    date_to: date | None = None
    sort: str = "Newest first"


def _apply(query, filters: HistoryFilters):
    if filters.search.strip():
        term = f"%{filters.search.strip()}%"
        query = query.filter(or_(
            TransactionAnalysis.reference.ilike(term),
            TransactionAnalysis.external_id.ilike(term),
            TransactionAnalysis.transaction_city.ilike(term),
            TransactionAnalysis.home_city.ilike(term),
            TransactionAnalysis.merchant_category.ilike(term),
        ))
    if filters.verdict:
        query = query.filter(TransactionAnalysis.verdict == filters.verdict)
    if filters.risk:
        query = query.filter(TransactionAnalysis.risk_category == filters.risk)
    if filters.date_from:
        start = ist_to_utc(datetime.combine(filters.date_from, time.min))
        query = query.filter(TransactionAnalysis.transaction_at >= start)
    if filters.date_to:
        end = ist_to_utc(datetime.combine(filters.date_to + timedelta(days=1), time.min))
        query = query.filter(TransactionAnalysis.transaction_at < end)
    return query


def query_history(filters: HistoryFilters, page: int = 1, page_size: int = 25) -> tuple[list[dict], int]:
    page = max(1, page)
    with db_session() as db:
        base = _apply(db.query(TransactionAnalysis), filters)
        total = base.count()
        order = SORT_OPTIONS.get(filters.sort, SORT_OPTIONS["Newest first"])
        rows = base.order_by(*order).offset((page - 1) * page_size).limit(page_size).all()
        return [to_result(row) for row in rows], total


def get_by_reference(reference: str) -> dict | None:
    with db_session() as db:
        row = db.query(TransactionAnalysis).filter_by(reference=reference.strip()).one_or_none()
        return to_result(row) if row else None


def recent_references(limit: int = 200) -> list[str]:
    with db_session() as db:
        rows = db.query(TransactionAnalysis.reference).order_by(TransactionAnalysis.id.desc()).limit(limit).all()
        return [r[0] for r in rows]
