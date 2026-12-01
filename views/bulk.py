"""Bulk CSV Analysis: upload, check the format, preview, analyse with the same pipeline, export."""

from __future__ import annotations

import hashlib
import logging

import streamlit as st

from components import cards
from config import CSV_MAX_ROWS
from core.analysis import AnalysisError, analyze_batch
from core.csv_import import (
    COLUMN_HELP,
    REQUIRED_COLUMNS,
    TEMPLATE_COLUMNS,
    inspect_csv,
    predictions_csv,
    template_csv,
)
from core.utils import inr
from ml.predict import ModelUnavailableError

_LOG = logging.getLogger("fraudshield.bulk")
RESULT_KEY = "bulk_result"


def render() -> None:
    cards.page_header("Bulk CSV analysis", "Upload many transactions at once. Each valid row goes through the same model and is saved to history.")

    with st.expander("Required columns and format", expanded=False):
        rows = [
            [name, "Required" if name in REQUIRED_COLUMNS else "Optional", COLUMN_HELP[name]]
            for name in TEMPLATE_COLUMNS
        ]
        cards.show_table(["Column", "Status", "What to enter"], rows, compact=True, wrap=(2,))
        st.caption(f"UTF-8 CSV, header row required, up to {CSV_MAX_ROWS:,} rows and 5 MB per upload. Extra columns are ignored.")
    st.download_button("Download CSV template", template_csv(), file_name="fraudshield_template.csv", mime="text/csv",
                       help="Header plus two example rows using the real column names.")

    uploaded = st.file_uploader("Upload a transactions CSV", type=["csv"], key="bulk_file",
                                help="Nothing is saved until you press Analyse.")
    if uploaded is None:
        st.session_state.pop(RESULT_KEY, None)
        cards.empty_state("No file selected", "Download the template, fill in your transactions, and upload the file here.")
        return

    data = uploaded.getvalue()
    signature = hashlib.sha256(data).hexdigest()
    report = inspect_csv(data)

    if report.fatal:
        st.error(report.fatal)
        return
    if report.missing_columns:
        st.error("The file is missing required columns: " + ", ".join(f"`{c}`" for c in report.missing_columns) + ". Nothing was processed.")
        st.caption("Columns found: " + (", ".join(f"`{c}`" for c in report.columns_found) or "none"))
        return
    if report.ignored_columns:
        st.info("Ignored columns (not used by the model): " + ", ".join(report.ignored_columns))

    valid = report.valid_rows
    invalid = report.invalid_rows
    blank = [r for r in report.rows if r.blank]
    cards.kpi_grid([
        ("Rows read", f"{len(report.rows):,}", f"{uploaded.name}"),
        ("Valid rows", f"{len(valid):,}", "Ready to analyse"),
        ("Skipped rows", f"{len(invalid):,}", "Invalid; not analysed or saved"),
        ("Blank rows", f"{len(blank):,}", "Ignored"),
    ])

    st.markdown("#### Preview")
    st.caption("First 10 data rows. Line numbers match your spreadsheet (line 1 is the header).")
    preview = []
    for row in report.rows[:10]:
        if row.blank:
            preview.append([str(row.line), "Blank", "", "", "Ignored: empty row"])
            continue
        raw = row.raw
        status = "Valid" if row.ok else "Skipped"
        preview.append([
            str(row.line), status, raw.get("amount", ""), raw.get("transaction_time", ""),
            raw.get("merchant_category", ""), "; ".join(row.problems) if row.problems else "OK",
        ])
    cards.show_table(["Line", "Status", "Amount", "Time (IST)", "Merchant", "Check"], preview, compact=True, wrap=(5,))

    if invalid:
        with st.expander(f"Skipped rows ({len(invalid)})", expanded=len(invalid) <= 20):
            rows = [[str(r.line), "; ".join(r.problems)] for r in invalid[:500]]
            cards.show_table(["Line", "Why it was skipped"], rows, compact=True, wrap=(1,))
            if len(invalid) > 500:
                st.caption(f"Showing the first 500 of {len(invalid):,} skipped rows.")

    if not valid:
        st.warning("No valid rows to analyse. Correct the skipped rows and upload again.")
        return

    if st.button(f"Analyse {len(valid):,} valid row(s)", type="primary", key="bulk_run"):
        _run(valid, uploaded.name, signature)

    result = st.session_state.get(RESULT_KEY)
    if result and result["signature"] == signature:
        _show_result(result)


def _run(valid, filename: str, signature: str) -> None:
    st.session_state.pop(RESULT_KEY, None)
    inputs = [row.value for row in valid]
    try:
        with st.spinner(f"Scoring {len(inputs):,} transactions…"):
            results = analyze_batch(inputs, source="csv", source_file=filename)
    except ModelUnavailableError as exc:
        st.error(f"Analysis is unavailable: {exc}")
        return
    except AnalysisError as exc:
        st.error(str(exc))
        return
    except Exception:  # noqa: BLE001
        _LOG.exception("Bulk analysis failed for %s", filename)
        st.error("The file could not be analysed. Details were written to logs/fraudshield.log.")
        return
    paired = [(row.line, result) for row, result in zip(valid, results)]
    st.session_state[RESULT_KEY] = {"signature": signature, "filename": filename, "rows": paired}


def _show_result(result: dict) -> None:
    paired = result["rows"]
    st.markdown("---")
    st.markdown("### Results")
    total = len(paired)
    fraud = sum(1 for _, r in paired if r["verdict"] == "POTENTIAL_FRAUD")
    legit = total - fraud
    saved = sum(1 for _, r in paired if r["status"] == "saved")
    reused = total - saved
    amount_flagged = sum(r["amount"] for _, r in paired if r["verdict"] == "POTENTIAL_FRAUD")
    cards.kpi_grid([
        ("Analysed", f"{total:,}", f"{saved:,} new · {reused:,} already saved"),
        ("Legitimate", f"{legit:,}", f"{legit / total * 100:.1f}%" if total else ""),
        ("Potential fraud", f"{fraud:,}", f"{fraud / total * 100:.1f}% of analysed" if total else ""),
        ("Amount flagged", inr(amount_flagged), "Sum of potential-fraud rows"),
    ])
    st.caption("Each row is a model prediction for review, not a confirmed fraud finding. Further verification may be required.")

    rows = []
    for line, r in paired:
        verdict = "Potential fraud" if r["verdict"] == "POTENTIAL_FRAUD" else "Legitimate"
        status = {"saved": "Saved", "duplicate_id": "Existing ID", "duplicate_recent": "Duplicate reused"}.get(r["status"], r["status"])
        rows.append([str(line), r["reference"], verdict, f"{r['probability'] * 100:.1f}%", r["risk_category"], inr(r["amount"]), status])
    cards.show_table(["Line", "Reference", "Result", "Score", "Risk", "Amount", "Status"], rows, numeric=(3, 5), compact=True)

    st.download_button(
        "Download predictions CSV",
        predictions_csv(paired),
        file_name="fraudshield_predictions.csv",
        mime="text/csv",
        key="bulk_download",
        help="One row per analysed transaction, with the reference, result, and score.",
    )
