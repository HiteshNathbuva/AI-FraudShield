"""Bulk CSV parsing. Checks the format, validates each row, and never raises for bad data.

Each valid row goes through the same `validate_transaction` and `analyze_batch` path as
the single-transaction form. Invalid rows are reported and skipped.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

from config import CSV_MAX_BYTES, CSV_MAX_ROWS
from core.utils import ist_now
from core.validation import TransactionInput, Validation, validate_transaction
from ml.preprocessing import CHANNELS, MERCHANT_CATEGORIES

TEMPLATE_COLUMNS = [
    "transaction_id",
    "transaction_time",
    "amount",
    "customer_avg_amount",
    "usual_hour_start",
    "usual_hour_end",
    "merchant_category",
    "transaction_city",
    "home_city",
    "channel",
    "usual_channel",
    "recent_count",
]
OPTIONAL_COLUMNS = {"transaction_id"}
REQUIRED_COLUMNS = [c for c in TEMPLATE_COLUMNS if c not in OPTIONAL_COLUMNS]

COLUMN_HELP = {
    "transaction_id": "Optional. Your own ID; a repeated ID returns the earlier record.",
    "transaction_time": "Date and time in IST, e.g. 2026-11-28 14:30.",
    "amount": "Transaction amount in INR, 1 to 1,000,000.",
    "customer_avg_amount": "Customer's typical purchase in INR (baseline for amount-to-average ratio).",
    "usual_hour_start": "Customer's usual activity start hour, 0–23.",
    "usual_hour_end": "Customer's usual activity end hour, 0–23 (must be after start).",
    "merchant_category": "One of: " + ", ".join(MERCHANT_CATEGORIES) + ".",
    "transaction_city": "City where the transaction happened.",
    "home_city": "Customer's home city.",
    "channel": "One of: " + ", ".join(CHANNELS) + ".",
    "usual_channel": "Customer's usual channel, one of the channel values above.",
    "recent_count": "Purchases by this customer in the previous 30 minutes, 0–100.",
}


@dataclass
class RowCheck:
    line: int  # file line number; the header is line 1
    raw: dict
    validation: Validation
    blank: bool = False

    @property
    def ok(self) -> bool:
        return self.validation.ok and not self.blank

    @property
    def value(self) -> TransactionInput | None:
        return self.validation.value

    @property
    def problems(self) -> list[str]:
        return self.validation.errors


@dataclass
class CsvReport:
    fatal: str | None = None
    columns_found: list[str] = field(default_factory=list)
    missing_columns: list[str] = field(default_factory=list)
    ignored_columns: list[str] = field(default_factory=list)
    rows: list[RowCheck] = field(default_factory=list)

    @property
    def format_ok(self) -> bool:
        return self.fatal is None and not self.missing_columns

    @property
    def valid_rows(self) -> list[RowCheck]:
        return [row for row in self.rows if row.ok]

    @property
    def invalid_rows(self) -> list[RowCheck]:
        return [row for row in self.rows if not row.ok and not row.blank]


def _normal_header(name: str) -> str:
    return str(name or "").strip().lower().replace(" ", "_").replace("-", "_")


def inspect_csv(data: bytes, now=None) -> CsvReport:
    """Parse and validate an uploaded CSV. Nothing is written to the database here."""
    now = now or ist_now()
    if not data:
        return CsvReport(fatal="The file is empty.")
    if len(data) > CSV_MAX_BYTES:
        return CsvReport(fatal=f"The file is larger than {CSV_MAX_BYTES // (1024 * 1024)} MB. Split it into smaller files.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return CsvReport(fatal="The file must be UTF-8 encoded CSV. Re-save it from your spreadsheet as 'CSV UTF-8'.")

    reader = csv.reader(io.StringIO(text))
    try:
        header_raw = next(reader)
    except StopIteration:
        return CsvReport(fatal="The file has no header row.")
    except csv.Error:
        return CsvReport(fatal="The file could not be read as CSV. Check for unmatched quotes.")

    header = [_normal_header(h) for h in header_raw]
    report = CsvReport(columns_found=header)
    if len(set(header)) != len(header):
        report.fatal = "The header contains duplicate column names."
        return report
    report.missing_columns = [c for c in REQUIRED_COLUMNS if c not in header]
    report.ignored_columns = [c for c in header if c not in TEMPLATE_COLUMNS and c]
    if report.missing_columns:
        return report

    line = 1
    body = []
    try:
        for row in reader:
            line = reader.line_num
            body.append((line, row))
    except csv.Error as exc:
        report.fatal = f"The file could not be read after line {line}: {exc}"
        return report
    if len(body) > CSV_MAX_ROWS:
        report.fatal = f"The file has {len(body):,} rows. The limit is {CSV_MAX_ROWS:,} rows per upload."
        return report

    for line_no, cells in body:
        raw = {}
        for index, name in enumerate(header):
            if name in TEMPLATE_COLUMNS:
                raw[name] = cells[index].strip() if index < len(cells) else ""
        if all(not str(v).strip() for v in raw.values()):
            report.rows.append(RowCheck(line=line_no, raw=raw, validation=Validation(None, []), blank=True))
            continue
        report.rows.append(RowCheck(line=line_no, raw=raw, validation=validate_transaction(raw, now=now)))
    return report


def template_csv() -> bytes:
    """Template built from the real schema, with two example rows that pass validation."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(TEMPLATE_COLUMNS)
    writer.writerow(["TXN-1001", "2026-11-28 13:15", "850", "900", "9", "21", "Groceries", "Pune", "Pune", "Mobile App", "Mobile App", "0"])
    writer.writerow(["TXN-1002", "2026-11-28 03:40", "95000", "1200", "9", "21", "Electronics", "Mumbai", "Pune", "Web", "Mobile App", "5"])
    return buffer.getvalue().encode("utf-8")


def predictions_csv(rows: list[tuple[int | str, dict]]) -> bytes:
    """Export predictions. Text fields starting with spreadsheet formula characters are neutralised."""
    columns = [
        "file_line", "reference", "transaction_id", "status", "verdict", "risk_category", "probability",
        "amount_inr", "transaction_time_ist", "merchant_category", "transaction_city", "channel", "model_version",
    ]
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    for line, result in rows:
        writer.writerow([
            _safe(line), _safe(result["reference"]), _safe(result["external_id"]), _safe(result["status"]),
            _safe(result["verdict"]), _safe(result["risk_category"]), f"{result['probability']:.4f}",
            f"{result['amount']:.2f}", result["transaction_at"].strftime("%Y-%m-%d %H:%M"),
            _safe(result["merchant_category"]), _safe(result["transaction_city"]), _safe(result["channel"]),
            _safe(result["model_version"]),
        ])
    return buffer.getvalue().encode("utf-8")


def _safe(value) -> str:
    text = "" if value is None else str(value)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text
