"""Theme-aware CSS. Streamlit widgets are restyled; layout cards are custom HTML."""

from __future__ import annotations

import streamlit as st

THEMES = {
    "dark": {
        "bg": "#0b1220",
        "bg2": "#10192b",
        "card": "rgba(18, 26, 43, 0.92)",
        "text": "#e8eef9",
        "muted": "#9aa8c3",
        "accent": "#2dd4bf",
        "accent2": "#60a5fa",
        "line": "rgba(148, 163, 184, 0.22)",
        "shadow": "rgba(2, 8, 20, 0.35)",
        "input": "#0f172a",
    },
    "light": {
        "bg": "#f3f6fb",
        "bg2": "#ffffff",
        "card": "rgba(255, 255, 255, 0.94)",
        "text": "#0f172a",
        "muted": "#526077",
        "accent": "#0f766e",
        "accent2": "#1d4ed8",
        "line": "rgba(15, 23, 42, 0.10)",
        "shadow": "rgba(15, 23, 42, 0.08)",
        "input": "#ffffff",
    },
}


def inject_css(theme: str) -> None:
    color = THEMES[theme]
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@500;700&family=Source+Sans+3:wght@400;600;700&display=swap');
        .stApp {{
          color: {color["text"]};
          background:
            radial-gradient(1000px 420px at 0% -10%, rgba(45, 212, 191, .18), transparent 55%),
            radial-gradient(800px 380px at 100% 0%, rgba(96, 165, 250, .16), transparent 50%),
            {color["bg"]};
          overflow-x: hidden;
        }}
        html, body, [class*="css"] {{
          font-family: "Source Sans 3", "Segoe UI", sans-serif;
        }}
        h1, h2, h3, .fs-brand {{
          font-family: Outfit, "Segoe UI", sans-serif;
          letter-spacing: -0.03em;
        }}
        [data-testid="stSidebar"] {{
          background: {color["bg2"]};
          border-right: 1px solid {color["line"]};
        }}
        [data-testid="stHeader"] {{ background: transparent; }}
        .fs-hero, .fs-kpi, .fs-panel, .fs-note {{
          background: {color["card"]};
          border: 1px solid {color["line"]};
          border-radius: 18px;
          box-shadow: 0 12px 32px {color["shadow"]};
          animation: fs-rise .45s ease both;
        }}
        .fs-hero {{ display: flex; gap: 16px; align-items: center; padding: 18px 20px; margin-bottom: 14px; }}
        .fs-hero h1 {{ margin: 0; font-size: 1.8rem; }}
        .fs-hero p {{ margin: 4px 0 0; color: {color["muted"]}; }}
        .fs-kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; margin: 8px 0 16px; }}
        .fs-kpi {{ padding: 14px 16px; transition: transform .18s ease, border-color .18s ease; }}
        .fs-kpi:hover {{ transform: translateY(-2px); border-color: {color["accent"]}; }}
        .fs-kpi span {{ display: block; color: {color["muted"]}; font-size: .82rem; font-weight: 600; }}
        .fs-kpi strong {{ display: block; font-size: 1.45rem; margin-top: 4px; font-family: Outfit, sans-serif; }}
        .fs-panel {{ padding: 14px 16px; margin-bottom: 12px; }}
        .fs-note {{ padding: 12px 14px; color: {color["muted"]}; }}
        .fs-badge {{
          display: inline-flex; align-items: center; gap: 6px;
          border-radius: 999px; padding: 3px 10px; font-size: .78rem; font-weight: 700;
          border: 1px solid {color["line"]}; margin-right: 6px;
        }}
        .fs-low {{ color: #047857; background: rgba(16, 185, 129, .15); }}
        .fs-medium {{ color: #b45309; background: rgba(245, 158, 11, .18); }}
        .fs-high {{ color: #be123c; background: rgba(244, 63, 94, .16); animation: fs-pulse 2.2s ease infinite; }}
        .fs-ok {{ color: {color["accent"]}; background: rgba(45, 212, 191, .12); }}
        .fs-neutral {{ color: {color["text"]}; background: transparent; }}
        .fs-live::before {{
          content: ""; width: 8px; height: 8px; border-radius: 50%; background: #22c55e;
          display: inline-block; margin-right: 6px; animation: fs-pulse 1.4s infinite;
        }}
        .fs-time {{ list-style: none; padding: 0; margin: 8px 0 0; }}
        .fs-time li {{
          position: relative; padding: 0 0 12px 18px; color: {color["muted"]};
        }}
        .fs-time li::before {{
          content: ""; position: absolute; left: 0; top: 6px; width: 8px; height: 8px; border-radius: 50%;
          background: {color["line"]};
        }}
        .fs-time li.done {{ color: {color["text"]}; font-weight: 700; }}
        .fs-time li.done::before {{ background: {color["accent"]}; }}
        .stButton > button {{
          border-radius: 12px; font-weight: 700; transition: transform .15s ease, box-shadow .15s ease;
        }}
        .stButton > button:hover {{ transform: translateY(-1px); box-shadow: 0 8px 18px {color["shadow"]}; }}
        .stButton > button:active {{ transform: translateY(0); }}
        div[data-testid="stForm"] {{
          background: {color["card"]}; border: 1px solid {color["line"]}; border-radius: 16px; padding: 12px 14px 4px;
        }}
        .fs-page h2 {{ margin: 2px 0 2px; font-size: 1.6rem; }}
        .fs-page p {{ margin: 0 0 14px; color: {color["muted"]}; }}
        .fs-muted {{ color: {color["muted"]}; font-size: .85rem; }}
        .fs-amount {{ font-family: Outfit, sans-serif; font-size: 1.9rem; font-weight: 700; margin: 2px 0; }}
        .fs-row {{ display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; flex-wrap: wrap; }}
        .fs-bar {{ height: 10px; border-radius: 999px; background: {color["line"]}; overflow: hidden; margin: 10px 0 4px; }}
        .fs-bar > span {{ display: block; height: 100%; border-radius: 999px; transition: width .4s ease; }}
        .fs-list {{ margin: 6px 0 0 18px; padding: 0; color: {color["text"]}; }}
        .fs-list li {{ margin-bottom: 4px; }}
        .fs-notif {{ margin-bottom: 8px; padding: 10px 14px; }}
        .fs-notif.unread {{ border-left: 4px solid {color["accent"]}; }}
        div[data-testid="stMetric"] {{ background: {color["card"]}; border: 1px solid {color["line"]}; border-radius: 14px; padding: 10px 14px; }}
        @keyframes fs-rise {{
          from {{ opacity: 0; transform: translateY(8px); }}
          to {{ opacity: 1; transform: none; }}
        }}
        @keyframes fs-pulse {{
          0%, 100% {{ opacity: 1; }}
          50% {{ opacity: .55; }}
        }}
        @media (max-width: 800px) {{
          .fs-row {{ flex-direction: column; }}
          .fs-hero {{ flex-direction: column; align-items: flex-start; }}
          .fs-hero h1 {{ font-size: 1.45rem; }}
          .fs-kpis {{ grid-template-columns: 1fr 1fr; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
