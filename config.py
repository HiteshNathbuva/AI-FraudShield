"""Runtime paths and operational defaults for AI FraudShield."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
SYNTHETIC_DIR = DATA_DIR / "synthetic"
MODEL_DIR = ROOT / "models"
KAGGLE_CSV = DATA_DIR / "kaggle" / "creditcard.csv"

DEMO_PASSWORD = "Demo@12345"
PASSWORD_ITERATIONS = 80_000

DEFAULT_REMINDER_SECONDS = 120
DEFAULT_TIMEOUT_SECONDS = 300
DEFAULT_RISK_MEDIUM = 0.40
DEFAULT_RISK_HIGH = 0.70
CLASSIFICATION_CUTOFF = 0.50

DISCLAIMER = (
    "Educational simulation only. AI FraudShield does not connect to real banks, "
    "move money, or send real payment alerts. A model score is a risk signal, not proof of fraud."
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
