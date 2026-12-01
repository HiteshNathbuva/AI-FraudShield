"""Platform admin portal: overview, live monitoring, model report, settings, and activity."""

from __future__ import annotations

import streamlit as st

from components.cards import empty, esc, kpis, page_title, set_flash, show_flash
from components.charts import bar_chart, confusion, importance_chart, line_chart
from core.activity import list_activity
from core.analytics import admin_home, model_page
from core.settings import save_runtime_settings
from core.transaction_engine import set_simulation, simulation_status
from portal.live import live_feed


def render(actor: dict, page: str) -> None:
    show_flash()
    pages = {
        "Overview": _overview,
        "Live monitoring": _live,
        "Model": _model,
        "Settings": _settings,
        "Activity": _activity,
    }
    pages.get(page, _overview)(actor)


def _overview(actor: dict) -> None:
    data = admin_home(actor)
    theme = st.session_state.get("theme", "dark")
    page_title("Platform overview", "Across all linked banks. Figures are simulated.")
    kpis(
        [
            ("Banks", str(data["banks"]), "Simulated partners"),
            ("Customers", str(data["customers"]), "Linked accounts"),
            ("Transactions", str(data["transactions"]), "Scored on arrival"),
            ("Model flagged", str(data["suspicious"]), "Medium or high risk"),
            ("Unresponsive cases", str(data["unresponsive"]), "Needs bank review"),
            ("Complaints", str(data["complaints"]), "All banks"),
        ]
    )
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(bar_chart(data["risk"], "risk", "count", theme, "Risk distribution"), width="stretch")
    with c2:
        st.plotly_chart(line_chart(data["daily"], theme, "Daily activity"), width="stretch")
    c3, c4 = st.columns(2)
    with c3:
        st.plotly_chart(bar_chart(data["by_bank"], "bank", "complaints", theme, "Complaints by bank"), width="stretch")
    with c4:
        st.plotly_chart(
            bar_chart(data["verification"], "status", "count", theme, "Verification outcomes"), width="stretch"
        )


def _live(actor: dict) -> None:
    page_title("Live monitoring", "Start the purchase simulator and watch scored transactions arrive in real time.")
    state = simulation_status()
    running = state["running"] and not state["paused"]
    label = "Running" if running else ("Paused" if state["running"] else "Stopped")
    st.markdown(
        f'<div class="fs-panel"><strong>Simulator: {esc(label)}</strong>'
        f'<div class="fs-muted">Every {state["interval_seconds"]}s · batch of {state["batch_size"]} · '
        f'last tick {esc(state["last_tick"] or "never")}</div></div>',
        unsafe_allow_html=True,
    )
    with st.form("simulator-form"):
        c1, c2 = st.columns(2)
        with c1:
            interval = st.slider("Seconds between batches", 2, 30, state["interval_seconds"])
        with c2:
            batch = st.select_slider("Purchases per batch", options=[1, 2, 3], value=state["batch_size"])
        b1, b2, b3, b4 = st.columns(4)
        start = b1.form_submit_button("Start", type="primary", width="stretch")
        pause = b2.form_submit_button("Pause", width="stretch")
        resume = b3.form_submit_button("Resume", width="stretch")
        stop = b4.form_submit_button("Stop", width="stretch")
    if start or resume:
        _apply(actor, running=True, paused=False, interval=interval, batch=batch, message="Simulator started.")
    elif pause:
        _apply(actor, running=True, paused=True, interval=interval, batch=batch, message="Simulator paused.")
    elif stop:
        _apply(actor, running=False, paused=False, interval=interval, batch=batch, message="Simulator stopped.")
    st.markdown("#### Latest purchases")
    live_feed(actor["id"], limit=12)


def _apply(actor: dict, *, running: bool, paused: bool, interval: int, batch: int, message: str) -> None:
    try:
        set_simulation(actor, running=running, paused=paused, interval_seconds=interval, batch_size=batch)
    except ValueError as exc:
        st.error(str(exc))
        return
    set_flash("success", message)
    st.rerun()


