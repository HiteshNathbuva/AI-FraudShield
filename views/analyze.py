"""Analyze Transaction: the single-transaction flow (enter, validate, score, save, explain)."""

from __future__ import annotations

import logging
from datetime import datetime, time, timedelta

import streamlit as st

from components import cards
from core.analysis import AnalysisError, analyze_transaction
from core.utils import format_ist_naive, ist_now
from core.validation import validate_transaction
from ml.predict import ModelUnavailableError
from ml.preprocessing import CHANNELS, MERCHANT_CATEGORIES

_LOG = logging.getLogger("fraudshield.analyze")
HOURS = list(range(24))
RESULT_KEY = "last_analysis"

EXAMPLES = {
    "legit": {
        "label": "Load a typical example",
        "help": "A routine grocery purchase close to the customer's usual spend.",
        "values": {
            "f_amount": 850.0, "f_avg": 900.0, "f_hour_start": 9, "f_hour_end": 21, "f_time": "day_before",
            "f_time_clock": time(13, 15), "f_merchant": "Groceries", "f_txn_city": "Pune", "f_home_city": "Pune",
            "f_channel": "Mobile App", "f_usual_channel": "Mobile App", "f_recent": 0, "f_txn_id": "",
        },
    },
    "risk": {
        "label": "Load a high-risk example",
        "help": "A large electronics purchase at 3:40 AM in another city, on a new channel, after several recent purchases.",
        "values": {
            "f_amount": 95000.0, "f_avg": 1200.0, "f_hour_start": 9, "f_hour_end": 21, "f_time": "day_before",
            "f_time_clock": time(3, 40), "f_merchant": "Electronics", "f_txn_city": "Mumbai", "f_home_city": "Pune",
            "f_channel": "Web", "f_usual_channel": "Mobile App", "f_recent": 5, "f_txn_id": "",
        },
    },
}


def _load_example(key: str) -> None:
    values = EXAMPLES[key]["values"]
    yesterday = (ist_now() - timedelta(days=1)).date()
    for name, value in values.items():
        st.session_state[name] = yesterday if value == "day_before" else value
    st.session_state["f_date"] = yesterday
    st.session_state.pop(RESULT_KEY, None)


def _init_state() -> None:
    defaults = {
        "f_amount": None, "f_avg": None, "f_hour_start": 9, "f_hour_end": 21,
        "f_merchant": MERCHANT_CATEGORIES[0], "f_txn_city": "", "f_home_city": "",
        "f_channel": CHANNELS[0], "f_usual_channel": CHANNELS[0], "f_recent": 0, "f_txn_id": "",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)
    st.session_state.setdefault("f_date", ist_now().date())
    st.session_state.setdefault("f_time_clock", ist_now().time().replace(second=0, microsecond=0))


def render() -> None:
    cards.page_header("Analyze a transaction", "Enter the transaction and the customer's usual pattern. Every field is a model input.")
    _init_state()

    c1, c2, _ = st.columns([1, 1, 2])
    c1.button(EXAMPLES["legit"]["label"], on_click=_load_example, args=("legit",), help=EXAMPLES["legit"]["help"], width="stretch")
    c2.button(EXAMPLES["risk"]["label"], on_click=_load_example, args=("risk",), help=EXAMPLES["risk"]["help"], width="stretch")

    with st.form("analyze_form", border=True):
        st.markdown("##### Transaction")
        a, b, c = st.columns(3)
        amount = a.number_input(
            "Transaction amount (INR)", key="f_amount", step=100.0, format="%.2f", placeholder="e.g. 850",
            help="Amount charged, in rupees. Valid range 1 to 1,000,000.",
        )
        tdate = b.date_input("Transaction date (IST)", key="f_date", max_value=ist_now().date() + timedelta(days=1),
                             help="Date of the transaction in Indian Standard Time.")
        ttime = c.time_input("Transaction time (IST)", key="f_time_clock", step=timedelta(minutes=1),
                             help="Time of day in IST. Used to check whether the hour is unusual for the customer.")
        d, e, f = st.columns(3)
        merchant = d.selectbox("Merchant category", MERCHANT_CATEGORIES, key="f_merchant",
                               help="Type of merchant. This is a model input (merchant_code).")
        channel = e.selectbox("Channel used", CHANNELS, key="f_channel", help="How this payment was made.")
        txn_city = f.text_input("Transaction city", key="f_txn_city", placeholder="e.g. Pune", max_chars=80,
                                help="City where the transaction happened. Compared with the home city.")

        st.markdown("##### Customer profile")
        g, h, i = st.columns(3)
        avg = g.number_input(
            "Customer's typical purchase (INR)", key="f_avg", step=100.0, format="%.2f", placeholder="e.g. 900",
            help="The customer's usual purchase size. The model uses amount ÷ this value (amount_to_avg).",
        )
        home_city = h.text_input("Customer's home city", key="f_home_city", placeholder="e.g. Pune", max_chars=80,
                                 help="Where the customer usually transacts. Different from the transaction city = unfamiliar location.")
        usual_channel = i.selectbox("Customer's usual channel", CHANNELS, key="f_usual_channel",
                                    help="The channel the customer normally uses. Different from the channel used = new device.")
        j, k, l = st.columns(3)
        start = j.selectbox("Usual activity starts (hour)", HOURS, key="f_hour_start", format_func=lambda h: f"{h:02d}:00",
                            help="Start of the customer's usual active hours (IST).")
        end = k.selectbox("Usual activity ends (hour)", HOURS, key="f_hour_end", format_func=lambda h: f"{h:02d}:59",
                          help="End of the customer's usual active hours. Must be later than the start. Transactions outside this window are flagged as unusual hour.")
        recent = l.number_input("Purchases in the previous 30 minutes", key="f_recent", step=1, format="%d",
                                help="Count of this customer's recent purchases. Valid range 0 to 100.")
        txn_id = st.text_input("Your transaction ID (optional)", key="f_txn_id", max_chars=64,
                               placeholder="e.g. TXN-2026-0001",
                               help="Optional. Re-using an ID returns the earlier record and creates nothing new.")
        submitted = st.form_submit_button("Analyze transaction", type="primary")

    if submitted:
        _handle_submit({
            "transaction_id": txn_id,
            "transaction_time": _combine(tdate, ttime),
            "amount": amount,
            "customer_avg_amount": avg,
            "usual_hour_start": start,
            "usual_hour_end": end,
            "merchant_category": merchant,
            "transaction_city": txn_city,
            "home_city": home_city,
            "channel": channel,
            "usual_channel": usual_channel,
            "recent_count": recent,
        })

    result = st.session_state.get(RESULT_KEY)
    if result:
        _show_result(result)


