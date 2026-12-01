"""Business rules: scoring, verification, timeouts, complaints, cases, and access control."""

from __future__ import annotations

from datetime import timedelta

import pytest

from core.activity import list_activity
from core.analytics import admin_home, bank_home, customer_home
from core.authentication import authenticate, change_password, register_customer, update_profile
from core.authorization import AuthorizationError
from core.complaint_engine import REASONS, list_complaints, submit_complaint
from core.notification_engine import list_notifications
from core.settings import get_int, save_runtime_settings, update_settings
from core.transaction_engine import (
    create_transaction,
    get_transaction,
    list_transactions,
    purchase_as_customer,
    set_simulation,
    simulation_status,
    simulation_tick,
)
from core.verification_engine import (
    CONFIRMED,
    DENIED,
    NO_RESPONSE,
    list_cases,
    list_verifications,
    process_timeouts,
    respond,
    update_case,
)
from database.connection import db_session
from database.models import Investigation, Transaction, VerificationRequest
from ml.preprocessing import FEATURES


def _laptop(actor: dict) -> dict:
    return purchase_as_customer(actor, "laptop")


def test_normal_purchase_is_approved_without_verification(new_customer, actor_of):
    customer = actor_of(new_customer()["username"])
    result = purchase_as_customer(customer, "normal")
    assert result["risk_category"] == "LOW"
    assert result["payment_status"] == "COMPLETED"
    assert result["verification_status"] == "NOT_REQUIRED"


def test_suspicious_purchase_requires_cardholder_verification(new_customer, actor_of):
    customer = actor_of(new_customer()["username"])
    result = _laptop(customer)
    assert result["risk_category"] in {"MEDIUM", "HIGH"}
    assert result["payment_status"] == "PENDING_VERIFICATION"
    assert result["verification_status"] == "AWAITING_RESPONSE"
    assert result["verification_id"] is not None


def test_customer_view_never_exposes_simulator_label(new_customer, actor_of):
    customer = actor_of(new_customer()["username"])
    _laptop(customer)
    for row in list_transactions(customer, limit=10):
        assert "ground_truth" not in row
    bank_staff = actor_of("meera.iyer")
    staff_rows = [row for row in list_transactions(bank_staff, limit=500) if row["customer"] == customer["full_name"]]
    assert staff_rows and all("ground_truth" in row for row in staff_rows)


def test_model_never_receives_ground_truth(monkeypatch, new_customer, actor_of):
    seen = []
    import core.transaction_engine as engine

    original = engine.score_features

    def spy(features, medium, high):
        seen.append(set(features))
        return original(features, medium, high)

    monkeypatch.setattr(engine, "score_features", spy)
    customer = actor_of(new_customer()["username"])
    purchase_as_customer(customer, "laptop")
    assert seen and all(keys == set(FEATURES) for keys in seen)


def test_unknown_simulator_label_is_rejected(new_customer, actor_of):
    customer = actor_of(new_customer()["username"])
    with pytest.raises(ValueError):
        create_transaction(
            customer["id"],
            amount=10,
            merchant_category="Food",
            merchant_name="Test",
            product_name="Test",
            location="Pune",
            device_type="Mobile App",
            ground_truth="MAYBE",
        )


def test_confirming_a_transaction_authorizes_it(new_customer, actor_of):
    customer = actor_of(new_customer()["username"])
    result = _laptop(customer)
    verification = respond(customer, result["verification_id"], accept=True)
    assert verification["status"] == CONFIRMED
    refreshed = get_transaction(customer, result["id"])
    assert refreshed["payment_status"] == "AUTHORIZED"
    with pytest.raises(ValueError):
        respond(customer, result["verification_id"], accept=False)


