"""Dashboard: numbers and charts derived from saved analyses only."""

from __future__ import annotations

import streamlit as st

from components import cards
from components.charts import bar, donut, line
from components.theme import current_theme
from core.dashboard import dashboard_stats
from core.utils import format_ist_naive, inr
from views.common import analyze_button, safe_db


def render() -> None:
    cards.page_header("Dashboard", "Totals, risk mix, and recent activity from every saved analysis.")
    stats = safe_db(dashboard_stats, "The dashboard could not load saved analyses.")
    if stats is None:
        return
    if stats["total"] == 0:
        _onboarding()
        return

    theme = current_theme()
    rate = stats["flag_rate"]
    cards.kpi_grid([
        ("Total analysed", f"{stats['total']:,}", "All saved analyses"),
        ("Legitimate", f"{stats['legitimate']:,}", f"{stats['legitimate'] / stats['total'] * 100:.1f}% of analysed"),
        ("Potential fraud", f"{stats['potential_fraud']:,}", "Scored at or above 50%"),
        (
            "Potential-fraud flag rate",
            "Not available" if rate is None else f"{rate * 100:.1f}%",
            f"{stats['potential_fraud']:,} flagged ÷ {stats['total']:,} analysed",
        ),
    ])
    st.caption("Confirmed fraud outcomes are not stored, so this is the share flagged by the model, not a measured detection rate.")

    left, right = st.columns([1.1, 1])
    with left:
        st.markdown("#### Verdict mix")
        st.plotly_chart(
            donut(["Legitimate", "Potential fraud"], [stats["legitimate"], stats["potential_fraud"]], ["#10b981", "#fb7161"], theme),
            width="stretch", config={"displayModeBar": False},
        )
    with right:
        st.markdown("#### Risk distribution")
        risks = stats["risk_counts"]
        st.plotly_chart(
            bar(["LOW", "MEDIUM", "HIGH"], [risks["LOW"], risks["MEDIUM"], risks["HIGH"]], theme,
                colors=["#34d399", "#fbbf24", "#fb7161"], height=270, y_title="Analyses"),
            width="stretch", config={"displayModeBar": False},
        )
        st.caption("LOW below 50% · MEDIUM 50% to below 70% · HIGH 70% and above")

    st.markdown("#### Amount trend")
    if stats["trend_valid"]:
        dates = [row["date"].isoformat() for row in stats["trend"]]
        st.plotly_chart(
            line(dates, {
                "Total amount (INR)": [row["amount"] for row in stats["trend"]],
            }, theme, height=260, y_title="INR"),
            width="stretch", config={"displayModeBar": False},
        )
        st.caption(f"By transaction date (IST), last {stats['trend_days']} days. Average amount analysed: {inr(stats['average_amount'])}.")
    else:
        cards.empty_state("Amount trend", "Trends appear once analyses span at least two transaction dates.")

    st.markdown("#### Recent activity")
    rows = [
        [
            r["reference"], format_ist_naive(r["created_at"]), inr(r["amount"]),
            r["merchant_category"], "Potential fraud" if r["verdict"] == "POTENTIAL_FRAUD" else "Legitimate",
            f"{r['probability'] * 100:.1f}%", r["risk_category"],
        ]
        for r in stats["recent"]
    ]
    cards.show_table(["Reference", "Analysed", "Amount", "Merchant", "Result", "Score", "Risk"], rows, numeric=(2, 5), compact=True)


def _onboarding() -> None:
    cards.empty_state(
        "No transactions analysed yet",
        "Analyse one transaction by hand, or upload a CSV of transactions. Each saved analysis appears on this dashboard.",
    )
    cols = st.columns(3)
    steps = [
        ("1 · Enter", "Describe the transaction and the customer's usual pattern."),
        ("2 · Analyse", "The trained model returns a probability and a risk category."),
        ("3 · Review", "Results are saved with a reference so you can search them later."),
    ]
    for col, (title, body) in zip(cols, steps):
        with col:
            cards.render(f'<div class="fs-card"><div class="fs-kpi-label">{title}</div><p class="fs-note" style="margin:.4rem 0 0 0">{body}</p></div>')
    analyze_button(primary=True)
