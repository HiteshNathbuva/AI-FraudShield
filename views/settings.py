"""Settings: theme preference, app and model information, and a short 'how it works'."""

from __future__ import annotations

import streamlit as st

from components import cards
from components.theme import current_theme, set_theme
from config import APP_NAME, APP_TAGLINE, APP_VERSION, DISCLAIMER, database_path, metrics_file
from core.performance import NOT_AVAILABLE, build_view
from ml.predict import ModelUnavailableError, model_info


def _theme_changed() -> None:
    choice = st.session_state.get("theme_setting")
    if choice in ("Dark", "Light"):
        set_theme(choice.lower())


def render() -> None:
    cards.page_header("Settings", "Preferences and information about this installation. There are no accounts to manage.")

    st.markdown("#### Appearance")
    theme = current_theme()
    st.session_state["theme_setting"] = "Light" if theme == "light" else "Dark"
    st.segmented_control("Theme", ["Dark", "Light"], key="theme_setting", on_change=_theme_changed,
                         help="Dark is the default. The sidebar switch changes the same setting.")
    if st.session_state.get("_theme_save_failed"):
        st.warning("The theme changed for this session but could not be saved.")

    st.markdown("#### App")
    cards.show_table(["Item", "Value"], [
        ["Name", APP_NAME],
        ["Version", APP_VERSION],
        ["Description", APP_TAGLINE],
        ["Database", str(database_path().name)],
        ["Logs", "logs/fraudshield.log"],
    ], compact=True, wrap=(1,))

    st.markdown("#### Model")
    try:
        info = model_info()
        status = "Ready"
        model_rows = [
            ["Status", status],
            ["Algorithm", info["algorithm"]],
            ["Trained at (UTC)", info["trained_at"]],
            ["Inputs (in order)", ", ".join(info["features"])],
            ["Verdict cutoff", "0.50 (50%)"],
        ]
    except ModelUnavailableError as exc:
        model_rows = [["Status", f"Unavailable: {exc}"]]
    cards.show_table(["Item", "Value"], model_rows, compact=True, wrap=(1,))
    st.caption("Model metrics are on the Model Performance page.")

    st.markdown("#### Dataset")
    view = build_view()
    if view["available"]:
        ds = view["synthetic"]["dataset"] or {}
        cards.show_table(["Item", "Value"], [
            ["Training data", ds.get("source", NOT_AVAILABLE)],
            ["Real customer data", "None used"],
            ["Rows", f"{ds.get('total_rows', NOT_AVAILABLE)}"],
            ["Report file", metrics_file().name],
        ], compact=True, wrap=(1,))
    else:
        st.caption(f"No evaluation report found ({metrics_file().name}). Run `python -m ml.train`.")

    st.markdown("#### How it works")
    st.markdown(
        "1. **Enter** a transaction and the customer's usual pattern. Only fields the model uses are asked for.\n"
        "2. **Validate** each value. Invalid input is explained and nothing is saved.\n"
        "3. **Derive** the eight model inputs with the same code used during training: amount ratio, hour checks, city and channel comparisons, recent purchase count, and merchant category.\n"
        "4. **Score** with the trained model. The probability is compared with the 50% cutoff to give the result.\n"
        "5. **Save** the analysis with its reference, inputs, score, and model version. Records are never deleted by the app."
    )
    st.markdown("**Risk categories:** LOW below 50% · MEDIUM 50% to below 70% · HIGH 70% and above.")
    st.markdown(f'<div class="fs-note">{DISCLAIMER}</div>', unsafe_allow_html=True)
