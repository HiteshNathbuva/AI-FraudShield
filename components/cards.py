"""Shared presentation pieces. User-supplied text is escaped before HTML."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from config import DISCLAIMER
from core.notification_engine import list_notifications, mark_all_read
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

RISK_COLOR = {"LOW": "#10b981", "MEDIUM": "#f59e0b", "HIGH": "#f43f5e"}


def esc(value) -> str:
    return html.escape(str(value if value is not None else "—"))


def badge(value: str) -> str:
    label = str(value or "—")
    kind = BADGE_CLASS.get(label, "fs-neutral")
    return f'<span class="fs-badge {kind}">{esc(label.replace("_", " "))}</span>'


def page_title(title: str, caption: str = "") -> None:
    sub = f"<p>{esc(caption)}</p>" if caption else ""
    st.markdown(f'<div class="fs-page"><h2>{esc(title)}</h2>{sub}</div>', unsafe_allow_html=True)



def kpis(items: list[tuple[str, str, str]]) -> None:
    cards = "".join(
        f'<div class="fs-kpi"><span>{esc(label)}</span><strong>{esc(value)}</strong><span>{esc(note)}</span></div>'
        for label, value, note in items
    )
    st.markdown(f'<div class="fs-kpis">{cards}</div>', unsafe_allow_html=True)



def empty(title: str, body: str) -> None:
    st.markdown(f'<div class="fs-note"><strong>{esc(title)}</strong><br>{esc(body)}</div>', unsafe_allow_html=True)


def disclaimer() -> None:
    st.caption(DISCLAIMER)


def risk_bar(probability, risk: str | None) -> None:
    """Visual score for the model. It is a risk signal, never a verdict."""
    pct = 0.0 if probability is None else max(0.0, min(100.0, float(probability) * 100))
    color = RISK_COLOR.get(risk or "", "#60a5fa")
    st.markdown(
        f'<div class="fs-bar" role="meter" aria-label="Model risk score" aria-valuemin="0" '
        f'aria-valuemax="100" aria-valuenow="{pct:.1f}"><span style="width:{pct:.1f}%;background:{color}"></span></div>'
        f'<div class="fs-muted">Model risk score {pct:.1f}% · a signal, not proof of fraud</div>',
        unsafe_allow_html=True,
    )


def timeline(status: str) -> None:
    steps = ["ROUTED_TO_BANK", "UNDER_INVESTIGATION", "ACTION_TAKEN", "RESOLVED"]
    current = steps.index(status) if status in steps else -1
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
            "ground_truth": "Simulator label (demo only)",
        }
    )
    st.dataframe(
        renamed,
        width="stretch",
        hide_index=True,
        column_config={
            "Score": st.column_config.ProgressColumn("Score", min_value=0.0, max_value=1.0, format="%.2f"),
        },
    )


def txn_detail(item: dict, reveal_truth: bool = False) -> None:
    """Explain one scored transaction: amount, status, score, and the reasons behind it."""
    st.markdown(
        f'<div class="fs-panel"><div class="fs-row"><div>'
        f'<div class="fs-muted">{esc(item["txn_time_display"])} · {esc(item["ref"])}</div>'
        f'<div class="fs-amount">{esc(inr(item["amount"]))}</div>'
        f'<div>{esc(item["merchant_name"])} · {esc(item["product_name"])}</div></div>'
        f'<div>{badge(item.get("risk_category") or "LOW")} {badge(item["payment_status"])}</div></div></div>',
        unsafe_allow_html=True,
    )
    risk_bar(item.get("probability"), item.get("risk_category"))
    kpis(
        [
            ("Location", str(item["location"]), "Where it happened"),
            ("Channel", str(item["device_type"]), "Device or rail used"),
            ("Model prediction", str(item.get("model_prediction") or "—").replace("_", " ").title(), "Score ≥ medium band"),
            ("Verification", str(item.get("verification_status") or "NOT_REQUIRED").replace("_", " ").title(), "Cardholder check"),
        ]
    )
    indicators = item.get("indicators") or []
    items = "".join(f"<li>{esc(text)}</li>" for text in indicators)
    st.markdown(
        f'<div class="fs-panel"><strong>Why the model scored it this way</strong><ul class="fs-list">{items}</ul></div>',
        unsafe_allow_html=True,
    )
    if reveal_truth and item.get("ground_truth"):
        st.caption(f"Simulator label (demo only, never shown to the model): {item['ground_truth']}")


def notifications_panel(actor: dict, limit: int = 5) -> None:
    items = list_notifications(actor, limit=limit)
    unread = sum(1 for item in items if not item["is_read"])
    head = f"Notifications · {unread} unread" if unread else "Notifications"
    st.markdown(f"#### {esc(head)}", unsafe_allow_html=True)
    if not items:
        empty("No notifications", "Alerts about verifications, complaints, and cases appear here.")
        return
    for item in items:
        tone = "" if item["is_read"] else " unread"
        st.markdown(
            f'<div class="fs-note fs-notif{tone}"><strong>{esc(item["title"])}</strong>'
            f' <span class="fs-muted">{esc(item["when"])}</span><div>{esc(item["body"])}</div></div>',
            unsafe_allow_html=True,
        )
    if unread and st.button("Mark all as read", key=f"read-all-{actor['id']}"):
        mark_all_read(actor)
        st.rerun()



def set_flash(kind: str, message: str) -> None:
    """Queue a one-time message that survives a st.rerun()."""
    st.session_state["flash"] = (kind, message)


def show_flash() -> None:
    flash = st.session_state.pop("flash", None)
    if not flash:
        return
    kind, message = flash
    {"success": st.success, "warning": st.warning, "error": st.error}.get(kind, st.info)(message)
