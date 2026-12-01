"""Validation, persistence, duplicates, history, dashboard numbers, CSV pipeline, and settings."""

from __future__ import annotations

import csv
import io
from datetime import timedelta

import pytest
from sqlalchemy import func

from config import DISCLAIMER
from core.analysis import analyze_batch, analyze_transaction, fingerprint
from core.csv_import import REQUIRED_COLUMNS, TEMPLATE_COLUMNS, inspect_csv, predictions_csv, template_csv
from core.dashboard import dashboard_stats
from core.history import HistoryFilters, get_by_reference, query_history
from core.settings import get_theme, save_theme
from core.utils import ist_now
from core.validation import validate_transaction
from database.connection import db_session, init_db, reset_engine
from database.models import TransactionAnalysis
from tests.helpers import risk_raw, typical_raw, yesterday_at


def _count() -> int:
    with db_session() as db:
        return db.query(func.count(TransactionAnalysis.id)).scalar()


# ---------- validation ----------

def test_valid_transaction_passes_validation():
    result = validate_transaction(typical_raw())
    assert result.ok and result.value.amount == 850


@pytest.mark.parametrize("overrides, message", [
    ({"amount": ""}, "Transaction amount (INR) must be a number."),
    ({"amount": 0}, "Transaction amount (INR) must be between"),
    ({"amount": -5}, "Transaction amount (INR) must be between"),
    ({"amount": "abc"}, "must be a number"),
    ({"customer_avg_amount": 0}, "Customer's typical purchase (INR) must be between"),
    ({"usual_hour_start": 21, "usual_hour_end": 9}, "Usual activity must end after it starts"),
    ({"usual_hour_end": 24}, "Usual activity ends (hour) must be between"),
    ({"recent_count": -1}, "Purchases in the previous 30 minutes must be between"),
    ({"recent_count": 2.5}, "must be a number"),
    ({"merchant_category": "Casino"}, "Merchant category must be one of"),
    ({"channel": "Fax"}, "Channel used must be one of"),
    ({"transaction_city": "P"}, "Transaction city must be"),
    ({"transaction_id": "bad id!"}, "Transaction ID may use"),
    ({"transaction_time": "not a time"}, "must look like"),
])
def test_invalid_inputs_are_explained(overrides, message):
    result = validate_transaction(typical_raw(**overrides))
    assert not result.ok
    assert any(message in e for e in result.errors), result.errors


def test_future_time_is_rejected():
    future = ist_now() + timedelta(days=2)
    result = validate_transaction(typical_raw(transaction_time=future))
    assert not result.ok and "cannot be in the future" in result.errors[0]


def test_large_amount_produces_a_warning_not_an_error():
    result = validate_transaction(typical_raw(amount=250000, customer_avg_amount=1000))
    assert result.ok and result.warnings


# ---------- persistence ----------

def test_analysis_is_saved_with_reference_inputs_and_model_version(fresh_db):
    result = analyze_transaction(validate_transaction(typical_raw()).value)
    assert result["status"] == "saved"
    assert result["reference"].startswith("FS-")
    assert result["model_version"]
    record = get_by_reference(result["reference"])
    assert record["amount"] == 850.0
    assert set(record["features"]) == {"amount", "hour", "amount_to_avg", "unusual_hour", "unfamiliar_location", "new_device", "recent_count", "merchant_code"}
    assert record["verdict"] in {"LEGITIMATE", "POTENTIAL_FRAUD"}


def test_invalid_input_creates_no_record(fresh_db):
    before = _count()
    result = validate_transaction(typical_raw(amount=-1))
    assert not result.ok
    assert _count() == before


def test_identical_submission_in_the_window_reuses_the_record(fresh_db):
    value = validate_transaction(typical_raw()).value
    first = analyze_transaction(value)
    before = _count()
    second = analyze_transaction(value)
    assert second["status"] == "duplicate_recent"
    assert second["reference"] == first["reference"]
    assert _count() == before


def test_repeated_external_id_returns_existing_record(fresh_db):
    first = analyze_transaction(validate_transaction(typical_raw(transaction_id="TXN-77")).value)
    other = validate_transaction(risk_raw(transaction_id="TXN-77")).value
    before = _count()
    second = analyze_transaction(other)
    assert second["status"] == "duplicate_id"
    assert second["reference"] == first["reference"]
    assert _count() == before


