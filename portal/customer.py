"""Customer portal."""
from __future__ import annotations
import streamlit as st
from core.analytics import customer_home
from core.transaction_engine import list_transactions, purchase_as_customer
from core.verification_engine import list_verifications, respond, process_timeouts
from core.complaint_engine import list_complaints, submit_complaint
from core.authentication import customer_context
from components.cards import kpis, show_transactions, badge, empty


def render(actor):
    process_timeouts()
    page = st.session_state.get("cust_page", "Dashboard")
    tabs = st.tabs(["Dashboard", "Transactions", "Verification", "Complaints", "Profile"])
    with tabs[0]:
        _dashboard(actor)
    with tabs[1]:
        _transactions(actor)
    with tabs[2]:
        _verification(actor)
    with tabs[3]:
        _complaints(actor)
    with tabs[4]:
        _profile(actor)


def _dashboard(actor):
    d = customer_home(actor)
    st.markdown(f"### Welcome back, {actor['full_name']}")
    kpis([
        ("Total Transactions", str(d["transactions"]), "All time"),
        ("Pending Verifications", str(d["awaiting"]), "Awaiting response"),
        ("Open Complaints", str(d["complaints"]), "Filed by you"),
        ("High-Risk Transactions", str(d["high_risk"]), "Model flagged"),
        ("Total Spending", f"{d['spend']:,.2f}", "INR"),
    ])
    st.markdown("#### Demo Controls")
    st.caption("Generate simulated transactions for demonstration.")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Simulate normal purchase", use_container_width=True):
            purchase_as_customer(actor, "normal")
            st.success("Normal transaction created.")
            st.rerun()
    with c2:
        if st.button("Simulate suspicious purchase", use_container_width=True):
            purchase_as_customer(actor, "laptop")
            st.success("Suspicious transaction created.")
            st.rerun()
    st.markdown("#### Recent Transactions")
    rows = list_transactions(actor, limit=8)
    if rows:
        show_transactions(rows)
    else:
        empty("No transactions", "Generate a demo transaction above.")


def _transactions(actor):
    st.markdown("### Transactions")
    risk = st.selectbox("Risk filter", ["All", "LOW", "MEDIUM", "HIGH"])
    rows = list_transactions(actor, risk=risk, limit=50)
    if rows:
        show_transactions(rows)
    else:
        empty("No transactions", "No matching transactions.")


def _verification(actor):
    st.markdown("### Verification Center")
    items = list_verifications(actor)
    pending = [v for v in items if v["status"] == "AWAITING_RESPONSE"]
    if not pending:
        empty("No pending verifications", "You have no transactions awaiting confirmation.")
        return
    for v in pending:
        st.markdown(f"**{v['ref']}** — {v['amount']} at {v['merchant_name']}")
        st.caption(f"Risk: {v['risk_category']} | Status: {v['status']} | Reminder: {v['reminder_sent_at']}")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("YES, I MADE THIS", key=f"yes-{v['id']}"):
                respond(actor, v["id"], True)
                st.success("Confirmed.")
                st.rerun()
        with c2:
            if st.button("NO, I DID NOT", key=f"no-{v['id']}"):
                respond(actor, v["id"], False)
                st.warning("Denied.")
                st.rerun()
    st.markdown("#### History")
    for v in items:
        if v["status"] != "AWAITING_RESPONSE":
            st.write(f"{v['ref']} — {v['status']}")


def _complaints(actor):
    st.markdown("### Complaints")
    with st.form("complaint"):
        txns = list_transactions(actor, limit=50)
        txn_opts = {f"{t['ref']} - {t['merchant_name']}": t["id"] for t in txns}
        sel = st.selectbox("Transaction", list(txn_opts.keys()) if txn_opts else ["None"])
        reason = st.text_input("Reason")
        desc = st.text_area("Description")
        info = st.text_area("Supporting info")
        if st.form_submit_button("Submit complaint"):
            if txn_opts:
                try:
                    submit_complaint(actor, txn_opts[sel], reason, desc, info)
                    st.success("Complaint submitted.")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))
    st.markdown("#### Your Complaints")
    for c in list_complaints(actor):
        st.write(f"{c['complaint_ref']} — {c['status']} — {c['reason']}")


def _profile(actor):
    st.markdown("### Profile")
    ctx = customer_context(actor)
    for k, v in ctx.items():
        st.write(f"**{k.replace('_',' ').title()}**: {v}")
