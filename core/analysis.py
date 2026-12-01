"""Analyse transactions: validated inputs -> model features -> prediction -> saved record.

Single-transaction analysis and CSV analysis both call `analyze_batch`, so there is
one code path for feature building, scoring, duplicate handling, and persistence.
"""

from __future__ import annotations

import hashlib
import json
import logging
import secrets
from datetime import timedelta
from typing import Any

from config import DUPLICATE_WINDOW_SECONDS
from core.utils import ist_to_utc, utc_to_ist, utcnow
from core.validation import TransactionInput
from database.connection import db_session
from database.models import TransactionAnalysis
from ml.predict import ModelUnavailableError, describe, score_rows
from ml.preprocessing import build_features

_LOG = logging.getLogger("fraudshield.analysis")


class AnalysisError(RuntimeError):
    """Raised when a batch cannot be analysed. The message is safe to show to users."""


def _features_for(inp: TransactionInput) -> dict:
    return build_features(
        amount=inp.amount,
        customer_avg_amount=inp.customer_avg_amount,
        hour_ist=inp.transaction_hour,
        usual_hour_start=inp.usual_hour_start,
        usual_hour_end=inp.usual_hour_end,
        transaction_city=inp.transaction_city,
        home_city=inp.home_city,
        channel=inp.channel,
        usual_channel=inp.usual_channel,
        recent_count=inp.recent_count,
        merchant_category=inp.merchant_category,
    )


def fingerprint(inp: TransactionInput) -> str:
    """Identical submissions produce the same fingerprint (time is compared to the minute)."""
    payload = {
        "amount": round(inp.amount, 2),
        "avg": round(inp.customer_avg_amount, 2),
        "time": inp.transaction_time.replace(second=0, microsecond=0).isoformat(),
        "hours": [inp.usual_hour_start, inp.usual_hour_end],
        "merchant": inp.merchant_category,
        "cities": [inp.transaction_city.casefold(), inp.home_city.casefold()],
        "channels": [inp.channel, inp.usual_channel],
        "recent": inp.recent_count,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _new_reference(db) -> str:
    for _ in range(5):
        candidate = f"FS-{utcnow():%Y%m%d}-{secrets.token_hex(3).upper()}"
        if db.query(TransactionAnalysis.id).filter_by(reference=candidate).first() is None:
            return candidate
    raise AnalysisError("Could not allocate a transaction reference. Please try again.")


def to_result(row: TransactionAnalysis, status: str = "saved") -> dict[str, Any]:
    """Plain dictionary for the UI, CSV export, and tests. Times are shown in IST."""
    features = json.loads(row.features_json)
    return {
        "status": status,
        "reference": row.reference,
        "external_id": row.external_id or "",
        "source": row.source,
        "source_file": row.source_file or "",
        "created_at": utc_to_ist(row.created_at),
        "transaction_at": utc_to_ist(row.transaction_at),
        "amount": float(row.amount),
        "customer_avg_amount": float(row.customer_avg_amount),
        "transaction_hour": row.transaction_hour_ist,
        "usual_hour_start": row.usual_hour_start,
        "usual_hour_end": row.usual_hour_end,
        "merchant_category": row.merchant_category,
        "transaction_city": row.transaction_city,
        "home_city": row.home_city,
        "channel": row.channel,
        "usual_channel": row.usual_channel,
        "recent_count": row.recent_count,
        "features": features,
        "probability": float(row.probability),
        "risk_category": row.risk_category,
        "verdict": row.verdict,
        "indicators": json.loads(row.indicators),
        "model_algorithm": row.model_algorithm,
        "model_version": row.model_version,
    }


def analyze_batch(inputs: list[TransactionInput], *, source: str, source_file: str | None = None) -> list[dict]:
    """Score and save many transactions. Returns one result per input, in order."""
    if not inputs:
        return []
    features = [_features_for(inp) for inp in inputs]
    try:
        probabilities = score_rows(features)
    except Exception as exc:  # noqa: BLE001 - surfaced as a safe, specific message
        if isinstance(exc, ModelUnavailableError):
            raise
        _LOG.exception("Scoring failed for a batch of %d transactions", len(inputs))
        raise AnalysisError("The model could not score these transactions. The details were logged.") from exc

    results: list[dict] = []
    window_start = utcnow() - timedelta(seconds=DUPLICATE_WINDOW_SECONDS)
    with db_session() as db:
        for inp, feature_row, probability in zip(inputs, features, probabilities):
            description = describe(feature_row, probability)
            if inp.external_id:
                existing = db.query(TransactionAnalysis).filter_by(external_id=inp.external_id).one_or_none()
                if existing is not None:
                    results.append(to_result(existing, status="duplicate_id"))
                    continue
            digest = fingerprint(inp)
            recent = (
                db.query(TransactionAnalysis)
                .filter(TransactionAnalysis.fingerprint == digest, TransactionAnalysis.created_at >= window_start)
                .order_by(TransactionAnalysis.id.desc())
                .first()
            )
            if recent is not None:
                results.append(to_result(recent, status="duplicate_recent"))
                continue
            row = TransactionAnalysis(
                reference=_new_reference(db),
                external_id=inp.external_id,
                source=source,
                source_file=source_file,
                fingerprint=digest,
                created_at=utcnow(),
                transaction_at=ist_to_utc(inp.transaction_time),
                amount=inp.amount,
                customer_avg_amount=inp.customer_avg_amount,
                transaction_hour_ist=inp.transaction_hour,
                usual_hour_start=inp.usual_hour_start,
                usual_hour_end=inp.usual_hour_end,
                merchant_category=inp.merchant_category,
                transaction_city=inp.transaction_city,
                home_city=inp.home_city,
                channel=inp.channel,
                usual_channel=inp.usual_channel,
                recent_count=inp.recent_count,
                features_json=json.dumps(feature_row, sort_keys=True),
                probability=description["probability"],
                risk_category=description["risk_category"],
                verdict=description["verdict"],
                indicators=json.dumps(description["indicators"]),
                model_algorithm=description["model_algorithm"],
                model_version=description["model_version"],
            )
            db.add(row)
            db.flush()
            results.append(to_result(row, status="saved"))
    _LOG.info("Analysed %d transaction(s) from %s", len(results), source)
    return results


def analyze_transaction(inp: TransactionInput) -> dict:
    return analyze_batch([inp], source="form")[0]