def _combine(day, clock):
    if day is None or clock is None:
        return None
    return datetime.combine(day, clock)


def _handle_submit(raw: dict) -> None:
    st.session_state.pop(RESULT_KEY, None)
    if raw["transaction_time"] is None:
        st.error("Transaction date and time are required.")
        return
    verdict = validate_transaction(raw)
    if not verdict.ok:
        st.error("Please correct the following before analysing. No record was saved.")
        for message in verdict.errors:
            st.markdown(f"- {message}")
        return
    for warning in verdict.warnings:
        st.warning(warning)
    try:
        with st.spinner("Scoring with the trained model…"):
            result = analyze_transaction(verdict.value)
    except ModelUnavailableError as exc:
        st.error(f"Analysis is unavailable: {exc}")
        return
    except AnalysisError as exc:
        st.error(str(exc))
        return
    except Exception:  # noqa: BLE001
        _LOG.exception("Single transaction analysis failed")
        st.error("The transaction could not be analysed. Details were written to logs/fraudshield.log. No record was saved.")
        return
    st.session_state[RESULT_KEY] = result


def _show_result(result: dict) -> None:
    st.markdown("---")
    st.markdown("### Risk result")
    if result["status"] == "duplicate_id":
        st.info(f"This transaction ID was already analysed. Showing the saved result {result['reference']}. No new record was created.")
    elif result["status"] == "duplicate_recent":
        st.info(f"An identical transaction was analysed a moment ago. Showing saved result {result['reference']}. No new record was created.")
    else:
        st.success(f"Saved as {result['reference']}.")

    cards.verdict_banner(result["verdict"], result["probability"], result["risk_category"])
    cards.kpi_grid([
        ("Risk score", f"{result['probability'] * 100:.1f}%", "Model probability of potential fraud"),
        ("Risk category", result["risk_category"], "LOW <50% · MEDIUM 50–69% · HIGH ≥70%"),
        ("Amount", f"₹{result['amount']:,.2f}", result["merchant_category"]),
        ("Reference", result["reference"], result["external_id"] and f"Your ID: {result['external_id']}" or "Saved to history"),
    ])
    st.caption(
        f"Transaction time {format_ist_naive(result['transaction_at'])} · Analysed {format_ist_naive(result['created_at'])} · "
        f"Model {result['model_algorithm']}"
    )

    st.markdown("##### Explanation")
    for line in result["indicators"]:
        st.markdown(f"- {line}")
    with st.expander("Model inputs used for this prediction"):
        rows = [
            ["amount", f"{result['features']['amount']:.2f}", "Transaction amount (INR)"],
            ["hour", str(int(result["features"]["hour"])), "Hour of transaction (IST)"],
            ["amount_to_avg", f"{result['features']['amount_to_avg']:.4f}", "Amount ÷ customer's typical purchase"],
            ["unusual_hour", str(int(result["features"]["unusual_hour"])), "1 if outside usual hours"],
            ["unfamiliar_location", str(int(result["features"]["unfamiliar_location"])), "1 if city differs from home city"],
            ["new_device", str(int(result["features"]["new_device"])), "1 if channel differs from usual channel"],
            ["recent_count", str(int(result["features"]["recent_count"])), "Purchases in previous 30 minutes"],
            ["merchant_code", str(int(result["features"]["merchant_code"])), f"Index of '{result['merchant_category']}'"],
        ]
        cards.show_table(["Model feature", "Value", "Meaning"], rows, compact=True, wrap=(2,))
    cards.disclaimer()
    st.caption("Find this record later under Transaction History.")
