# AI FraudShield — Implementation Notes

This document records how the unified app is built, what was verified, and what remains open. The user-facing description is in `README.md`.

## 1. Scope

- One app with six pages: Dashboard, Analyze Transaction, Bulk CSV Analysis, Transaction History, Model Performance, Settings.
- Removed from the primary experience: customer, bank-staff, and admin portals; role dashboards; verification, complaint, and banking-approval workflows; the seeded demo accounts; the sign-in screen.
- Kept and reused: SQLite and SQLAlchemy persistence, the ML pipeline, evaluation code, and Plotly charts.

## 2. Architecture

| Layer | Modules | Responsibility |
| --- | --- | --- |
| Entry | `app.py` | Page config, logging, database init, navigation, page-level error guard |
| Views | `views/*.py` | One render function per page; no business rules |
| Components | `components/` | Tokens (`tokens.py`), theme state, CSS (`styles.py`), HTML cards and tables (`cards.py`), charts, sidebar |
| Core | `core/` | `validation.py` (one rule set for form and CSV), `analysis.py` (features → score → save), `csv_import.py`, `history.py`, `dashboard.py`, `performance.py`, `settings.py`, `utils.py`, `logs.py` |
| ML | `ml/` | `preprocessing.py` (feature contract), `train.py`, `predict.py`, `evaluate.py`, `synthetic.py` |
| Data | `database/` | `models.py` (`transaction_analyses`, `app_settings`), `connection.py` (engine, WAL, foreign keys, additive init) |

Single pipeline: `validate_transaction` → `analyze_batch` → `build_features` → `score_rows` → save. The form calls it with one row; the CSV calls it with every valid row.

## 3. Decisions

- **Verdict cutoff 0.50** matches the metric cutoff in the training report. Risk bands are LOW < 0.50, MEDIUM 0.50–0.70, HIGH ≥ 0.70, defined once in `config.py`.
- **Model artifact is tracked.** `models/behavior_model.joblib` is explicitly un-ignored so a fresh clone runs the real model without retraining. Raw data and the database stay ignored.
- **No silent fallback.** A missing or incompatible model raises `ModelUnavailableError`; the UI reports it and nothing is saved.
- **Duplicates.** Identical submissions within 60 seconds and repeated transaction IDs return the existing record and create nothing.
- **Honest rate label.** The dashboard reports "potential-fraud flag rate" with its denominator, not a detection rate, because outcomes are not stored.
- **Themes.** Dark is the default. Colours come from tokens; both themes use the same CSS, with charts taking their colours from the active theme.
- **Tables** are rendered as escaped HTML, which keeps both themes readable (Streamlit's data grid follows the base theme only).
- **Dependencies.** Removed `Faker`, which no longer has a use.

## 4. Data and migration

- New table `transaction_analyses` stores raw inputs, derived features (JSON), score, category, verdict, indicators, algorithm, and model version.
- `app_settings` holds the theme preference.
- Legacy tables from the earlier prototype are no longer declared. Nothing drops them, so existing rows stay in the file.

## 5. Verification

| Check | Method | Status |
| --- | --- | --- |
| Model metrics reproducible | `ml.train` run twice gives identical confusion matrix and PR-AUC; report consistency test | Passed (automated) |
| Feature contract and derivations | `tests/test_ml.py` | Passed |
| Thresholds and verdict wording | `tests/test_ml.py`, `tests/test_ui.py` | Passed |
| Validation messages, no record on invalid input | `tests/test_services.py`, `tests/test_ui.py` | Passed |
| Save, duplicates, restart survival | `tests/test_services.py` | Passed |
| Dashboard matches database | `tests/test_services.py`, `tests/test_ui.py` | Passed |
| History filters, sort, pagination | `tests/test_services.py` | Passed |
| CSV: format check, preview, skip invalid rows, same pipeline, export safety | `tests/test_services.py` | Passed |
| Model missing or corrupt | `tests/test_ml.py`, `tests/test_ui.py` | Passed |
| Example buttons work | `tests/test_ui.py` (regression for a time-input type error found in browser testing) | Passed |
| Browser walkthrough, dark and light, all six pages | Headless Chromium, screenshots inspected | Done; see the report |

Run `pytest -q` for the current totals.

## 6. Open items

- Real-world accuracy has not been measured; no labelled real transactions are used.
- The optional Kaggle benchmark has not been run; the dataset is not in the repository.
- No authentication: the app is designed for a single local user.
- Mobile layouts are not a target; laptop and desktop widths were checked.
