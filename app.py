"""AI FraudShield: one Streamlit app for machine-learning fraud risk analysis.

Run with `streamlit run app.py`. Pages live in `views/`; shared logic lives in `core/`.
"""

from __future__ import annotations

import logging

import streamlit as st

from components.navigation import PAGES, render_footer
from components.styles import inject_css
from components.theme import current_theme
from config import APP_NAME, ROOT
from core.logs import configure_logging
from database.connection import init_db

st.set_page_config(page_title=APP_NAME, page_icon=str(ROOT / "assets" / "logo.svg"), layout="wide", initial_sidebar_state="expanded")

configure_logging()
_LOG = logging.getLogger("fraudshield.app")

try:
    init_db()
except Exception:  # noqa: BLE001 - show a short message, keep the details in the log
    _LOG.exception("Database initialisation failed")
    st.error("The database could not be opened. Check the file permissions and the FRAUDSHIELD_DB setting. Details were written to logs/fraudshield.log.")
    st.stop()

from views import analyze, bulk, dashboard, history, performance, settings  # noqa: E402

theme = current_theme()
inject_css(theme)
st.logo(str(ROOT / "assets" / "logo.svg"), size="medium")

pages = [
    st.Page(dashboard.render, title=PAGES[0][0], icon=PAGES[0][1], default=True, url_path="dashboard"),
    st.Page(analyze.render, title=PAGES[1][0], icon=PAGES[1][1], url_path="analyze"),
    st.Page(bulk.render, title=PAGES[2][0], icon=PAGES[2][1], url_path="bulk"),
    st.Page(history.render, title=PAGES[3][0], icon=PAGES[3][1], url_path="history"),
    st.Page(performance.render, title=PAGES[4][0], icon=PAGES[4][1], url_path="performance"),
    st.Page(settings.render, title=PAGES[5][0], icon=PAGES[5][1], url_path="settings"),
]
navigation = st.navigation(pages, position="sidebar")
st.session_state["_pages"] = {"analyze": pages[1], "history": pages[3]}
render_footer()

try:
    navigation.run()
except Exception:  # noqa: BLE001 - never expose tracebacks to users
    _LOG.exception("Unhandled error while rendering a page")
    st.error("Something went wrong while loading this page. The details were written to logs/fraudshield.log. Try again or return to the Dashboard.")
