"""Bank investigation portal: dashboard, verification cases, complaints, and transactions."""

from __future__ import annotations

import streamlit as st

from components.cards import (
    badge,
    empty,
    esc,
    kpis,
    notifications_panel,
    page_title,
    set_flash,
    show_flash,
    show_transactions,
    timeline,
    txn_detail,
)
from components.charts import risk_bar_chart
from core.analytics import bank_home
from core.authorization import AuthorizationError
from core.transaction_engine import list_transactions
from core.utils import inr
from core.verification_engine import list_cases, update_case
from portal.live import watch_verifications

VERIFICATION_CASES = ("UNRESPONSIVE", "POST_TXN_REVIEW", "CUSTOMER_DENIED")
COMPLAINT_CASES = ("COMPLAINT",)
CASE_LABELS = {
    "UNRESPONSIVE": "Cardholder unresponsive",
    "POST_TXN_REVIEW": "Post-transaction review",
    "CUSTOMER_DENIED": "Cardholder denied",
    "COMPLAINT": "Customer complaint",
}
CASE_STATUSES = ["OPEN", "UNDER_INVESTIGATION", "ACTION_TAKEN", "RESOLVED"]


def render(actor: dict, page: str) -> None:
    watch_verifications(actor["id"])
    show_flash()
    pages = {
        "Dashboard": _dashboard,
        "Verification cases": _verification_cases,
        "Complaints": _complaints,
        "Transactions": _transactions,
    }
    pages.get(page, _dashboard)(actor)


def _dashboard(actor: dict) -> None:
    data = bank_home(actor)
    page_title(f"{data['bank_name']} · Investigation", f"{data['bank_code']} · Only this bank's customers and cases.")
    kpis(
        [
            ("Customers", str(data["customers"]), "Linked to this bank"),
            ("Transactions", str(data["transactions"]), "Scored on arrival"),
            ("Model flagged", str(data["suspicious"]), "Medium or high risk"),
            ("Awaiting cardholder", str(data["pending_verifications"]), "Verification open"),
            ("Open verification cases", str(data["unresponsive"]), "Needs a decision"),
            ("Complaints", str(data["complaints"]), "Routed to this bank"),
        ]
    )
    left, right = st.columns(2, gap="large")
    with left:
        st.plotly_chart(
            risk_bar_chart(data["risk"], st.session_state.get("theme", "dark"), "Risk mix"),
            width="stretch",
        )
    with right:
        notifications_panel(actor)
    st.markdown("#### Latest flagged activity")
    flagged = [row for row in list_transactions(actor, limit=40) if row["risk_category"] != "LOW"][:10]
    show_transactions(flagged, reveal_truth=True)


def _verification_cases(actor: dict) -> None:
    page_title(
        "Verification cases",
        "Cases opened when a cardholder denied a transaction or did not answer. Silence is not a decision.",
    )
    _case_workspace(actor, VERIFICATION_CASES, "No verification cases", "Nothing is waiting for review.")


def _complaints(actor: dict) -> None:
    page_title("Complaints", "Fraud complaints filed by your customers, routed through their linked account.")
    _case_workspace(actor, COMPLAINT_CASES, "No complaints", "Customer complaints will appear here.")


def _case_workspace(actor: dict, case_types: tuple[str, ...], empty_title: str, empty_body: str) -> None:
    cases = list_cases(actor, case_types)
    if not cases:
        empty(empty_title, empty_body)
        return
    st.dataframe(
        [
            {
                "Case": item["id"],
                "Type": CASE_LABELS.get(item["case_type"], item["case_type"]),
                "Customer": item["customer"],
                "Amount": inr(item["amount"]) if item["amount"] is not None else "—",
                "Risk": item["risk_category"] or "—",
                "Status": item["status"].replace("_", " ").title(),
                "Opened": item["created_at"],
            }
            for item in cases
        ],
        width="stretch",
        hide_index=True,
    )
    options = {
        f"#{item['id']} · {CASE_LABELS.get(item['case_type'], item['case_type'])} · {item['customer'] or '—'}": item
        for item in cases
    }
    choice = st.selectbox("Open a case", list(options))
    _case_detail(actor, options[choice])


def _case_detail(actor: dict, case: dict) -> None:
    st.markdown(
        f'<div class="fs-panel"><div class="fs-row"><div>'
        f'<strong>Case #{case["id"]}</strong> <span class="fs-muted">{esc(case["ref"] or "—")}</span>'
        f'<div>{esc(case["customer"] or "—")} · {esc(inr(case["amount"])) if case["amount"] is not None else "—"} '
        f'· {esc(case["merchant_name"] or "—")}</div>'
        f'<div class="fs-muted">Opened {esc(case["created_at"])} · Updated {esc(case["updated_at"])}</div></div>'
        f'<div>{badge(case["status"])} {badge(case["risk_category"] or "LOW")} '
        f'{badge(case["payment_status"] or "—")}</div></div>'
        f'<div style="margin-top:10px"><span class="fs-muted">Case notes</span>'
        f'<div style="white-space:pre-wrap">{esc(case["notes"] or "No notes yet.")}</div></div></div>',
        unsafe_allow_html=True,
    )
    if case["case_type"] == "COMPLAINT" and case["complaint_status"]:
        st.markdown("**Complaint progress**")
        timeline(case["complaint_status"])
    with st.form(f"case-form-{case['id']}"):
        status = st.selectbox(
            "Status",
            CASE_STATUSES,
            index=CASE_STATUSES.index(case["status"]) if case["status"] in CASE_STATUSES else 0,
        )
        note = st.text_area("Add a note", placeholder="What did you check, and what happens next?")
        outcome = st.text_input(
            "Outcome",
            value=case["outcome"] or "",
            help="Required before a case can be resolved.",
        )
        if st.form_submit_button("Save update", type="primary"):
            try:
                update_case(actor, case["id"], status, note, outcome)
            except (ValueError, AuthorizationError) as exc:
                st.error(str(exc))
            else:
                set_flash("success", f"Case #{case['id']} updated to {status.replace('_', ' ').title()}.")
                st.rerun()


def _transactions(actor: dict) -> None:
    page_title("Transactions", "Every transaction for this bank's customers, with the model's reasoning.")
    c1, c2 = st.columns([1, 2])
    with c1:
        risk = st.selectbox("Risk band", ["All", "LOW", "MEDIUM", "HIGH"])
    with c2:
        search = st.text_input("Search merchant", placeholder="e.g. Skyline")
    rows = list_transactions(actor, search=search.strip(), risk=risk, limit=120)
    if not rows:
        empty("No transactions", "No transactions match these filters.")
        return
    show_transactions(rows, reveal_truth=True)
    st.markdown("#### Explain a transaction")
    options = {f"{row['ref']} · {row['customer']} · {inr(row['amount'])}": row for row in rows}
    txn_detail(options[st.selectbox("Choose a transaction", list(options))], reveal_truth=True)
