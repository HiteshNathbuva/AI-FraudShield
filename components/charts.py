"""Plotly charts that follow the active theme."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def _paint(fig, theme: str, title: str):
    ink = "#e8eef9" if theme == "dark" else "#0f172a"
    fig.update_layout(
        title=title,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color=ink,
        margin=dict(l=8, r=8, t=48, b=8),
        height=330,
        legend_title_text="",
    )
    return fig


def bar_chart(rows: list[dict], x: str, y: str, theme: str, title: str):
    frame = pd.DataFrame(rows)
    if frame.empty:
        frame = pd.DataFrame({x: ["None"], y: [0]})
    fig = px.bar(frame, x=x, y=y, color_discrete_sequence=["#2dd4bf"])
    return _paint(fig, theme, title)


def line_chart(rows: list[dict], theme: str, title: str):
    frame = pd.DataFrame(rows or [{"day": "—", "transactions": 0, "high": 0}])
    fig = px.line(frame, x="day", y=["transactions", "high"], markers=True, color_discrete_sequence=["#60a5fa", "#fb7185"])
    return _paint(fig, theme, title)


def confusion(matrix: list, theme: str):
    fig = go.Figure(
        data=go.Heatmap(
            z=matrix,
            x=["Predicted legitimate", "Predicted suspicious"],
            y=["Actual legitimate", "Actual fraud"],
            text=matrix,
            texttemplate="%{text}",
            colorscale="Teal",
        )
    )
    return _paint(fig, theme, "Held-out confusion matrix")
