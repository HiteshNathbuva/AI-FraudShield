"""Customer portal: home, transactions, verification, complaints, and profile."""

from __future__ import annotations

import streamlit as st

from components.cards import (
    badge,
    empty,
    esc,
    kpis,
    notifications_panel,
    page_title,
    risk_bar,
    set_flash,
    show_flash,
    show_transactions,
    timeline,
    txn_detail,
)
from core.analytics import customer_home
from core.authentication import change_password, customer_context, update_profile
from core.authorization import AuthorizationError
from core.complaint_engine import REASONS, list_complaints, submit_complaint
from core.transaction_engine import list_transactions, purchase_as_customer
from core.utils import inr
from core.verification_engine import list_verifications, process_timeouts, respond
from portal.live import watch_verifications

def render(actor: dict, page: str) -> None:
    process_timeouts()
    watch_verifications(actor["id"])
    show_flash()
    pages = {
        "Home": _home,
        "Transactions": _transactions,
        "Verification": _verification,
        "Complaints": _complaints,
        "Profile": _profile,
    }
    pages.get(page, _home)(actor)


def _home(actor: dict) -> None:
    summary = customer_home(actor)
    page_title(f"Welcome back, {actor['full_name']}", "Your linked card, alerts, and recent activity.")
    kpis(
        [
            ("Transactions", str(summary["transactions"]), "All time"),
            ("Awaiting you", str(summary["awaiting"]), "Verifications to answer"),
            ("Open complaints", str(summary["complaints"]), "Filed by you"),
            ("High-risk", str(summary["high_risk"]), "Model flagged"),
            ("Total spend", inr(summary["spend"]), "Simulated, INR"),
        ]
    )
    left, right = st.columns(2, gap="large")
    with left:
        notifications_panel(actor)
    with right:
        st.markdown("#### Try the fraud engine")
        st.caption("Each purchase is scored by the behavioral model the moment it happens.")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Simulate a normal purchase", width="stretch"):
                purchase_as_customer(actor, "normal")
                set_flash("success", "Normal grocery purchase approved by the model.")
                st.rerun()
        with c2:
            if st.button("Simulate a suspicious laptop purchase", width="stretch"):
                purchase_as_customer(actor, "laptop")
                set_flash("warning", "Suspicious purchase flagged. Check your Verification page.")
                st.rerun()
    st.markdown("#### Recent transactions")
    show_transactions(list_transactions(actor, limit=6))


def _transactions(actor: dict) -> None:
    page_title("Transactions", "Every purchase on your linked card, with its model score and the reasons behind it.")
    c1, c2 = st.columns([1, 2])
    with c1:
        risk = st.selectbox("Risk band", ["All", "LOW", "MEDIUM", "HIGH"])
    with c2:
        search = st.text_input("Search merchant", placeholder="e.g. Tech Store")
    rows = list_transactions(actor, search=search.strip(), risk=risk, limit=100)
    if not rows:
        empty("No matching transactions", "Change the filters or run a simulated purchase from Home.")
        return
    show_transactions(rows)
    st.markdown("#### Explain a transaction")
    options = {f"{row['ref']} · {row['merchant_name']} · {inr(row['amount'])}": row for row in rows}
    choice = st.selectbox("Choose a transaction", list(options))
    txn_detail(options[choice])


def _verification(actor: dict) -> None:
    page_title(
        "Verification",
        "Confirm or deny transactions the model flagged. No answer is never treated as a yes or a no.",
    )
    items = list_verifications(actor)
    pending = [item for item in items if item["status"] == "AWAITING_RESPONSE"]
    if not pending:
        empty("Nothing to confirm", "You have no transactions awaiting your response.")
    for item in pending:
        with st.container(border=True):
            st.markdown(
                f'<div class="fs-row"><div><strong>{esc(item["question"])}</strong>'
                f'<div class="fs-muted">{esc(item["ref"])} · {esc(inr(item["amount"]))} · '
                f'sent {esc(item["created_at"])}</div></div>'
                f'<div>{badge(item["risk_category"])} {badge(item["status"])}</div></div>',
                unsafe_allow_html=True,
            )
            risk_bar(item["probability"], item["risk_category"])
            if item["reminder_sent_at"] != "—":
                st.caption(f"Reminder sent {item['reminder_sent_at']}. This is the only reminder.")
            c1, c2 = st.columns(2)
            with c1:
                if st.button("Yes, I made this", key=f"yes-{item['id']}", type="primary", width="stretch"):
                    _answer(actor, item, accept=True)
            with c2:
                if st.button("No, I did not", key=f"no-{item['id']}", width="stretch"):
                    _answer(actor, item, accept=False)
    st.markdown("#### History")
    history = [item for item in items if item["status"] != "AWAITING_RESPONSE"]
    if not history:
        st.caption("No past verifications yet.")
        return
    st.dataframe(
        [
            {
                "Transaction": item["ref"],
                "Amount": inr(item["amount"]),
                "Merchant": item["merchant_name"],
                "Outcome": item["status"].replace("_", " ").title(),
                "Responded": item["responded_at"],
            }
            for item in history
        ],
        width="stretch",
        hide_index=True,
    )