def _model(actor: dict) -> None:
    report = model_page(actor)
    page_title("Fraud model", "Behavioral model that scores each purchase. Metrics come from a held-out test split.")
    if not report.get("algorithm"):
        empty("Model not trained", "Run `python -m ml.train` to train the model and generate its metrics.")
        return
    kpis(
        [
            ("Precision", f"{report['precision']:.1%}", "Flagged that were fraud"),
            ("Recall", f"{report['recall']:.1%}", "Fraud that was flagged"),
            ("F1 score", f"{report['f1']:.1%}", "Balance of the two"),
            ("PR-AUC", f"{report['pr_auc']:.3f}", "Ranking quality on rare fraud"),
            ("ROC-AUC", f"{report.get('roc_auc', 0):.3f}", "Separation of classes"),
        ]
    )
    theme = st.session_state.get("theme", "dark")
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(confusion(report["confusion_matrix"], theme), width="stretch")
    with c2:
        st.plotly_chart(importance_chart(report.get("feature_importance", []), theme, "Feature importance"), width="stretch")
    st.markdown(
        f'<div class="fs-panel"><strong>Training details</strong><ul class="fs-list">'
        f"<li>Algorithm: {esc(report['algorithm'])}</li>"
        f"<li>Trained at: {esc(report['trained_at'])}</li>"
        f"<li>Training rows: {report['n_train']:,} · Held-out rows: {report['n_test']:,} "
        f"({report['test_positives']} fraud)</li>"
        f"<li>Decision cutoff: {report['cutoff']:.2f} · Risk bands are set in Settings.</li>"
        f"<li>Features: {esc(', '.join(report['features']))}</li></ul></div>",
        unsafe_allow_html=True,
    )
    kaggle = report.get("kaggle", {})
    if kaggle.get("available"):
        st.markdown(
            f'<div class="fs-panel"><strong>Public benchmark (separate model)</strong>'
            f'<div class="fs-muted">{esc(kaggle.get("note", ""))} · PR-AUC {kaggle["pr_auc"]:.3f} · '
            f'Recall {kaggle["recall"]:.1%}</div></div>',
            unsafe_allow_html=True,
        )
    else:
        st.info(f"Public benchmark not run: {kaggle.get('reason', 'not configured')}")
    st.caption(report.get("disclaimer", ""))


def _settings(actor: dict) -> None:
    data = admin_home(actor)
    current = data["settings"]
    page_title("Settings", "Verification timing and risk bands. Changes apply to new transactions.")
    with st.form("settings-form"):
        c1, c2 = st.columns(2)
        with c1:
            reminder = st.number_input("Reminder after (seconds)", 10, 3600, int(current["reminder_seconds"]), step=10)
            medium = st.number_input("Medium risk from", 0.05, 0.95, float(current["risk_medium"]), step=0.05, format="%.2f")
        with c2:
            timeout = st.number_input("Escalate after (seconds)", 11, 86400, int(current["timeout_seconds"]), step=10)
            high = st.number_input("High risk from", 0.05, 0.95, float(current["risk_high"]), step=0.05, format="%.2f")
        if st.form_submit_button("Save settings", type="primary"):
            try:
                save_runtime_settings(
                    actor,
                    {
                        "reminder_seconds": reminder,
                        "timeout_seconds": timeout,
                        "risk_medium": medium,
                        "risk_high": high,
                    },
                )
            except ValueError as exc:
                st.error(str(exc))
            else:
                set_flash("success", "Settings saved.")
                st.rerun()
    st.caption("Medium must be below high. Reminder must be shorter than the escalation timeout.")


def _activity(actor: dict) -> None:
    page_title("Activity", "Append-only log of sign-ins, verifications, complaints, and case updates.")
    rows = list_activity(actor, limit=200)
    if not rows:
        empty("No activity yet", "Actions taken in the platform are logged here.")
        return
    st.dataframe(rows, width="stretch", hide_index=True)