def test_fingerprint_ignores_seconds_but_not_amount():
    a = validate_transaction(typical_raw(transaction_time=yesterday_at(13, 15))).value
    b = validate_transaction(typical_raw(transaction_time=yesterday_at(13, 15).replace(second=40))).value
    c = validate_transaction(typical_raw(amount=851)).value
    assert fingerprint(a) == fingerprint(b)
    assert fingerprint(a) != fingerprint(c)


def test_schema_init_never_drops_existing_rows(fresh_db):
    analyze_transaction(validate_transaction(typical_raw()).value)
    before = _count()
    init_db()
    init_db()
    assert _count() == before


def test_records_survive_an_engine_restart(fresh_db):
    result = analyze_transaction(validate_transaction(typical_raw(transaction_id="RESTART-1")).value)
    reset_engine()
    init_db()
    assert get_by_reference(result["reference"]) is not None


def test_settings_round_trip_and_reject_unknown_theme(fresh_db):
    save_theme("light")
    assert get_theme() == "light"
    save_theme("dark")
    assert get_theme() == "dark"
    with pytest.raises(ValueError):
        save_theme("neon")


# ---------- dashboard and history ----------

def test_dashboard_is_empty_on_a_new_database(fresh_db):
    stats = dashboard_stats()
    assert stats["total"] == 0 and stats["flag_rate"] is None and stats["recent"] == []


def test_dashboard_numbers_match_stored_rows(fresh_db):
    analyze_batch([validate_transaction(typical_raw(transaction_id=f"L{i}", transaction_time=yesterday_at(10, i))).value for i in range(3)], source="form")
    analyze_batch([validate_transaction(risk_raw(transaction_id=f"F{i}", transaction_time=yesterday_at(3, i))).value for i in range(2)], source="form")
    stats = dashboard_stats()
    with db_session() as db:
        rows = db.query(TransactionAnalysis).all()
    assert stats["total"] == len(rows) == 5
    assert stats["legitimate"] == sum(r.verdict == "LEGITIMATE" for r in rows)
    assert stats["potential_fraud"] == sum(r.verdict == "POTENTIAL_FRAUD" for r in rows)
    assert stats["flag_rate"] == pytest.approx(stats["potential_fraud"] / stats["total"])
    assert sum(stats["risk_counts"].values()) == stats["total"]
    assert stats["trend_valid"] is False or len({t["date"] for t in stats["trend"]}) >= 2


def test_history_filters_sort_and_paginate(fresh_db):
    analyze_batch([validate_transaction(typical_raw(transaction_id=f"H{i}", transaction_time=yesterday_at(10, i))).value for i in range(12)], source="form")
    analyze_batch([validate_transaction(risk_raw(transaction_id=f"R{i}", transaction_time=yesterday_at(3, i))).value for i in range(3)], source="form")
    rows, total = query_history(HistoryFilters(), page=1, page_size=10)
    assert total == 15 and len(rows) == 10
    rows2, _ = query_history(HistoryFilters(), page=2, page_size=10)
    assert len(rows2) == 5 and not {r["reference"] for r in rows} & {r["reference"] for r in rows2}
    everything, _ = query_history(HistoryFilters(), page=1, page_size=100)
    expected_fraud = sum(r["verdict"] == "POTENTIAL_FRAUD" for r in everything)
    fraud, fraud_total = query_history(HistoryFilters(verdict="POTENTIAL_FRAUD"), page=1, page_size=100)
    assert fraud_total == expected_fraud == len(fraud)
    assert all(r["verdict"] == "POTENTIAL_FRAUD" for r in fraud)
    searched, s_total = query_history(HistoryFilters(search="H1"), page=1, page_size=100)
    assert s_total == sum("H1" in (r["external_id"] or "") for r in everything)
    assert all("H1" in r["external_id"] for r in searched)
    high_first, _ = query_history(HistoryFilters(sort="Highest score"))
    scores = [r["probability"] for r in high_first]
    assert scores == sorted(scores, reverse=True)
    none_rows, none_total = query_history(HistoryFilters(risk="MEDIUM", search="no-such-thing"))
    assert none_total == 0 and none_rows == []


