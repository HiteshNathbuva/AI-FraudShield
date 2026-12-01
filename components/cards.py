"""HTML building blocks. Every piece of user-supplied text is escaped before rendering."""

from __future__ import annotations

import html
from typing import Iterable, Sequence

import streamlit as st

from config import DISCLAIMER

LEGIT_LABEL = "LEGITIMATE TRANSACTION"
FRAUD_LABEL = "POTENTIAL FRAUD DETECTED"
RISK_LEGEND = "Risk category: LOW below 50%, MEDIUM 50% to below 70%, HIGH 70% and above."


def esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def render(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def page_header(title: str, subtitle: str = "") -> None:
    sub = f'<p class="fs-page-sub">{esc(subtitle)}</p>' if subtitle else ""
    render(f"<h1>{esc(title)}</h1>{sub}")


def kpi_grid(items: Iterable[tuple[str, str, str]]) -> None:
    tiles = "".join(
        f'<div class="fs-card" style="margin:0"><div class="fs-kpi-label">{esc(label)}</div>'
        f'<div class="fs-kpi-value">{esc(value)}</div><div class="fs-kpi-note">{esc(note)}</div></div>'
        for label, value, note in items
    )
    render(f'<div class="fs-kpi-grid">{tiles}</div>')


def risk_badge(category: str) -> str:
    return f'<span class="fs-badge fs-badge-{esc(category)}">{esc(category)} RISK</span>'


def verdict_banner(verdict: str, probability: float, category: str) -> None:
    is_fraud = verdict == "POTENTIAL_FRAUD"
    css = "fs-verdict-fraud" if is_fraud else "fs-verdict-legit"
    title = FRAUD_LABEL if is_fraud else LEGIT_LABEL
    sub = (
        f"Model probability {probability * 100:.1f}%. This is a risk prediction, not a confirmed fraud finding."
        if is_fraud
        else f"Model probability {probability * 100:.1f}%. No fraud signal above the decision cutoff of 50%."
    )
    render(
        f'<div class="fs-verdict {css}" role="status">'
        f'<div class="fs-verdict-title">{esc(title)}</div>'
        f'<div class="fs-verdict-sub">{esc(sub)} {risk_badge(category)}</div></div>'
    )


def disclaimer() -> None:
    render(f'<div class="fs-disclaimer">{esc(DISCLAIMER)}</div>')


def table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    numeric: Sequence[int] = (),
    compact: bool = False,
    wrap: Sequence[int] = (),
    raw_html: bool = False,
) -> str:
    """Build an HTML table. Every cell is escaped unless ``raw_html=True``.

    Cells often hold user-supplied text (city, merchant, CSV values), so escaping is the default.
    ``raw_html=True`` is an explicit opt-in for trusted markup built by this app; no caller should pass
    user input through it.
    """
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body_rows = []
    for row in rows:
        cells = []
        for index, cell in enumerate(row):
            classes = []
            if index in numeric:
                classes.append("num")
            if index in wrap:
                classes.append("wrap")
            klass = f' class="{" ".join(classes)}"' if classes else ""
            content = ("" if cell is None else str(cell)) if raw_html else esc(cell)
            cells.append(f"<td{klass}>{content}</td>")
        body_rows.append("<tr>" + "".join(cells) + "</tr>")
    table_class = "fs-table fs-table-compact" if compact else "fs-table"
    empty = f'<tr><td colspan="{len(headers)}" class="fs-muted">No rows to show.</td></tr>' if not rows else ""
    return (
        f'<div class="fs-table-wrap"><table class="{table_class}"><thead><tr>{head}</tr></thead>'
        f"<tbody>{''.join(body_rows)}{empty}</tbody></table></div>"
    )


def show_table(headers, rows, numeric=(), compact=False, wrap=(), raw_html=False) -> None:
    render(table(headers, rows, numeric=numeric, compact=compact, wrap=wrap, raw_html=raw_html))


def empty_state(title: str, body: str) -> None:
    render(f'<div class="fs-card" style="text-align:left"><h3 style="margin-top:0">{esc(title)}</h3><p class="fs-note">{esc(body)}</p></div>')