def test_denying_a_transaction_declines_it_and_opens_a_case(new_customer, actor_of):
    customer = actor_of(new_customer()["username"])
    result = _laptop(customer)
    verification = respond(customer, result["verification_id"], accept=False)
    assert verification["status"] == DENIED
    assert get_transaction(customer, result["id"])["payment_status"] == "DECLINED"
    cases = list_cases(actor_of("meera.iyer"), ("CUSTOMER_DENIED",))
    assert any(case["transaction_id"] == result["id"] for case in cases)


def test_timeout_escalates_without_treating_silence_as_approval(new_customer, actor_of):
    customer = actor_of(new_customer()["username"])
    result = _laptop(customer)
    verification_id = result["verification_id"]
    with db_session() as db:
        created = db.get(VerificationRequest, verification_id).created_at
    reminder = get_int_setting("reminder_seconds")
    timeout = get_int_setting("timeout_seconds")

    # Only this request is inspected; process_timeouts also handles every other pending request.
    process_timeouts(now=created + timedelta(seconds=reminder))
    with db_session() as db:
        row = db.get(VerificationRequest, verification_id)
        assert row.status == "AWAITING_RESPONSE"
        assert row.reminder_sent_at is not None
        reminder_stamp = row.reminder_sent_at
    process_timeouts(now=created + timedelta(seconds=reminder))
    with db_session() as db:
        assert db.get(VerificationRequest, verification_id).reminder_sent_at == reminder_stamp

    process_timeouts(now=created + timedelta(seconds=timeout))
    with db_session() as db:
        row = db.get(VerificationRequest, verification_id)
        assert row.status == NO_RESPONSE
        assert row.escalated is True
        txn = db.get(Transaction, result["id"])
        assert txn.payment_status in {"HELD_FOR_REVIEW", "PENDING_REVIEW"}
        case = db.query(Investigation).filter_by(verification_id=row.id).one()
        assert case.case_type in {"UNRESPONSIVE", "POST_TXN_REVIEW"}
    process_timeouts(now=created + timedelta(seconds=timeout + 5))
    with db_session() as db:
        assert db.get(VerificationRequest, verification_id).status == NO_RESPONSE
        assert db.query(Investigation).filter_by(verification_id=verification_id).count() == 1

    titles = [n["title"] for n in list_notifications(customer)]
    assert "Verification closed without a response" in titles
    assert "Reminder: confirm this transaction" in titles
    assert get_transaction(customer, result["id"])["verification_status"] == NO_RESPONSE


def get_int_setting(key: str) -> int:
    with db_session() as db:
        return get_int(db, key)


def test_customer_cannot_answer_someone_elses_verification(new_customer, actor_of):
    owner = actor_of(new_customer()["username"])
    intruder = actor_of(new_customer()["username"])
    result = _laptop(owner)
    with pytest.raises(AuthorizationError):
        respond(intruder, result["verification_id"], accept=True)


def test_bank_staff_cannot_see_another_banks_transactions(actor_of):
    staff_bank1 = actor_of("meera.iyer")
    staff_bank2 = actor_of("rohit.kapoor")
    bank1_txn_ids = {row["id"] for row in list_transactions(staff_bank1, limit=800)}
    bank2_txn_ids = {row["id"] for row in list_transactions(staff_bank2, limit=800)}
    assert bank1_txn_ids and bank2_txn_ids
    assert not bank1_txn_ids & bank2_txn_ids
    foreign = next(iter(bank2_txn_ids))
    with pytest.raises(AuthorizationError):
        get_transaction(staff_bank1, foreign)


def test_customers_and_admins_have_the_right_scope(actor_of):
    customer = actor_of("priya.nair")
    admin = actor_of("platform.admin")
    staff = actor_of("meera.iyer")
    assert customer_home(customer)["transactions"] >= 1
    with pytest.raises(AuthorizationError):
        bank_home(customer)
    with pytest.raises(AuthorizationError):
        admin_home(staff)
    with pytest.raises(AuthorizationError):
        list_activity(staff)
    assert admin_home(admin)["banks"] == 3
    with db_session() as db:
        from database.models import User

        bank1_customers = db.query(User).filter_by(role="customer", bank_id=staff["bank_id"]).count()
    assert bank_home(staff)["customers"] == bank1_customers


