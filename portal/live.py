"""Periodic engine tick and a self-updating transaction feed."""

from __future__ import annotations

from datetime import timedelta

import streamlit as st

from components.cards import badge, empty, esc, show_transactions
from core.authentication import get_actor
from core.transaction_engine import list_transactions, simulation_status, simulation_tick
from core.utils import inr
from core.verification_engine import process_timeouts, verification_signature


@st.fragment(run_every=timedelta(seconds=2))
def background_engine() -> None:
    try:
        process_timeouts()
        simulation_tick()
    except Exception:
        return


@st.fragment(run_every=timedelta(seconds=3))
def watch_verifications(user_id: int) -> None:
    process_timeouts()
    signature = verification_signature(user_id)
    key = f"ver-sig-{user_id}"
    previous = st.session_state.get(key)
    st.session_state[key] = signature
    if previous is not None and previous != signature:
        st.rerun()


@st.fragment(run_every=timedelta(seconds=3))
def live_feed(user_id: int, limit: int = 8) -> None:
    process_timeouts()
    simulation_tick()
    actor = get_actor(user_id)
    if actor is None:
        return
    state = simulation_status()
    if state["running"] and not state["paused"]:
        st.markdown(
            f'<div class="fs-note"><span class="fs-live">Simulator running</span> · every {state["interval_seconds"]}s</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown('<div class="fs-note">Simulator is stopped. The feed still refreshes.</div>', unsafe_allow_html=True)
    rows = list_transactions(actor, limit=limit)
    if not rows:
        empty("Quiet feed", "Start the simulator from the admin portal, or record a purchase.")
        return
    top = rows[0]
    st.markdown(
        f'<div class="fs-panel"><strong>{esc(top["merchant_name"])}</strong> · {esc(inr(top["amount"]))}'
        f'<div>{badge(top["risk_category"])} {badge(top["payment_status"])}</div></div>',
        unsafe_allow_html=True,
    )
    show_transactions(rows[:limit], reveal_truth=actor["role"] != "customer")
