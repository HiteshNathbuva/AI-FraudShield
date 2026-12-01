"""Shared presentation pieces. User-supplied text is escaped before HTML."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from config import DISCLAIMER
from core.utils import inr

LOGO = """
<svg width="46" height="46" viewBox="0 0 64 64" aria-hidden="true">
  <defs>
    <linearGradient id="fs" x1="10" y1="4" x2="54" y2="60" gradientUnits="userSpaceOnUse">
      <stop stop-color="#2dd4bf"/><stop offset="1" stop-color="#60a5fa"/>
    </linearGradient>
  </defs>
  <path d="M32 4L56 14V30C56 45 45 55 32 60C19 55 8 45 8 30V14L32 4Z" fill="url(#fs)"/>
  <path d="M22 33l7 7 14-16" fill="none" stroke="white" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""

BADGE_CLASS = {
    "LOW": "fs-low",
    "MEDIUM": "fs-medium",
    "HIGH": "fs-high",
    "SUSPICIOUS": "fs-high",
    "LIKELY_LEGITIMATE": "fs-ok",
    "COMPLETED": "fs-ok",
    "AUTHORIZED": "fs-ok",
    "CONFIRMED_BY_CUSTOMER": "fs-ok",
    "AWAITING_RESPONSE": "fs-medium",
    "PENDING_VERIFICATION": "fs-medium",
    "PENDING_REVIEW": "fs-medium",
    "NO_RESPONSE": "fs-medium",
    "HELD_FOR_REVIEW": "fs-high",
    "DENIED_BY_CUSTOMER": "fs-high",
    "DECLINED": "fs-high",
    "ROUTED_TO_BANK": "fs-medium",
    "UNDER_INVESTIGATION": "fs-medium",
    "ACTION_TAKEN": "fs-ok",
    "RESOLVED": "fs-ok",
    "OPEN": "fs-medium",
    "NOT_REQUIRED": "fs-neutral",
    "NORMAL": "fs-ok",
    "FRAUD": "fs-high",
}


def esc(value) -> str:
    return html.escape(str(value if value is not None else "—"))


def badge(value: str) -> str:
    label = str(value or "—")
    kind = BADGE_CLASS.get(label, "fs-neutral")
    return f'<span class="fs-badge {kind}">{esc(label.replace("_", " "))}</span>'


def hero(title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="fs-hero">{LOGO}<div><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div></div>',
        unsafe_allow_html=True,
    )


def kpis(items: list[tuple[str, str, str]]) -> None:
    cards = "".join(
        f'<div class="fs-kpi"><span>{esc(label)}</span><strong>{esc(value)}</strong><span>{esc(note)}</span></div>'
        for label, value, note in items
    )
    st.markdown(f'<div class="fs-kpis">{cards}</div>', unsafe_allow_html=True)


def panel(title: str, body: str) -> None:
    st.markdown(f'<div class="fs-panel"><strong>{esc(title)}</strong><div>{body}</div></div>', unsafe_allow_html=True)


def empty(title: str, body: str) -> None:
    st.markdown(f'<div class="fs-note"><strong>{esc(title)}</strong><br>{esc(body)}</div>', unsafe_allow_html=True)


def disclaimer() -> None:
    st.caption(DISCLAIMER)


def timeline(status: str) -> None:
    steps = ["ROUTED_TO_BANK", "UNDER_INVESTIGATION", "ACTION_TAKEN", "RESOLVED"]
    current = steps.index(status) if status in steps else 0
    items = []
    for index, step in enumerate(["SUBMITTED", *steps]):
        done = index <= current + 1
        items.append(f'<li class="{"done" if done else ""}">{esc(step.replace("_", " ").title())}</li>')
    st.markdown(f'<ol class="fs-time">{"".join(items)}</ol>', unsafe_allow_html=True)


def show_transactions(rows: list[dict], reveal_truth: bool = False) -> None:
    if not rows:
        empty("No transactions", "Purchases will appear here after a customer action or the live simulator.")
        return
    frame = pd.DataFrame(rows)
    frame["amount"] = frame["amount"].map(lambda value: inr(value))
    columns = [
        "txn_time_display",
        "ref",
        "customer",
        "bank_code",
        "merchant_name",
        "product_name",
        "amount",
        "payment_status",
        "risk_category",
        "probability",
        "model_prediction",
        "verification_status",
    ]
    if reveal_truth and "ground_truth" in frame.columns:
        columns.append("ground_truth")
    keep = [column for column in columns if column in frame.columns]
    renamed = frame[keep].rename(
        columns={
            "txn_time_display": "Time",
            "ref": "Transaction",
            "customer": "Customer",
            "bank_code": "Bank",
            "merchant_name": "Merchant",
            "product_name": "Product",
            "amount": "Amount",
            "payment_status": "Payment",
            "risk_category": "Risk",
            "probability": "Score",
            "model_prediction": "Model",
            "verification_status": "Verification",
            "ground_truth": "Simulator label",
        }
    )
    st.dataframe(renamed, use_container_width=True, hide_index=True)


def detail_badges(item: dict) -> None:
    parts = [
        badge(item.get("risk_category") or "LOW"),
        badge(item.get("model_prediction") or "—"),
        badge(item.get("verification_status") or "NOT_REQUIRED"),
        badge(item.get("payment_status") or "—"),
    ]
    if item.get("ground_truth"):
        parts.append(badge(item["ground_truth"]))
    st.markdown("".join(parts), unsafe_allow_html=True)
