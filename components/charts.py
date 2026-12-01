"""Plotly charts that take their colours from the active theme tokens."""

from __future__ import annotations

import plotly.graph_objects as go

from components.tokens import tokens


def _layout(fig: go.Figure, theme: str, height: int) -> go.Figure:
    t = tokens(theme)
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=t["text"], family="Inter, Segoe UI, system-ui, sans-serif", size=12),
        margin=dict(l=8, r=8, t=30, b=8),
        height=height,
        hoverlabel=dict(bgcolor=t["surface_2"], font=dict(color=t["text"]), bordercolor=t["border"]),
        legend=dict(font=dict(color=t["text"]), bgcolor="rgba(0,0,0,0)"),
    )
    fig.update_xaxes(gridcolor=t["chart_grid"], linecolor=t["border"], tickfont=dict(color=t["muted"]), title_font=dict(color=t["muted"]))
    fig.update_yaxes(gridcolor=t["chart_grid"], linecolor=t["border"], tickfont=dict(color=t["muted"]), title_font=dict(color=t["muted"]))
    return fig


def bar(labels, values, theme: str, color: str | None = None, height: int = 260, x_title: str = "", y_title: str = "", colors=None) -> go.Figure:
    t = tokens(theme)
    fig = go.Figure(go.Bar(x=list(labels), y=list(values), marker_color=colors or color or t["accent"], text=list(values), textposition="outside", textfont=dict(color=t["text"])))
    fig.update_layout(showlegend=False)
    top = max([float(v) for v in values] or [0.0])
    fig.update_yaxes(range=[0, top * 1.22 + 1])
    fig.update_xaxes(title_text=x_title)
    fig.update_yaxes(title_text=y_title)
    return _layout(fig, theme, height)


def donut(labels, values, colors, theme: str, height: int = 260) -> go.Figure:
    fig = go.Figure(go.Pie(labels=list(labels), values=list(values), hole=0.62, marker=dict(colors=list(colors), line=dict(color=tokens(theme)["surface"], width=2)), textinfo="percent", textfont=dict(color="#0b1220", size=13)))
    fig.update_layout(legend=dict(orientation="h", y=-0.1))
    return _layout(fig, theme, height)


def line(x, series: dict, theme: str, height: int = 280, y_title: str = "") -> go.Figure:
    t = tokens(theme)
    fig = go.Figure()
    for index, (name, values) in enumerate(series.items()):
        fig.add_trace(go.Scatter(x=list(x), y=list(values), mode="lines+markers", name=name, line=dict(color=t["chart_series"][index % len(t["chart_series"])], width=2.4)))
    fig.update_yaxes(title_text=y_title)
    return _layout(fig, theme, height)


def heatmap(matrix, labels, theme: str, height: int = 300) -> go.Figure:
    t = tokens(theme)
    fig = go.Figure(go.Heatmap(z=matrix, x=labels, y=labels, colorscale=[[0, t["surface_2"]], [1, "#5eead4"]], text=matrix, texttemplate="%{text}", showscale=False, textfont=dict(color="#0b1220", size=16)))
    fig.update_yaxes(autorange="reversed", title_text="Actual")
    fig.update_xaxes(title_text="Predicted")
    return _layout(fig, theme, height)
