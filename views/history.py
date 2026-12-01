"""Transaction History: search, filter, sort, page, and open saved analyses."""

from __future__ import annotations

from datetime import date
from math import ceil

import streamlit as st

from components import cards
from core.history import RISK_FILTERS, SORT_OPTIONS, VERDICT_FILTERS, HistoryFilters, get_by_reference, query_history
from core.utils import format_ist_naive, inr
from views.common import safe_db

PAGE_SIZES = [10, 25, 50]


def render() -> None:
    cards.page_header("Transaction history", "Every saved analysis. Search, filter, sort, and open any record for its full explanation.")

    c1, c2, c3 = st.columns([2, 1, 1])
    search = c1.text_input("Search", key="h_search", placeholder="Reference, your ID, city, or merchant", max_chars=80)
    verdict = c2.selectbox("Result", list(VERDICT_FILTERS), key="h_verdict")
    risk = c3.selectbox("Risk level", list(RISK_FILTERS), key="h_risk", help="LOW below 50% · MEDIUM 50–69% · HIGH 70% and above.")
    d1, d2, d3, d4 = st.columns([1, 1, 1.3, 0.8])
    date_from = d1.date_input("From date (IST)", value=None, key="h_from", format="YYYY-MM-DD")
    date_to = d2.date_input("To date (IST)", value=None, key="h_to", format="YYYY-MM-DD")
    sort = d3.selectbox("Sort by", list(SORT_OPTIONS), key="h_sort")
    page_size = d4.selectbox("Rows", PAGE_SIZES, index=1, key="h_size")

    if date_from and date_to and date_from > date_to:
        st.error("'From date' must be on or before 'To date'.")
        return

    filters = HistoryFilters(
        search=search or "",
        verdict=VERDICT_FILTERS[verdict],
        risk=RISK_FILTERS[risk],
        date_from=date_from if isinstance(date_from, date) else None,
        date_to=date_to if isinstance(date_to, date) else None,
        sort=sort,
    )
    signature = (filters.search, verdict, risk, filters.date_from, filters.date_to, sort, page_size)
    if st.session_state.get("h_signature") != signature:
        st.session_state["h_signature"] = signature
        st.session_state["h_page"] = 1

    page = st.session_state.get("h_page", 1)
    result = safe_db(lambda: query_history(filters, page=page, page_size=page_size), "The history could not be loaded.")
    if result is None:
        return
    rows, total = result
    pages = max(1, ceil(total / page_size))
    if page > pages:
        st.session_state["h_page"] = pages
        st.rerun()

    if total == 0:
        if not any([filters.search, filters.verdict, filters.risk, filters.date_from, filters.date_to]):
            cards.empty_state("No saved analyses yet", "Analyze a transaction or upload a CSV. Results are kept here after a restart.")
        else:
            cards.empty_state("No matching transactions", "Clear or widen the filters to see more records.")
        return

    start = (page - 1) * page_size + 1
    end = min(page * page_size, total)
    st.caption(f"Showing {start:,}–{end:,} of {total:,} matching analyses")

    table_rows = []
    for r in rows:
        verdict_text = "Potential fraud" if r["verdict"] == "POTENTIAL_FRAUD" else "Legitimate"
        details = f"{r['merchant_category']} · {r['transaction_city']} · {r['channel']}"
        table_rows.append([
            r["reference"], format_ist_naive(r["transaction_at"]), details, inr(r["amount"]),
            verdict_text, f"{r['probability'] * 100:.1f}%", r["risk_category"],
        ])
    cards.show_table(
        ["Reference", "Transaction time (IST)", "Details", "Amount", "Prediction", "Score", "Risk"],
        table_rows, numeric=(3, 5), compact=True, wrap=(2,),
    )

    p1, p2, p3 = st.columns([1, 1, 3])
    p1.button("← Previous", key="h_prev", disabled=page <= 1, on_click=_move, args=(-1, pages))
    p2.button("Next →", key="h_next", disabled=page >= pages, on_click=_move, args=(1, pages))
    p3.caption(f"Page {page} of {pages}")

    st.markdown("#### Open a transaction")
    options = [r["reference"] for r in rows]
    chosen = st.selectbox("Reference", ["Choose a reference…"] + options, key="h_open",
                          help="Shows the full explanation and model inputs for this record.")
    if chosen and chosen != "Choose a reference…":
        _detail(chosen)


def _move(step: int, pages: int) -> None:
    st.session_state["h_page"] = min(max(1, st.session_state.get("h_page", 1) + step), pages)


def _detail(reference: str) -> None:
    record = safe_db(lambda: get_by_reference(reference), "That record could not be loaded.")
    if record is None:
        st.error("That record no longer exists.")
        return
    cards.verdict_banner(record["verdict"], record["probability"], record["risk_category"])
    cards.kpi_grid([
        ("Reference", record["reference"], f"Your ID: {record['external_id']}" if record["external_id"] else "No external ID"),
        ("Amount", inr(record["amount"]), f"Typical purchase {inr(record['customer_avg_amount'])}"),
        ("Transaction time", format_ist_naive(record["transaction_at"]), f"Saved {format_ist_naive(record['created_at'])}"),
        ("Model", record["model_algorithm"], record["model_version"][:40]),
    ])
    st.markdown("**Explanation**")
    for line in record["indicators"]:
        st.markdown(f"- {line}")
    f = record["features"]
    rows = [
        ["Merchant category", record["merchant_category"]],
        ["Transaction city / home city", f"{record['transaction_city']} / {record['home_city']}"],
        ["Channel used / usual channel", f"{record['channel']} / {record['usual_channel']}"],
        ["Usual hours (IST)", f"{record['usual_hour_start']:02d}:00 – {record['usual_hour_end']:02d}:59"],
        ["Purchases in previous 30 min", str(record["recent_count"])],
        ["Model features", f"amount={f['amount']:.2f}, hour={int(f['hour'])}, amount_to_avg={f['amount_to_avg']:.4f}, "
                           f"unusual_hour={int(f['unusual_hour'])}, unfamiliar_location={int(f['unfamiliar_location'])}, "
                           f"new_device={int(f['new_device'])}, recent_count={int(f['recent_count'])}, merchant_code={int(f['merchant_code'])}"],
    ]
    cards.show_table(["Input", "Value"], rows, compact=True, wrap=(1,))
    cards.disclaimer()
