"""Sidebar: brand, theme toggle, and version. Page links come from st.navigation (no radio buttons)."""

from __future__ import annotations

import streamlit as st

from config import APP_NAME, APP_TAGLINE, APP_VERSION
from components.theme import current_theme, set_theme
from ml.predict import ModelUnavailableError, model_info

PAGES = [
    ("Dashboard", ":material/space_dashboard:"),
    ("Analyze Transaction", ":material/add_card:"),
    ("Bulk CSV Analysis", ":material/upload_file:"),
    ("Transaction History", ":material/receipt_long:"),
    ("Model Performance", ":material/query_stats:"),
    ("Settings", ":material/settings:"),
]


def _toggle_theme() -> None:
    set_theme("light" if not st.session_state.get("theme_toggle", True) else "dark")


def render_footer() -> None:
    theme = current_theme()
    st.session_state["theme_toggle"] = theme == "dark"
    st.sidebar.markdown(
        f'''<div class="fs-brand"><div>
          <div class="fs-brand-name">{APP_NAME}</div>
          <div class="fs-brand-tag">{APP_TAGLINE}</div>
        </div></div>''',
        unsafe_allow_html=True,
    )
    st.sidebar.toggle("Dark mode", key="theme_toggle", on_change=_toggle_theme, help="Switch between dark and light colours. Your choice is saved.")
    try:
        info = model_info()
        model_line = f"Model ready: {info['algorithm']}"
    except ModelUnavailableError:
        model_line = "Model unavailable. See Settings."
    st.sidebar.markdown(
        f'<div class="fs-sidebar-foot">Version {APP_VERSION}<br>{model_line}<br>'
        "Synthetic-data model. Predictions are not confirmations of fraud.</div>",
        unsafe_allow_html=True,
    )