# ---------- CSV pipeline ----------

def _csv_bytes(rows, header=TEMPLATE_COLUMNS) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def _row(raw: dict) -> list:
    return [raw.get(c, "") for c in TEMPLATE_COLUMNS]


def test_template_parses_with_no_problems():
    report = inspect_csv(template_csv())
    assert report.format_ok and not report.invalid_rows and len(report.valid_rows) == 2


def test_missing_required_column_stops_processing():
    header = [c for c in TEMPLATE_COLUMNS if c != "amount"]
    report = inspect_csv(_csv_bytes([[""] * len(header)], header=header))
    assert not report.format_ok
    assert report.missing_columns == ["amount"]
    assert report.rows == []


def test_optional_transaction_id_may_be_absent():
    header = [c for c in TEMPLATE_COLUMNS if c != "transaction_id"]
    row = typical_raw(); row.pop("transaction_id")
    report = inspect_csv(_csv_bytes([[row.get(c, "") for c in header]], header=header))
    assert report.format_ok and len(report.valid_rows) == 1


def test_invalid_rows_are_skipped_and_valid_rows_processed(fresh_db):
    good = typical_raw(transaction_time=yesterday_at(13, 15).strftime("%Y-%m-%d %H:%M"))
    bad = typical_raw(amount="oops", transaction_time="2026-11-28 10:00")
    blank = {c: "" for c in TEMPLATE_COLUMNS}
    data = _csv_bytes([_row(good), _row(bad), _row(blank), _row(good)])
    report = inspect_csv(data)
    assert len(report.valid_rows) == 2
    assert len(report.invalid_rows) == 1 and report.invalid_rows[0].line == 3
    assert report.rows[2].blank
    results = analyze_batch([r.value for r in report.valid_rows], source="csv", source_file="t.csv")
    assert len(results) == 2


def test_csv_and_form_use_the_same_pipeline(fresh_db):
    form_value = validate_transaction(risk_raw(transaction_time=yesterday_at(3, 40))).value
    form_result = analyze_transaction(form_value)
    csv_report = inspect_csv(_csv_bytes([_row({**risk_raw(transaction_time=yesterday_at(3, 40)), "transaction_time": yesterday_at(3, 40).strftime("%Y-%m-%d %H:%M")})]))
    assert csv_report.valid_rows, csv_report.rows[0].problems
    csv_result = analyze_batch([csv_report.valid_rows[0].value], source="csv")[0]
    assert csv_result["features"] == form_result["features"]
    assert csv_result["probability"] == form_result["probability"]
    assert csv_result["verdict"] == form_result["verdict"]


def test_prediction_export_neutralises_spreadsheet_formulas(fresh_db):
    assert not validate_transaction(typical_raw(transaction_id="=HYPERLINK(1)")).ok  # IDs are restricted
    result = analyze_transaction(validate_transaction(typical_raw(transaction_city="=CMD|x", transaction_id="SAFE-1")).value)
    data = predictions_csv([(2, result)]).decode("utf-8")
    assert "'=CMD|x" in data and ",=CMD" not in data
    header = data.splitlines()[0].split(",")
    assert "reference" in header and "verdict" in header


def test_non_utf8_and_empty_files_are_reported_not_raised():
    assert inspect_csv(b"").fatal
    assert "UTF-8" in inspect_csv("amount\n£5".encode("latin-1")).fatal


def test_oversized_row_count_is_refused(monkeypatch):
    import core.csv_import as csv_import

    monkeypatch.setattr(csv_import, "CSV_MAX_ROWS", 2)
    data = _csv_bytes([_row(typical_raw(transaction_time="2026-11-28 10:00")) for _ in range(3)])
    assert "limit is 2" in inspect_csv(data).fatal


def test_disclaimer_text_is_verbatim():
    assert DISCLAIMER == (
        "AI FraudShield provides machine learning-based risk predictions. A potential fraud "
        "prediction is not confirmation of fraud. Further verification may be required."
    )
    assert REQUIRED_COLUMNS[0] == "transaction_time"
