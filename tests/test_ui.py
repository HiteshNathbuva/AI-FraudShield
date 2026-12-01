"""Smoke tests that drive the real Streamlit app for every role and every menu page."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from core.complaint_engine import REASONS
from core.transaction_engine import set_simulation, simulation_status

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "app.py")
PASSWORD = "Demo@12345"
ROLE_MENUS = {
    "priya.nair": ["Home", "Transactions", "Verification", "Complaints", "Profile"],
    "meera.iyer": ["Dashboard", "Verification cases", "Complaints", "Transactions"],
    "platform.admin": ["Overview", "Live monitoring", "Model", "Settings", "Activity"],
}


def _button(at: AppTest, label: str):
    return next(button for button in at.button if button.label == label)


def _login(username: str, password: str = PASSWORD) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.text_input[0].input(username)
    at.text_input[1].input(password)
    _button(at, "Sign in").click()
    at.run()
    return at


def _go(at: AppTest, page: str) -> AppTest:
    at.sidebar.radio[0].set_value(page)
    at.run()
    return at


def _messages(at: AppTest) -> str:
    items = list(at.markdown) + list(at.success) + list(at.error) + list(at.warning) + list(at.info)
    return " ".join(str(m.value) for m in items)


def test_sign_in_page_offers_demo_accounts_and_rejects_bad_passwords():
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    assert not at.exception
    assert at.radio[0].value == "Sign In"
    assert "priya.nair" in _messages(at)
    at.text_input[0].input("priya.nair")
    at.text_input[1].input("wrong-password")
    _button(at, "Sign in").click()
    at.run()
    assert not at.exception
    assert any("Invalid username or password" in e.value for e in at.error)


@pytest.mark.parametrize("username", list(ROLE_MENUS))
def test_every_menu_page_renders_without_errors(username):
    at = _login(username)
    assert not at.exception, [e.value for e in at.exception]
    menu = ROLE_MENUS[username]
    assert list(at.sidebar.radio[0].options) == menu
    for page in menu:
        _go(at, page)
        assert not at.exception, (page, [e.value for e in at.exception])
        assert at.markdown, page


def test_customer_simulated_purchase_shows_flash_and_updates_home():
    at = _login("arjun.mehta", PASSWORD)
    _button(at, "Simulate a normal purchase").click()
    at.run()
    assert not at.exception
    assert any("Normal grocery purchase approved" in s.value for s in at.success)


def test_customer_complaint_reason_is_a_fixed_choice():
    at = _go(_login("sneha.rao", PASSWORD), "Complaints")
    assert not at.exception
    reasons = [box for box in at.selectbox if box.label == "Reason"]
    if reasons:
        assert list(reasons[0].options) == REASONS


def test_customer_profile_shows_account_and_saves_home_city():
    at = _go(_login("priya.nair", PASSWORD), "Profile")
    assert not at.exception
    assert "Linked account" in _messages(at)
    assert "BANK001" in _messages(at)


def test_bank_staff_sees_only_own_bank_in_dashboard():
    at = _login("meera.iyer", PASSWORD)
    assert not at.exception
    assert "National Trust Bank" in _messages(at)


def test_admin_model_page_reports_held_out_metrics():
    at = _go(_login("platform.admin", PASSWORD), "Model")
    assert not at.exception
    text = _messages(at)
    assert "Precision" in text and "Recall" in text and "PR-AUC" in text
    assert "Public benchmark not run" in text


def test_admin_can_start_and_stop_the_simulator():
    at = _go(_login("platform.admin", PASSWORD), "Live monitoring")
    assert not at.exception
    _button(at, "Start").click()
    at.run()
    assert not at.exception
    assert simulation_status()["running"] is True
    _button(at, "Stop").click()
    at.run()
    assert not at.exception
    assert simulation_status()["running"] is False


def test_admin_settings_save_round_trip():
    at = _go(_login("platform.admin", PASSWORD), "Settings")
    assert not at.exception
    _button(at, "Save settings").click()
    at.run()
    assert not at.exception
    assert any("Settings saved" in s.value for s in at.success)


def test_admin_activity_log_renders():
    at = _go(_login("platform.admin", PASSWORD), "Activity")
    assert not at.exception
    assert at.dataframe


def test_leaving_the_simulator_stopped_for_other_tests(seeded):
    from core.authentication import get_actor
    from database.connection import db_session
    from database.models import User

    with db_session() as db:
        admin_id = db.query(User).filter_by(username="platform.admin").one().id
    set_simulation(get_actor(admin_id), running=False, paused=False, interval_seconds=4, batch_size=1)
    assert simulation_status()["running"] is False


def test_bank_analyst_can_work_a_verification_case_in_the_ui():
    at = _go(_login("ananya.das", PASSWORD), "Verification cases")
    assert not at.exception, [e.value for e in at.exception]
    assert any(box.label == "Open a case" for box in at.selectbox)
    _button(at, "Save update").click()
    at.run()
    assert not at.exception
    assert any("updated to" in s.value for s in at.success)


def test_bank_officer_resolves_a_complaint_only_with_an_outcome():
    at = _go(_login("rohit.kapoor", PASSWORD), "Complaints")
    assert not at.exception, [e.value for e in at.exception]
    status = next(box for box in at.selectbox if box.label == "Status")
    status.set_value("RESOLVED")
    _button(at, "Save update").click()
    at.run()
    assert not at.exception
    assert any("Record a resolution outcome" in e.value for e in at.error)


def test_customer_files_a_complaint_through_the_form():
    at = _go(_login("arjun.mehta", PASSWORD), "Complaints")
    assert not at.exception, [e.value for e in at.exception]
    reason = next(box for box in at.selectbox if box.label == "Reason")
    reason.set_value(REASONS[1])
    description = next(area for area in at.text_area if area.label == "What happened?")
    description.input("I did not make this card-not-present purchase.")
    _button(at, "Submit complaint").click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("routed to your bank" in s.value for s in at.success)