def test_complaint_reason_must_come_from_the_fixed_list(new_customer, actor_of):
    customer = actor_of(new_customer()["username"])
    txn = purchase_as_customer(customer, "normal")
    with pytest.raises(ValueError):
        submit_complaint(customer, txn["id"], "Just vibes", "This is not a real reason at all.")
    complaint = submit_complaint(customer, txn["id"], REASONS[0], "I did not make this purchase.")
    assert complaint["status"] == "ROUTED_TO_BANK"
    with pytest.raises(ValueError):
        submit_complaint(customer, txn["id"], REASONS[0], "Duplicate attempt for the same transaction.")


def test_complaint_requires_a_real_description(new_customer, actor_of):
    customer = actor_of(new_customer()["username"])
    txn = purchase_as_customer(customer, "normal")
    with pytest.raises(ValueError):
        submit_complaint(customer, txn["id"], REASONS[0], "short")


def test_customer_cannot_complain_about_another_customers_transaction(new_customer, actor_of):
    owner = actor_of(new_customer()["username"])
    other = actor_of(new_customer()["username"])
    txn = purchase_as_customer(owner, "normal")
    with pytest.raises(AuthorizationError):
        submit_complaint(other, txn["id"], REASONS[0], "This was never my purchase, I think.")


def test_complaint_case_resolution_requires_an_outcome_and_notifies_customer(new_customer, actor_of):
    customer = actor_of(new_customer()["username"])
    txn = purchase_as_customer(customer, "normal")
    complaint = submit_complaint(customer, txn["id"], REASONS[1], "Card was not present for this charge.")
    staff = actor_of("meera.iyer")
    case = next(c for c in list_cases(staff, ("COMPLAINT",)) if c["complaint_ref"] == complaint["ref"])
    with pytest.raises(ValueError):
        update_case(staff, case["id"], "RESOLVED", "Checked", "")
    updated = update_case(staff, case["id"], "RESOLVED", "Reviewed the merchant record.", "Refund approved.")
    assert updated["status"] == "RESOLVED"
    assert [c for c in list_complaints(customer) if c["ref"] == complaint["ref"]][0]["status"] == "RESOLVED"


def test_other_bank_staff_cannot_update_a_case(new_customer, actor_of):
    customer = actor_of(new_customer()["username"])
    txn = purchase_as_customer(customer, "normal")
    complaint = submit_complaint(customer, txn["id"], REASONS[2], "This looks like a duplicate charge.")
    with db_session() as db:
        case_id = db.query(Investigation).filter_by(complaint_id=complaint["id"]).one().id
    with pytest.raises(AuthorizationError):
        update_case(actor_of("rohit.kapoor"), case_id, "ACTION_TAKEN", "Not my bank.", "")
    with pytest.raises(AuthorizationError):
        update_case(actor_of("platform.admin"), case_id, "ACTION_TAKEN", "Admin should not edit.", "")


def test_simulator_controls_are_admin_only_and_validated(actor_of):
    with pytest.raises(AuthorizationError):
        set_simulation(actor_of("priya.nair"), running=True, paused=False, interval_seconds=4, batch_size=1)
    admin = actor_of("platform.admin")
    with pytest.raises(ValueError):
        set_simulation(admin, running=True, paused=False, interval_seconds=1, batch_size=1)
    with pytest.raises(ValueError):
        set_simulation(admin, running=True, paused=False, interval_seconds=4, batch_size=9)


