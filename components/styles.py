"""Global CSS built from design tokens. Covers Streamlit chrome so both themes stay readable."""

from __future__ import annotations

import streamlit as st

from components.tokens import tokens


def _css(t: dict) -> str:
    return f"""
    <style>
    :root {{
      --fs-bg: {t['bg']}; --fs-surface: {t['surface']}; --fs-surface-2: {t['surface_2']};
      --fs-border: {t['border']}; --fs-text: {t['text']}; --fs-muted: {t['muted']};
      --fs-accent: {t['accent']}; --fs-accent-text: {t['accent_text']}; --fs-accent-soft: {t['accent_soft']};
      --fs-link: {t['link']}; --fs-shadow: {t['shadow']}; --fs-input: {t['input_bg']};
      --fs-legit-bg: {t['legit_bg']}; --fs-legit-text: {t['legit_text']}; --fs-legit-border: {t['legit_border']};
      --fs-fraud-bg: {t['fraud_bg']}; --fs-fraud-text: {t['fraud_text']}; --fs-fraud-border: {t['fraud_border']};
      --fs-warn-bg: {t['warn_bg']}; --fs-warn-text: {t['warn_text']};
      --fs-info-bg: {t['info_bg']}; --fs-info-text: {t['info_text']};
      --fs-risk-low: {t['risk_low']}; --fs-risk-medium: {t['risk_medium']}; --fs-risk-high: {t['risk_high']};
      --fs-toggle-off: {t['toggle_off']}; --fs-toggle-off-border: {t['toggle_off_border']};
      --fs-toggle-knob-off: {t['toggle_knob_off']}; --fs-toggle-knob-on: {t['toggle_knob_on']};
    }}
    html, body, .stApp, [data-testid="stAppViewContainer"] {{
      background: var(--fs-bg) !important; color: var(--fs-text) !important;
      font-family: "Inter", "Segoe UI", system-ui, -apple-system, Roboto, "Helvetica Neue", Arial, sans-serif;
    }}
    [data-testid="stHeader"] {{ background: transparent !important; }}
    .block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1240px; }}
    h1, h2, h3, h4 {{ color: var(--fs-text) !important; letter-spacing: -0.01em; }}
    h1 {{ font-size: 1.6rem !important; font-weight: 700 !important; margin-bottom: .2rem !important; }}
    h2 {{ font-size: 1.2rem !important; font-weight: 650 !important; }}
    h3 {{ font-size: 1.02rem !important; font-weight: 650 !important; }}
    p, li, label, span, small, div {{ color: inherit; }}
    .fs-muted {{ color: var(--fs-muted) !important; }}
    .fs-page-sub {{ color: var(--fs-muted); font-size: .95rem; margin: 0 0 1.1rem 0; }}

    /* Sidebar */
    [data-testid="stSidebar"] {{
      background: var(--fs-surface) !important; border-right: 1px solid var(--fs-border) !important;
    }}
    [data-testid="stSidebar"] {{ min-width: 296px !important; max-width: 296px !important; }}
    /* Narrow screens: Streamlit leaves a 40px strip of the collapsed sidebar over the page. Hide it fully. */
    @media (max-width: 767px) {{
      [data-testid="stSidebar"][aria-expanded="false"] {{ transform: translateX(-100%) !important; margin-left: 0 !important; }}
    }}
    [data-testid="stSidebarHeader"] {{ padding-top: .6rem; }}
    [data-testid="stSidebarNav"], [data-testid="stSidebarNavItems"] {{ padding-top: .25rem; }}
    [data-testid="stSidebarNavLink"] {{
      border-radius: 8px; margin: 2px 8px; padding: .35rem .6rem; color: var(--fs-muted) !important;
      transition: background .15s ease, color .15s ease;
    }}
    [data-testid="stSidebarNavLink"]:hover {{ background: var(--fs-surface-2); color: var(--fs-text) !important; }}
    [data-testid="stSidebarNavLink"][aria-current="page"] {{
      background: var(--fs-accent-soft) !important; color: var(--fs-text) !important;
      box-shadow: inset 3px 0 0 var(--fs-accent);
    }}
    [data-testid="stSidebarNavLink"] span {{ color: inherit !important; font-weight: 550; }}
    [data-testid="stSidebarNavLink"] [data-testid="stIconMaterial"] {{ color: var(--fs-accent) !important; }}
    [data-testid="stSidebarUserContent"] {{ padding-top: 0 !important; }}
    .fs-brand {{ display:flex; align-items:center; gap:.55rem; padding:.2rem .4rem .8rem .4rem; }}
    .fs-brand-name {{ font-weight: 750; font-size: 1.02rem; color: var(--fs-text); line-height: 1.1; }}
    .fs-brand-tag {{ font-size: .72rem; color: var(--fs-muted); }}
    .fs-sidebar-foot {{ font-size: .76rem; color: var(--fs-muted); line-height: 1.4; margin-top: .6rem; }}

    /* Cards and metric tiles */
    .fs-card {{
      background: var(--fs-surface); border: 1px solid var(--fs-border); border-radius: 12px;
      padding: 1rem 1.1rem; box-shadow: var(--fs-shadow); margin-bottom: .8rem;
    }}
    .fs-kpi-label {{ font-size: .78rem; color: var(--fs-muted); text-transform: uppercase; letter-spacing: .04em; font-weight: 600; }}
    .fs-kpi-value {{ font-size: 1.55rem; font-weight: 720; color: var(--fs-text); line-height: 1.2; margin-top: .15rem; }}
    .fs-kpi-note {{ font-size: .78rem; color: var(--fs-muted); margin-top: .15rem; }}
    .fs-kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: .8rem; margin-bottom: .6rem; }}

    /* Verdict banners */
    .fs-verdict {{ border-radius: 12px; padding: 1rem 1.15rem; border: 1px solid; margin-bottom: .9rem; }}
    .fs-verdict-legit {{ background: var(--fs-legit-bg); border-color: var(--fs-legit-border); color: var(--fs-legit-text); }}
    .fs-verdict-fraud {{ background: var(--fs-fraud-bg); border-color: var(--fs-fraud-border); color: var(--fs-fraud-text); }}
    .fs-verdict-title {{ font-size: 1.2rem; font-weight: 750; letter-spacing: .01em; }}
    .fs-verdict-sub {{ font-size: .9rem; margin-top: .25rem; opacity: 1; }}
    .fs-badge {{
      display: inline-block; padding: .14rem .55rem; border-radius: 999px; font-size: .75rem; font-weight: 700;
      border: 1px solid currentColor; letter-spacing: .03em; white-space: nowrap;
    }}
    .fs-badge-LOW {{ color: var(--fs-risk-low); background: transparent; }}
    .fs-badge-MEDIUM {{ color: var(--fs-risk-medium); background: transparent; }}
    .fs-badge-HIGH {{ color: var(--fs-risk-high); background: transparent; }}
    .fs-badge-legit {{ color: var(--fs-legit-text); background: var(--fs-legit-bg); border-color: var(--fs-legit-border); }}
    .fs-badge-fraud {{ color: var(--fs-fraud-text); background: var(--fs-fraud-bg); border-color: var(--fs-fraud-border); }}
    .fs-disclaimer {{
      background: var(--fs-info-bg); color: var(--fs-info-text); border-radius: 10px; padding: .75rem .9rem;
      font-size: .86rem; line-height: 1.45; margin: .6rem 0 .2rem 0; border: 1px solid var(--fs-border);
    }}
    .fs-note {{ font-size: .84rem; color: var(--fs-muted); line-height: 1.45; }}
    .fs-warn {{ background: var(--fs-warn-bg); color: var(--fs-warn-text); border-radius: 10px; padding: .65rem .85rem; font-size: .88rem; margin: .4rem 0; }}

    /* Tables */
    .fs-table-wrap {{ overflow-x: auto; border: 1px solid var(--fs-border); border-radius: 10px; background: var(--fs-surface); }}
    table.fs-table {{ width: 100%; border-collapse: collapse; font-size: .86rem; color: var(--fs-text); }}
    table.fs-table th {{
      text-align: left; background: var(--fs-surface-2); color: var(--fs-muted); font-weight: 650;
      padding: .5rem .7rem; border-bottom: 1px solid var(--fs-border); white-space: nowrap;
    }}
    table.fs-table td {{ padding: .45rem .7rem; border-bottom: 1px solid var(--fs-border); vertical-align: top; }}
    table.fs-table tr:last-child td {{ border-bottom: none; }}
    table.fs-table td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    table.fs-table td.wrap {{ white-space: normal; min-width: 220px; }}
    table.fs-table-compact td, table.fs-table-compact th {{ padding: .3rem .55rem; }}

    /* Inputs, selects, popovers (BaseWeb) */
    [data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="textarea"],
    [data-baseweb="select"] > div, [data-baseweb="datepicker"] input, [data-testid="stNumberInputContainer"] {{
      background-color: var(--fs-input) !important; color: var(--fs-text) !important;
      border-color: var(--fs-border) !important;
    }}
    [data-baseweb="input"] input, [data-baseweb="base-input"] input, [data-baseweb="textarea"] textarea,
    [data-baseweb="select"] div, [data-baseweb="select"] span, [data-testid="stNumberInput"] input {{
      color: var(--fs-text) !important; -webkit-text-fill-color: var(--fs-text) !important;
    }}
    [data-baseweb="input"] > div, [data-baseweb="select"] > div {{ border-color: var(--fs-border) !important; }}
    [data-testid="stNumberInput"] button {{ background: var(--fs-surface-2) !important; color: var(--fs-text) !important; border-color: var(--fs-border) !important; }}
    [data-testid="stNumberInput"] button svg {{ fill: var(--fs-text) !important; }}
    [data-baseweb="popover"] > div, [data-baseweb="popover"] ul, [data-baseweb="menu"], [role="listbox"] {{
      background: var(--fs-surface) !important; color: var(--fs-text) !important; border: 1px solid var(--fs-border) !important;
    }}
    [data-baseweb="menu"] li, [role="option"] {{ background: var(--fs-surface) !important; color: var(--fs-text) !important; }}
    [data-baseweb="menu"] li:hover, [role="option"]:hover, [role="option"][aria-selected="true"] {{
      background: var(--fs-surface-2) !important; color: var(--fs-text) !important;
    }}
    [data-testid="stTooltipContent"], [data-baseweb="tooltip"] > div, [role="tooltip"] {{
      background: var(--fs-surface-2) !important; color: var(--fs-text) !important; border: 1px solid var(--fs-border) !important;
    }}
    [data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label, label[data-testid="stWidgetLabel"] {{
      color: var(--fs-text) !important; font-weight: 550; font-size: .9rem;
    }}
    [data-testid="stCaptionContainer"], .stCaption, [data-testid="stCaptionContainer"] p {{ color: var(--fs-muted) !important; }}

    /* Buttons */
    .stButton button, .stDownloadButton button, .stFormSubmitButton button {{
      border-radius: 9px !important; font-weight: 620 !important; border: 1px solid var(--fs-border) !important;
      background: var(--fs-surface-2) !important; color: var(--fs-text) !important;
    }}
    .stButton button:hover, .stDownloadButton button:hover, .stFormSubmitButton button:hover {{
      border-color: var(--fs-accent) !important; color: var(--fs-text) !important;
    }}
    .stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"],
    [data-testid="stBaseButton-primary"] {{
      background: var(--fs-accent) !important; color: var(--fs-accent-text) !important; border-color: var(--fs-accent) !important;
    }}
    .stButton button[kind="primary"] *, [data-testid="stBaseButton-primary"] * {{ color: var(--fs-accent-text) !important; }}
    /* Segmented control (Settings > Theme). Streamlit 1.51 marks the selected segment with
       data-testid "stBaseButton-segmented_controlActive"; both states are set explicitly so the
       label contrast does not depend on Streamlit's built-in palette. */
    [data-testid="stBaseButton-segmented_control"], [data-testid="stBaseButton-segmented_controlActive"] {{
      background: var(--fs-surface-2) !important; color: var(--fs-text) !important; border: 1px solid var(--fs-border) !important;
    }}
    [data-testid="stBaseButton-segmented_control"] *, [data-testid="stBaseButton-segmented_controlActive"] * {{ color: inherit !important; }}
    [data-testid="stBaseButton-segmented_controlActive"] {{
      background: var(--fs-accent) !important; color: var(--fs-accent-text) !important; border-color: var(--fs-accent) !important;
    }}

    /* Sidebar theme switch. The unchecked track needs a visible fill and border on light backgrounds. */
    [data-testid="stSidebar"] label[data-baseweb="checkbox"] > div:first-child {{
      background: var(--fs-toggle-off) !important; border: 1px solid var(--fs-toggle-off-border) !important;
      box-sizing: border-box;
    }}
    [data-testid="stSidebar"] label[data-baseweb="checkbox"] > div:first-child > div {{
      background: var(--fs-toggle-knob-off) !important;
    }}
    [data-testid="stSidebar"] label[data-baseweb="checkbox"]:has(input:checked) > div:first-child {{
      background: var(--fs-accent) !important; border-color: var(--fs-accent) !important;
    }}
    [data-testid="stSidebar"] label[data-baseweb="checkbox"]:has(input:checked) > div:first-child > div {{
      background: var(--fs-toggle-knob-on) !important;
    }}

    /* Uploader, expander, alerts, tabs, toggle */
    [data-testid="stFileUploaderDropzone"] {{ background: var(--fs-surface) !important; border: 1.5px dashed var(--fs-border) !important; }}
    [data-testid="stFileUploaderDropzone"] * {{ color: var(--fs-text) !important; }}
    [data-testid="stFileUploaderDeleteBtn"] button, [data-testid="stFileUploaderDropzone"] button {{ background: var(--fs-surface-2) !important; color: var(--fs-text) !important; }}
    [data-testid="stExpander"] details, [data-testid="stExpander"] summary {{
      background: var(--fs-surface) !important; color: var(--fs-text) !important; border-color: var(--fs-border) !important;
    }}
    [data-testid="stAlert"] {{ border-radius: 10px; }}
    [data-testid="stAlert"] * {{ color: inherit; }}
    .stTabs [data-baseweb="tab"] {{ color: var(--fs-muted) !important; }}
    .stTabs [aria-selected="true"] {{ color: var(--fs-text) !important; }}
    .stTabs [data-baseweb="tab-highlight"] {{ background: var(--fs-accent) !important; }}
    [data-testid="stForm"] {{ background: var(--fs-surface); border: 1px solid var(--fs-border); border-radius: 12px; padding: 1rem 1.1rem; }}
    [data-testid="stMetricValue"] {{ color: var(--fs-text) !important; }}
    hr {{ border-color: var(--fs-border) !important; }}
    a {{ color: var(--fs-link) !important; }}
    code {{ color: var(--fs-text) !important; background: var(--fs-surface-2) !important; }}
    </style>
    """


def inject_css(theme: str) -> None:
    st.markdown(_css(tokens(theme)), unsafe_allow_html=True)
