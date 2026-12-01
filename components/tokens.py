"""Design tokens for both themes. Every colour used by the UI comes from here.

Contrast targets: body text ≥ 4.5:1 against its surface; large or bold labels ≥ 3:1.
"""

from __future__ import annotations

TOKENS = {
    "dark": {
        "bg": "#0b1220",
        "surface": "#111b2e",
        "surface_2": "#17233b",
        "border": "#2a3a58",
        "text": "#e6edf7",
        "muted": "#a6b4cc",
        "accent": "#2dd4bf",
        "accent_text": "#04201c",
        "accent_soft": "rgba(45, 212, 191, 0.14)",
        "link": "#7dd3fc",
        "shadow": "0 1px 2px rgba(0,0,0,.35)",
        "input_bg": "#0d1729",
        "legit_bg": "#0d2b21",
        "legit_text": "#9ff5d2",
        "legit_border": "#10b981",
        "fraud_bg": "#3a1716",
        "fraud_text": "#ffd1cc",
        "fraud_border": "#fb7161",
        "risk_low": "#34d399",
        "risk_medium": "#fbbf24",
        "risk_high": "#fb7161",
        "warn_bg": "#3b2d0d",
        "warn_text": "#fde68a",
        "info_bg": "#0f2a3d",
        "info_text": "#bae6fd",
        "toggle_off": "#33425f",
        "toggle_off_border": "#6b7fa3",
        "toggle_knob_off": "#e6edf7",
        "toggle_knob_on": "#04201c",
        "chart_grid": "rgba(166,180,204,.18)",
        "chart_series": ["#2dd4bf", "#60a5fa", "#fbbf24", "#fb7161", "#a78bfa"],
    },
    "light": {
        "bg": "#f4f6fa",
        "surface": "#ffffff",
        "surface_2": "#eef2f8",
        "border": "#d3dce9",
        "text": "#0f172a",
        "muted": "#475569",
        "accent": "#0f766e",
        "accent_text": "#ffffff",
        "accent_soft": "rgba(15, 118, 110, 0.10)",
        "link": "#1d4ed8",
        "shadow": "0 1px 2px rgba(15,23,42,.06)",
        "input_bg": "#ffffff",
        "legit_bg": "#e7f6ee",
        "legit_text": "#0b4f2b",
        "legit_border": "#15803d",
        "fraud_bg": "#fdecea",
        "fraud_text": "#7a1d14",
        "fraud_border": "#c2410c",
        "risk_low": "#15803d",
        "risk_medium": "#a16207",
        "risk_high": "#b42318",
        "warn_bg": "#fff4d6",
        "warn_text": "#713f12",
        "info_bg": "#e6f1fb",
        "info_text": "#0c4a6e",
        "toggle_off": "#cbd5e1",
        "toggle_off_border": "#64748b",
        "toggle_knob_off": "#475569",
        "toggle_knob_on": "#ffffff",
        "chart_grid": "rgba(71,85,105,.18)",
        "chart_series": ["#0f766e", "#1d4ed8", "#b45309", "#c2410c", "#6d28d9"],
    },
}


def tokens(theme: str) -> dict:
    return TOKENS["light" if theme == "light" else "dark"]
