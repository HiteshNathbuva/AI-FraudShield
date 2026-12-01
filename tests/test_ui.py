"""Page-level checks through Streamlit's AppTest: content, validation, duplicates, and theme."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from config import DISCLAIMER
from database.connection import db_session
from database.models import TransactionAnalysis
from tests.helpers import risk_raw, typical_raw, yesterday_at

HARNESS = str(Path(__file__).parent / "harness" / "view_harness.py")
ROOT = Path(__file__).resolve().parents[1]


def _page(name: str, monkeypatch=None) -> AppTest:
    import os

    os.environ["FS_PAGE"] = name
    at = AppTest.from_file(HARNESS, default_timeout=90)
    at.run()
    return at


def _texts(at: AppTest) -> str:
    parts = [m.value for m in at.markdown] + [e.value for e in at.error] + [i.value for i in at.info] + [w.value for w in at.warning] + [s.value for s in at.success] + [c.value for c in at.caption]
    return "\n".join(str(p) for p in parts)


def _count() -> int:
    with db_session() as db:
        return db.query(TransactionAnalysis).count()


def _fill(at: AppTest, raw: dict) -> None:
    at.number_input(key="f_amount").set_value(float(raw["amount"]))
    at.number_input(key="f_avg").set_value(float(raw["customer_avg_amount"]))
    when = raw["transaction_time"]
    at.date_input(key="f_date").set_value(when.date())
    at.time_input(key="f_time_clock").set_value(when.time())
    at.selectbox(key="f_merchant").set_value(raw["merchant_category"])
    at.selectbox(key="f_channel").set_value(raw["channel"])
    at.selectbox(key="f_usual_channel").set_value(raw["usual_channel"])
    at.selectbox(key="f_hour_start").set_value(raw["usual_hour_start"])
    at.selectbox(key="f_hour_end").set_value(raw["usual_hour_end"])
    at.text_input(key="f_txn_city").set_value(raw["transaction_city"])
    at.text_input(key="f_home_city").set_value(raw["home_city"])
    at.number_input(key="f_recent").set_value(int(raw["recent_count"]))
    at.text_input(key="f_txn_id").set_value(raw.get("transaction_id") or "")


def _submit(at: AppTest) -> AppTest:
    button = [b for b in at.button if b.label == "Analyze transaction"]
    assert button, "analyze submit button missing"
    button[0].click()
    return at.run()


@pytest.fixture()
def ui_db(fresh_db):
    return True


def test_dashboard_onboarding_when_empty(ui_db):
    at = _page("dashboard")
    assert not at.exception
    assert "No transactions analysed yet" in _texts(at)
    assert any("Analyze a New Transaction" == b.label for b in at.button)


def test_dashboard_numbers_after_saving(ui_db):
    at = _page("analyze")
    _fill(at, typical_raw(transaction_time=yesterday_at(13, 15)))
    _submit(at)
    assert _count() == 1
    at = _page("dashboard")
    text = _texts(at)
    assert "Total analysed" in text and "Potential-fraud flag rate" in text
    assert "0 flagged ÷ 1 analysed" in text  # the typical example is legitimate


def test_analyze_rejects_invalid_input_without_saving(ui_db):
    at = _page("analyze")
    _fill(at, typical_raw())
    at.number_input(key="f_amount").set_value(None)
    _submit(at)
    assert not at.exception
    assert "must be a number" in _texts(at)
    assert _count() == 0


def test_analyze_shows_exact_verdict_wording_and_disclaimer(ui_db):
    at = _page("analyze")
    _fill(at, risk_raw(transaction_time=yesterday_at(3, 40)))
    _submit(at)
    text = _texts(at)
    assert "POTENTIAL FRAUD DETECTED" in text
    assert DISCLAIMER in " ".join(m.value for m in at.markdown)
    assert "not a confirmed fraud finding" in " ".join(m.value for m in at.markdown)
    assert "LEGITIMATE TRANSACTION" not in " ".join(m.value for m in at.markdown)
    assert _count() == 1


def test_legitimate_example_and_duplicate_notice(ui_db):
    at = _page("analyze")
    _fill(at, typical_raw(transaction_time=yesterday_at(13, 15)))
    _submit(at)
    text = " ".join(m.value for m in at.markdown)
    assert "LEGITIMATE TRANSACTION" in text
    assert _count() == 1
    _submit(at)
    assert "No new record was created" in _texts(at)
    assert _count() == 1


def test_history_empty_state_and_listing(ui_db):
    at = _page("history")
    assert "No saved analyses yet" in _texts(at)
    at = _page("analyze")
    _fill(at, typical_raw(transaction_time=yesterday_at(13, 15)))
    _submit(at)
    at = _page("history")
    assert not at.exception
    assert "Showing 1–1 of 1" in _texts(at)


def test_performance_page_separates_synthetic_and_real(ui_db):
    at = _page("performance")
    text = _texts(at)
    assert not at.exception
    assert "Synthetic-data caveat" in text
    assert "Not available" in text
    assert "Real external benchmark" in " ".join(m.value for m in at.markdown)


def test_theme_preference_is_saved_and_applied(ui_db):
    import streamlit as st

    from components.theme import set_theme
    from core.settings import get_theme

    at = _page("settings")
    assert not at.exception
    assert "Appearance" in _texts(at)
    # AppTest cannot drive segmented controls; this exercises the same callback the widget uses.
    set_theme("light")
    assert get_theme() == "light"
    assert st.session_state["theme"] == "light"
    set_theme("dark")
    assert get_theme() == "dark"


def test_analysis_fails_safely_when_model_is_missing(ui_db, model_env, tmp_path):
    model_env.setenv("FRAUDSHIELD_MODEL", str(tmp_path / "missing.joblib"))
    at = _page("analyze")
    _fill(at, typical_raw(transaction_time=yesterday_at(13, 15)))
    _submit(at)
    assert not at.exception
    assert "Analysis is unavailable" in _texts(at)
    assert _count() == 0


def test_no_traceback_text_reaches_the_user(ui_db):
    at = _page("analyze")
    _fill(at, typical_raw(transaction_time=yesterday_at(13, 15), amount=1e9))
    _submit(at)
    assert "Traceback" not in _texts(at)
    assert not at.exception


@pytest.mark.parametrize("label, expect", [
    ("Load a typical example", 850.0),
    ("Load a high-risk example", 95000.0),
])
def test_example_buttons_fill_the_form_and_analyse(ui_db, label, expect):
    at = _page("analyze")
    [b for b in at.button if b.label == label][0].click()
    at.run()
    assert not at.exception
    assert at.number_input(key="f_amount").value == expect
    _submit(at)
    assert not at.exception
    assert "Risk result" in " ".join(m.value for m in at.markdown)


def test_history_detail_shows_malicious_city_as_literal_text(ui_db):
    """End to end: a markup-like city is saved, then rendered in History as text, not HTML."""
    payload = "<img src=x onerror=alert(1)>"
    at = _page("analyze")
    _fill(at, typical_raw(transaction_time=yesterday_at(13, 15), transaction_city=payload))
    _submit(at)
    assert _count() == 1
    with db_session() as db:
        reference = db.query(TransactionAnalysis.reference).one()[0]

    at = _page("history")
    at.selectbox(key="h_open").set_value(reference)
    at.run()
    assert not at.exception
    markdown = "\n".join(m.value for m in at.markdown)
    assert "<img src=x" not in markdown
    assert "&lt;img src=x onerror=alert(1)&gt;" in markdown
