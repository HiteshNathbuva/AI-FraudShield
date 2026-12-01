"""AI FraudShield entry point."""
from __future__ import annotations
import streamlit as st
from components.styles import inject_css
from components.theme import ensure_theme
from core.authentication import get_actor
from database.connection import init_db
from database.seed import seed_if_empty
from portal.auth_screen import render_auth

st.set_page_config(page_title="AI FraudShield", page_icon="shield", layout="wide")

try:
    init_db()
    seed_if_empty()
except Exception as exc:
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

from components.navigation import render_sidebar

page = render_sidebar(actor)

if actor["role"] == "customer":
    from portal.customer import render as render_portal
elif actor["role"] == "bank_staff":
    from portal.bank import render as render_portal
else:
    from portal.admin import render as render_portal

render_portal(actor)
