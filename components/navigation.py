"""Sidebar navigation. Each menu item renders exactly one page."""

from __future__ import annotations

import streamlit as st

from components.cards import LOGO, esc
from components.theme import theme_toggle
from core.notification_engine import unread_count

MENUS = {
    "customer": ["Home", "Transactions", "Verification", "Complaints", "Profile"],
    "bank_staff": ["Dashboard", "Verification cases", "Complaints", "Transactions"],
    "admin": ["Overview", "Live monitoring", "Model", "Settings", "Activity"],
}


def render_sidebar(actor: dict) -> str:
    unread = unread_count(actor)
    st.sidebar.markdown(
        f'<div class="fs-hero" style="padding:12px">{LOGO}<div><div class="fs-brand">AI FraudShield</div>'
        f'<div style="opacity:.75">{esc(actor["full_name"])}</div></div></div>',
        unsafe_allow_html=True,
    )
    st.sidebar.caption(f"{actor['role'].replace('_', ' ').title()} · {unread} unread")
    theme_toggle(actor)
    page = st.sidebar.radio("Navigate", MENUS[actor["role"]], label_visibility="collapsed", key=f"nav-{actor['role']}")
    if st.sidebar.button("Sign out", width="stretch"):
        st.session_state.pop("user_id", None)
        st.rerun()
    st.sidebar.caption("Simulated banks only. No live payments.")
    return page
