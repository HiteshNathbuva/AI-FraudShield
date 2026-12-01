# AI FraudShield

Machine-learning credit-card fraud detection, cardholder verification, and multi-bank complaint handling, built as a Streamlit simulation.

> **Educational simulation only.** AI FraudShield does not connect to real banks, move money, or send real payment alerts. A model score is a risk signal, not proof of fraud.

## What it does

1. **Scores every purchase.** A behavioral model (XGBoost, with a HistGradientBoosting fallback) reads eight features about a purchase and the customer's own profile and returns a fraud probability.
2. **Sorts it into a risk band.** `LOW` completes, `MEDIUM` and `HIGH` pause the payment for verification. Bands are set in Settings.
3. **Asks the cardholder.** The customer confirms or denies the purchase. One reminder is sent after two minutes. Silence after five minutes escalates to the bank as an unresponsive case. Silence is never treated as approval or denial.
4. **Routes complaints and cases to the right bank.** Complaints and verification cases are routed by the customer's linked bank. Bank staff only see their own bank's data.
5. **Gives admins a live view.** A purchase simulator, the model report, runtime settings, and an append-only activity log.

## Roles and pages

| Role | Sidebar pages |
| --- | --- |
| Customer | Home · Transactions · Verification · Complaints · Profile |
| Bank staff | Dashboard · Verification cases · Complaints · Transactions |
| Platform admin | Overview · Live monitoring · Model · Settings · Activity |

The customer and bank transaction pages can explain any score: the amount, the risk bar, and the specific reasons (for example, *Amount is 9.0× this customer's average purchase*). Simulator labels are shown to bank staff and admins only, marked as demo-only, and are never sent to the model.

## Machine-learning design

- **Features (8):** `amount`, `hour` (IST), `amount_to_avg`, `unusual_hour`, `unfamiliar_location`, `new_device`, `recent_count` (purchases in the previous 30 minutes), `merchant_code`. The fraud label is never a feature, and `ml/preprocessing.py` rejects any input that contains label fields.
- **Training data:** a seeded synthetic generator in `ml/synthetic.py` produces normal and fraud behavior with 4% label noise. The generated CSV is committed at `data/synthetic/behavior_training.csv`.
- **Split and metrics:** 75/25 stratified hold-out. Reported: precision, recall, F1, PR-AUC, ROC-AUC, and the confusion matrix. Accuracy is recorded but labelled not-for-decision, because fraud is rare.
- **Explainability:** permutation importance on the hold-out split, plus plain-language reasons per transaction.
- **Public benchmark (optional, separate):** `ml/train.py` can train a second model on the Kaggle *Credit Card Fraud Detection* dataset (`data/kaggle/creditcard.csv`). Its anonymous PCA features are never mixed into the behavioral model. The file is large and licensed by Kaggle, so it is not in this repository and is git-ignored.

Current held-out results (synthetic data, `models/behavior_model.json`): precision 92.2%, recall 81.7%, PR-AUC 0.820, ROC-AUC 0.901. These describe the simulator's data, not real card fraud.

## Quick start

Requires Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

On first start the app creates a SQLite database, seeds three demo banks and their customers and staff, and trains the model (about two seconds). Open http://localhost:8501.

### Demo accounts

Every demo account uses the password `Demo@12345`.

| Username | Role | Bank |
| --- | --- | --- |
| `priya.nair` | Customer | National Trust Bank (BANK001) |
| `arjun.mehta` | Customer | Unity Finance Bank (BANK002) |
| `sneha.rao` | Customer | People's Digital Bank (BANK003) |
| `meera.iyer` | Bank staff | National Trust Bank (BANK001) |
| `platform.admin` | Platform admin | All banks |

New customers can register from the sign-in screen.

## Commands

```bash
python -m ml.train        # retrain the behavioral model and refresh models/behavior_model.json
python -m pytest          # run the test suite (about 10 seconds)
```

Environment variables (optional):

| Variable | Default | Purpose |
| --- | --- | --- |
| `FRAUDSHIELD_DB` | `data/fraudshield.db` | SQLite database path |
| `FRAUDSHIELD_MODEL` | `models/behavior_model.joblib` | Trained model artifact (metrics are written beside it) |

## Project layout

```
app.py                 Entry point: sign-in, sidebar, and routing to a role portal
config.py              Paths, demo constants, and the disclaimer
components/            Styles, theme toggle, sidebar, cards, and charts
portal/                Customer, bank, and admin pages; auth screen; live fragments
core/                  Business rules: authentication, transactions, verification,
                       complaints, cases, notifications, settings, analytics, activity
database/              SQLAlchemy models, connection, and seed data
ml/                    Feature contract, synthetic generator, training, scoring, evaluation
data/synthetic/        Committed synthetic training set
models/                Committed model metrics (the joblib model is generated locally)
tests/                 Unit, service, and Streamlit UI smoke tests
```

## Testing

`tests/` covers:

- **ML:** label-free feature contract, risk-band thresholds, explanations, metric completeness, and the Kaggle benchmark path.
- **Services:** approval and verification flows, timeouts with reminder and escalation (idempotent), complaints, case resolution rules, bank and customer isolation, simulator controls, settings validation, and registration rules.
- **UI:** signs in as each role, visits every sidebar page, and exercises the main actions through Streamlit's test harness.

Tests use a temporary database and model, so they never change your local data.

## Limitations

- The model is trained on synthetic behavior. It has not been validated on real card transactions.
- Notifications are in-app only. Nothing is sent by SMS, email, or push.
- The database has no migrations. Delete `data/fraudshield.db` after a schema change.
- Authentication is a simple username and password for the demo. It is not production-hardened.