def test_simulator_tick_creates_scored_purchases(actor_of):
    admin = actor_of("platform.admin")
    before = len(list_transactions(admin, limit=800))
    set_simulation(admin, running=True, paused=False, interval_seconds=2, batch_size=2)
    try:
        assert simulation_status()["running"] is True
        with db_session() as db:
            from database.models import SimulationState

            db.get(SimulationState, 1).last_tick = None
        assert simulation_tick() == 2
    finally:
        set_simulation(admin, running=False, paused=False, interval_seconds=4, batch_size=1)
    assert len(list_transactions(admin, limit=800)) >= before + 2
    assert simulation_tick() == 0


def test_settings_validation_rejects_bad_bands(seeded):
    bad_cases = [
        {"reminder_seconds": 5, "timeout_seconds": 300, "risk_medium": 0.4, "risk_high": 0.7},
        {"reminder_seconds": 120, "timeout_seconds": 100, "risk_medium": 0.4, "risk_high": 0.7},
        {"reminder_seconds": 120, "timeout_seconds": 300, "risk_medium": 0.8, "risk_high": 0.7},
    ]
    for values in bad_cases:
        with db_session() as db, pytest.raises(ValueError):
            update_settings(db, values)


def test_admin_can_save_valid_settings_and_it_is_logged(actor_of):
    admin = actor_of("platform.admin")
    save_runtime_settings(
        admin, {"reminder_seconds": 120, "timeout_seconds": 300, "risk_medium": 0.4, "risk_high": 0.7}
    )
    assert any(row["action"] == "SETTINGS" for row in list_activity(admin))


def test_registration_validation(seeded):
    base = {
        "full_name": "Valid Name",
        "username": "valid_user_x",
        "email": "valid@example.test",
        "phone": "",
        "bank_id": 1,
        "home_city": "Pune",
        "usual_device": "Web",
        "avg_amount": 1000,
        "typical_hour_start": 9,
        "typical_hour_end": 18,
        "password": "Long@1234",
        "confirm_password": "Long@1234",
    }
    cases = [
        {"username": "x"},
        {"email": "not-an-email"},
        {"password": "short", "confirm_password": "short"},
        {"confirm_password": "different"},
        {"typical_hour_start": 20, "typical_hour_end": 8},
        {"avg_amount": 0},
        {"username": "priya.nair", "email": "fresh@example.test"},
    ]
    for override in cases:
        with pytest.raises(ValueError):
            register_customer({**base, **override})


def test_password_change_and_authentication(new_customer, actor_of):
    account = new_customer()
    assert authenticate(account["username"], "Test@12345") is not None
    assert authenticate(account["username"], "wrong-password") is None
    change_password(actor_of(account["username"]), "Test@12345", "Newer@1234")
    assert authenticate(account["username"], "Newer@1234") is not None
    with pytest.raises(ValueError):
        change_password(actor_of(account["username"]), "bad", "Another@12")


def test_profile_update_changes_home_city(new_customer, actor_of):
    customer = actor_of(new_customer()["username"])
    update_profile(customer, "9111111111", "Chennai")
    from core.authentication import customer_context

    ctx = customer_context(customer)
    assert ctx["phone"] == "9111111111"
    assert ctx["home_city"] == "Chennai"


def test_seeded_demo_has_flagged_history(actor_of):
    priya = actor_of("priya.nair")
    # Seeded purchases are flagged; whether they are still pending depends on earlier timeouts.
    flagged = [v for v in list_verifications(priya) if v["risk_category"] in {"MEDIUM", "HIGH"}]
    assert flagged
    assert any(item["status"] == "NO_RESPONSE" for item in list_verifications(actor_of("sneha.rao")))


def test_activity_log_records_sign_ins(seeded, actor_of):
    authenticate("priya.nair", "Demo@12345")
    assert any(row["action"] == "LOGIN" for row in list_activity(actor_of("platform.admin")))


def test_feature_contract_is_unchanged():
    assert FEATURES == [
        "amount",
        "hour",
        "amount_to_avg",
        "unusual_hour",
        "unfamiliar_location",
        "new_device",
        "recent_count",
        "merchant_code",
    ]
