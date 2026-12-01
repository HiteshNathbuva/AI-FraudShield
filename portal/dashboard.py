"""AI FraudShield — Streamlit entry point (Milestone 1)."""

from __future__ import annotations

import streamlit as st

from components.styles import inject_css
from components.theme import ensure_theme
from core.authentication import get_actor
from core.authorization import AuthorizationError
from database.connection import init_db
from database.seed import seed_if_empty
from portal.auth_screen import render_auth

st.set_page_config(page_title="AI FraudShield", page_icon="🛡️", layout="wide")


def _init() -> None:
    init_db()
    seed_if_empty()


try:
    _init()
except Exception as exc:  # noqa: BLE001
    st.error(f"Database initialization failed: {exc}")
    st.stop()

theme = ensure_theme()
inject_css(theme)

user_id = st.session_state.get("user_id")
actor = get_actor(user_id) if user_id is not None else None

if actor is None:
    st.session_state.pop("user_id", None)
    render_auth()
    st.stop()

from components.navigation import render_sidebar  # noqa: E402

page = render_sidebar(actor)

st.info(
    f"Signed in as {actor['full_name']} ({actor['role'].replace('_', ' ').title()}). "
    "Portal dashboards will be delivered in later milestones."
)
if st.button("Sign out"):
    st.session_state.pop("user_id", None)
    st.rerun()
""", filePath">
C:\Users\admin\OneDrive\Documents\AIFraudShiled\app.py