"""Plotly charts that follow the active theme."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

RISK_COLORS = {"LOW": "#10b981", "MEDIUM": "#f59e0b", "HIGH": "#f43f5e"}


def _paint(fig, theme: str, title: str, height: int = 330):
    ink = "#e8eef9" if theme == "dark" else "#0f172a"
    fig.update_layout(
        title=title,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color=ink,
        margin=dict(l=8, r=8, t=48, b=8),
        height=height,
        legend_title_text="",
    )
    return fig


def bar_chart(rows: list[dict], x: str, y: str, theme: str, title: str):
    frame = pd.DataFrame(rows)
    if frame.empty:
        frame = pd.DataFrame({x: ["None"], y: [0]})
    fig = px.bar(frame, x=x, y=y, color_discrete_sequence=["#2dd4bf"])
    return _paint(fig, theme, title)


def risk_bar_chart(rows: list[dict], theme: str, title: str):
    frame = pd.DataFrame(rows or [{"risk": "LOW", "count": 0}])
    fig = px.bar(
        frame,
        x="risk",
        y="count",
        color="risk",
        color_discrete_map=RISK_COLORS,
        category_orders={"risk": ["LOW", "MEDIUM", "HIGH"]},
    )
    fig.update_layout(showlegend=False)
    return _paint(fig, theme, title)


def line_chart(rows: list[dict], theme: str, title: str):
    frame = pd.DataFrame(rows or [{"day": "—", "transactions": 0, "high": 0}])
    fig = px.line(frame, x="day", y=["transactions", "high"], markers=True, color_discrete_sequence=["#60a5fa", "#fb7185"])
    return _paint(fig, theme, title)


def importance_chart(rows: list[dict], theme: str, title: str):
    frame = pd.DataFrame(rows or [{"feature": "—", "importance": 0.0}])
    frame = frame.sort_values("importance")
    fig = px.bar(frame, x="importance", y="feature", orientation="h", color_discrete_sequence=["#2dd4bf"])
    fig.update_layout(xaxis_title="Drop in PR-AUC when shuffled", yaxis_title="")
    return _paint(fig, theme, title, height=360)


def confusion(matrix: list, theme: str):
    fig = go.Figure(
        data=go.Heatmap(
            z=matrix,
            x=["Predicted legitimate", "Predicted suspicious"],
            y=["Actual legitimate", "Actual fraud"],
            text=matrix,
            texttemplate="%{text}",
            colorscale="Teal",
            showscale=False,
        )
    )
    return _paint(fig, theme, "Held-out confusion matrix")
