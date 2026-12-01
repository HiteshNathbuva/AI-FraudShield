"""Helpers shared by the views: safe database reads and navigation buttons."""

from __future__ import annotations

import logging

import streamlit as st

_LOG = logging.getLogger("fraudshield.views")


def safe_db(fn, message: str):
    """Run a read. On failure, log the details and show a short message instead."""
    try:
        return fn()
    except Exception:  # noqa: BLE001
        _LOG.exception("Database read failed in %s", getattr(fn, "__name__", "?"))
        st.error(message + " Details were written to logs/fraudshield.log.")
        return None


def analyze_button(primary: bool = False) -> None:
    """Button that opens the Analyze Transaction page. Needs the page objects registered by app.py."""
    if st.button("Analyze a New Transaction", type="primary" if primary else "secondary", key=f"goto_analyze_{primary}"):
        target = st.session_state.get("_pages", {}).get("analyze")
        if target is not None:
            st.switch_page(target)
