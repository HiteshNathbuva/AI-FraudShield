"""Sign-in and customer registration."""

from __future__ import annotations

import streamlit as st

from components.cards import LOGO, disclaimer, esc
from config import DEMO_PASSWORD
from core.authentication import authenticate, list_banks, register_customer

DEVICES = ["Mobile App", "Web", "POS Terminal", "UPI"]
CITIES = ["Mumbai", "Delhi", "Bengaluru", "Chennai", "Hyderabad", "Pune", "Jaipur", "Kolkata"]


def render_auth() -> None:
    _, center, _ = st.columns([1, 2, 1])
    with center:
        st.markdown(
            f"""
            <div style="text-align:center;margin-bottom:8px">{LOGO}</div>
            <h2 style="text-align:center;margin:0 0 4px;font-size:1.5rem">AI FraudShield</h2>
            <p style="text-align:center;margin:0 0 6px;font-size:.9rem;opacity:.85">Intelligent credit-card fraud detection, verification &amp; multi-bank complaints.</p>
            <p style="text-align:center;margin:0 0 14px;font-size:.78rem;opacity:.7">Educational simulation only. No real payments or bank connections.</p>
            """,
            unsafe_allow_html=True,
        )
        disclaimer()

        mode = st.radio("Mode", ["Sign In", "Register"], horizontal=True, label_visibility="collapsed")
        st.markdown("---")

        if mode == "Sign In":
            with st.form("login"):
                username = st.text_input("Username", placeholder="e.g. priya.nair")
                password = st.text_input("Password", type="password", placeholder="Enter password")
                submitted = st.form_submit_button("Sign in", type="primary")
                if submitted:
                    actor = authenticate(username, password)
                    if actor is None:
                        st.error("Invalid username or password.")
                    else:
                        st.session_state.user_id = actor["id"]
                        st.session_state.theme = actor["theme"]
                        st.rerun()

        else:
            banks = list_banks()
            with st.form("register"):
                st.markdown("**Personal Details**")
                c1, c2 = st.columns(2)
                with c1:
                    full_name = st.text_input("Full name")
                    email = st.text_input("Email")
                with c2:
                    username = st.text_input("Username")
                    phone = st.text_input("Phone")

                st.markdown("**Bank Details**")
                c1, c2 = st.columns(2)
                with c1:
                    bank_label = st.selectbox("Bank to link", [f"{b['code']} · {b['name']}" for b in banks])
                with c2:
                    city = st.selectbox("Usual city", CITIES)

                st.markdown("**Spending Profile**")
                c1, c2 = st.columns(2)
                with c1:
                    device = st.selectbox("Usual channel", DEVICES)
                    avg_amount = st.number_input("Typical purchase amount (INR)", min_value=100.0, max_value=200000.0, value=2000.0, step=100.0)
                with c2:
                    start = st.number_input(
                        "Usual transaction start time",
                        min_value=0,
                        max_value=22,
                        value=10,
                        help="Your normal transaction hours; helps identify unusual timing.",
                    )
                    end = st.number_input(
                        "Usual transaction end time",
                        min_value=1,
                        max_value=23,
                        value=19,
                        help="Your normal transaction hours; helps identify unusual timing.",
                    )

                st.markdown("**Account Security**")
                c1, c2 = st.columns(2)
                with c1:
                    password = st.text_input("Password", type="password")
                with c2:
                    confirm = st.text_input("Confirm password", type="password")

                if st.form_submit_button("Create account", type="primary"):
                    bank = banks[[f"{b['code']} · {b['name']}" for b in banks].index(bank_label)]
                    try:
                        actor = register_customer(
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
                        st.success("Account linked. Please sign in.")
                        st.session_state["auth_mode"] = "Sign In"
