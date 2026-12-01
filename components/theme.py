"""Persist light or dark mode in the session and on the user row."""

from __future__ import annotations

import streamlit as st

from core.authentication import set_theme


def ensure_theme() -> str:
    st.session_state.setdefault("theme", "dark")
    return st.session_state.theme


def theme_toggle(actor: dict | None) -> None:
    dark = st.toggle("Dark mode", value=st.session_state.theme == "dark", key="theme_toggle")
    chosen = "dark" if dark else "light"
    if chosen != st.session_state.theme:
        st.session_state.theme = chosen
        if actor is not None:
            set_theme(actor, chosen)
        st.rerun()