def _answer(actor: dict, item: dict, accept: bool) -> None:
    try:
        respond(actor, item["id"], accept)
    except (ValueError, AuthorizationError) as exc:
        set_flash("error", str(exc))
    else:
        if accept:
            set_flash("success", f"{item['ref']} confirmed.")
        else:
            set_flash("warning", f"{item['ref']} denied. The payment was declined and a bank case opened.")
    st.rerun()


def _complaints(actor: dict) -> None:
    page_title("Complaints", "Report a transaction you do not recognise. Complaints are routed to your linked bank.")
    existing = list_complaints(actor)
    claimed = {item["transaction_id"] for item in existing}
    eligible = [row for row in list_transactions(actor, limit=100) if row["id"] not in claimed]
    if eligible:
        with st.form("complaint-form"):
            options = {f"{row['ref']} · {row['merchant_name']} · {inr(row['amount'])}": row["id"] for row in eligible}
            choice = st.selectbox("Transaction", list(options))
            reason = st.selectbox("Reason", REASONS)
            description = st.text_area("What happened?", placeholder="At least 10 characters.")
            supporting = st.text_area("Supporting information (optional)")
            if st.form_submit_button("Submit complaint", type="primary"):
                try:
                    result = submit_complaint(actor, options[choice], reason, description, supporting)
                except (ValueError, AuthorizationError) as exc:
                    st.error(str(exc))
                else:
                    set_flash("success", f"Complaint {result['ref']} routed to your bank.")
                    st.rerun()
    else:
        empty("No transaction available", "Each transaction can have one complaint. Run a purchase from Home first.")

    st.markdown("#### Your complaints")
    if not existing:
        st.caption("You have not filed any complaints.")
    for item in existing:
        with st.expander(f"{item['ref']} · {item['reason']} · {item['status'].replace('_', ' ').title()}"):
            st.markdown(
                f'{badge(item["status"])} <span class="fs-muted">{esc(item["txn_ref"])} · '
                f'{esc(inr(item["amount"]))} · {esc(item["merchant_name"])}</span>',
                unsafe_allow_html=True,
            )
            st.write(item["description"])
            timeline(item["status"])


def _profile(actor: dict) -> None:
    page_title("Profile", "Your linked bank account and the spending profile the model compares against.")
    ctx = customer_context(actor)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            f'<div class="fs-panel"><strong>Linked account</strong><ul class="fs-list">'
            f"<li>Bank: {esc(ctx['bank_name'])} ({esc(ctx['bank_code'])})</li>"
            f"<li>Account: {esc(ctx['account_number'])}</li>"
            f"<li>Card ending: {esc(ctx['card_last4'])}</li>"
            f"<li>Status: {esc(ctx['account_status'].title())}</li></ul></div>",
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f'<div class="fs-panel"><strong>Spending profile</strong><ul class="fs-list">'
            f"<li>Typical purchase: {esc(inr(ctx['avg_amount']))}</li>"
            f"<li>Usual hours: {ctx['typical_hour_start']:02d}:00 – {ctx['typical_hour_end']:02d}:00 IST</li>"
            f"<li>Home city: {esc(ctx['home_city'])}</li>"
            f"<li>Usual channel: {esc(ctx['usual_device'])}</li></ul></div>",
            unsafe_allow_html=True,
        )
    with st.form("profile-form"):
        st.markdown("**Contact details**")
        phone = st.text_input("Phone", value=ctx["phone"] or "")
        home_city = st.text_input(
            "Home city",
            value=ctx["home_city"],
            help="Purchases outside this city count as an unfamiliar location in the model.",
        )
        if st.form_submit_button("Save profile", type="primary"):
            try:
                update_profile(actor, phone, home_city)
            except ValueError as exc:
                st.error(str(exc))
            else:
                set_flash("success", "Profile saved.")
                st.rerun()
    with st.expander("Change password"):
        with st.form("password-form"):
            current = st.text_input("Current password", type="password")
            new = st.text_input("New password", type="password", help="At least 8 characters.")
            if st.form_submit_button("Update password"):
                try:
                    change_password(actor, current, new)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    set_flash("success", "Password updated.")
                    st.rerun()
