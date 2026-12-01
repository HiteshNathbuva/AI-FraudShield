"""Runtime paths, decision thresholds, and product constants for AI FraudShield."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

APP_NAME = "AI FraudShield"
APP_VERSION = "2.0.0"
APP_TAGLINE = "Machine-learning fraud risk analysis for card transactions"

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
SYNTHETIC_DIR = DATA_DIR / "synthetic"
SAMPLES_DIR = DATA_DIR / "samples"
KAGGLE_CSV = DATA_DIR / "kaggle" / "creditcard.csv"
MODEL_DIR = ROOT / "models"
LOG_DIR = ROOT / "logs"

# One decision boundary keeps the verdict, the risk bands, and the reported
# metrics consistent: a probability at or above the cutoff is "potential fraud".
CLASSIFICATION_CUTOFF = 0.50
RISK_MEDIUM = 0.50  # MEDIUM band: 50% to below 70%
RISK_HIGH = 0.70  # HIGH band: 70% and above. LOW is below 50%.

IST_OFFSET = timedelta(hours=5, minutes=30)
MAX_AMOUNT_INR = 1_000_000
TRAINING_AMOUNT_MAX_INR = 200_000  # amounts above this are outside the training range (warning only)
CSV_MAX_BYTES = 5 * 1024 * 1024
CSV_MAX_ROWS = 5000
DUPLICATE_WINDOW_SECONDS = 60

DISCLAIMER = (
    "AI FraudShield provides machine learning-based risk predictions. A potential fraud "
    "prediction is not confirmation of fraud. Further verification may be required."
)


def database_path() -> Path:
    raw = os.environ.get("FRAUDSHIELD_DB")
    return Path(raw) if raw else DATA_DIR / "fraudshield.db"


def database_url() -> str:
    return "sqlite:///" + database_path().resolve().as_posix()


def model_file() -> Path:
    raw = os.environ.get("FRAUDSHIELD_MODEL")
    return Path(raw) if raw else MODEL_DIR / "behavior_model.joblib"


def metrics_file() -> Path:
    return model_file().with_suffix(".json")
