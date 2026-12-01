"""Theme state: one preference, stored in SQLite, shared by the sidebar and Settings."""

from __future__ import annotations

import streamlit as st

from core.settings import get_theme, save_theme


def current_theme() -> str:
    if "theme" not in st.session_state:
        st.session_state["theme"] = get_theme()
    return st.session_state["theme"]


def set_theme(theme: str) -> None:
    """Persist and apply a theme. Safe to call from widget callbacks."""
    st.session_state["theme"] = "light" if theme == "light" else "dark"
    try:
        save_theme(st.session_state["theme"])
    except Exception:  # noqa: BLE001 - the choice still applies for this session
        st.session_state["_theme_save_failed"] = True
