"""Sign-in and customer registration."""

from __future__ import annotations

import streamlit as st

from components.cards import LOGO, disclaimer
from config import DEMO_PASSWORD
from core.authentication import authenticate, list_banks, register_customer

DEVICES = ["Mobile App", "Web", "POS Terminal", "UPI"]
CITIES = ["Mumbai", "Delhi", "Bengaluru", "Chennai", "Hyderabad", "Pune", "Jaipur", "Kolkata"]
MODES = ["Sign In", "Register"]
DEMO_ACCOUNTS = [
    ("priya.nair", "Customer", "National Trust Bank (BANK001)"),
    ("arjun.mehta", "Customer", "Unity Finance Bank (BANK002)"),
    ("sneha.rao", "Customer", "People's Digital Bank (BANK003)"),
    ("meera.iyer", "Bank staff", "National Trust Bank (BANK001)"),
    ("platform.admin", "Platform admin", "All banks"),
]


def render_auth() -> None:
    # Applied before the radio renders, so a finished registration can switch tabs safely.
    if "_pending_mode" in st.session_state:
        st.session_state["auth_mode"] = st.session_state.pop("_pending_mode")
    _, center, _ = st.columns([1, 2, 1])
    with center:
        st.markdown(
            f"""
            <div style="text-align:center;margin-bottom:8px">{LOGO}</div>
            <h2 style="text-align:center;margin:0 0 4px;font-size:1.5rem">AI FraudShield</h2>
            <p style="text-align:center;margin:0 0 6px;font-size:.9rem;opacity:.85">Machine-learning credit-card fraud detection, cardholder verification &amp; multi-bank complaints.</p>
            """,
            unsafe_allow_html=True,
        )
        disclaimer()
        if notice := st.session_state.pop("auth_notice", None):
            st.success(notice)

        mode = st.radio("Mode", MODES, horizontal=True, label_visibility="collapsed", key="auth_mode")
        st.markdown("---")

        if mode == "Sign In":
            with st.form("login"):
                username = st.text_input("Username", placeholder="e.g. priya.nair")
                password = st.text_input("Password", type="password", placeholder="Enter password")
                if st.form_submit_button("Sign in", type="primary", width="stretch"):
                    actor = authenticate(username, password)
                    if actor is None:
                        st.error("Invalid username or password.")
                    else:
                        st.session_state.user_id = actor["id"]
                        st.session_state.theme = actor["theme"]
                        st.rerun()
            _demo_panel()
        else:
            _register_form()


def _demo_panel() -> None:
    with st.expander("Demo accounts for this simulation"):
        st.caption(f"Every demo account uses the password `{DEMO_PASSWORD}`.")
        for username, role, bank in DEMO_ACCOUNTS:
            st.markdown(f"**{username}** · {role} · {bank}")


def _register_form() -> None:
    banks = list_banks()
    labels = [f"{b['code']} · {b['name']}" for b in banks]
    with st.form("register"):
        st.markdown("**Personal details**")
        c1, c2 = st.columns(2)
        with c1:
            full_name = st.text_input("Full name")
            email = st.text_input("Email")
        with c2:
            username = st.text_input("Username", help="3–40 characters: letters, numbers, dots, underscores.")
            phone = st.text_input("Phone")

        st.markdown("**Bank details**")
        c1, c2 = st.columns(2)
        with c1:
            bank_label = st.selectbox("Bank to link", labels)
        with c2:
            city = st.selectbox("Usual city", CITIES)

        st.markdown("**Spending profile**")
        c1, c2 = st.columns(2)
        with c1:
            device = st.selectbox("Usual channel", DEVICES)
            avg_amount = st.number_input(
                "Typical purchase amount (INR)", min_value=100.0, max_value=200000.0, value=2000.0, step=100.0
            )
        with c2:
            start = st.number_input(
                "Usual transaction start hour",
                min_value=0,
                max_value=22,
                value=10,
                help="Your normal transaction hours; helps identify unusual timing.",
            )
            end = st.number_input(
                "Usual transaction end hour",
                min_value=1,
                max_value=23,
                value=19,
                help="Your normal transaction hours; helps identify unusual timing.",
            )

        st.markdown("**Account security**")
        c1, c2 = st.columns(2)
        with c1:
            password = st.text_input("Password", type="password", help="At least 8 characters.")
        with c2:
            confirm = st.text_input("Confirm password", type="password")

        if st.form_submit_button("Create account", type="primary", width="stretch"):
            bank = banks[labels.index(bank_label)]
            try:
                register_customer(
                    {
                        "full_name": full_name,
                        "username": username,
                        "email": email,
                        "phone": phone,
                        "bank_id": bank["id"],
                        "home_city": city,
                        "usual_device": device,
                        "avg_amount": avg_amount,
                        "typical_hour_start": start,
                        "typical_hour_end": end,
                        "password": password,
                        "confirm_password": confirm,
                    }
                )
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.session_state["_pending_mode"] = "Sign In"
                st.session_state["auth_notice"] = "Account linked. Sign in with your new username and password."
                st.rerun()
