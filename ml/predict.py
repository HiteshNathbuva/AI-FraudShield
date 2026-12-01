"""Load the trained behavioral pipeline and score transactions.

Scoring never falls back to another model or to random output. If the artifact is
missing or unreadable, ModelUnavailableError is raised and the UI reports it.
"""

from __future__ import annotations

import json
import logging

import joblib

from config import (
    CLASSIFICATION_CUTOFF,
    RISK_HIGH,
    RISK_MEDIUM,
    metrics_file,
    model_file,
)
from ml.preprocessing import FEATURES, explain, to_frame

_LOG = logging.getLogger("fraudshield.model")
_CACHE: dict | None = None


class ModelUnavailableError(RuntimeError):
    """The trained model cannot be used. The message is safe to show to users."""


def clear_model_cache() -> None:
    global _CACHE
    _CACHE = None


def load_bundle() -> dict:
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    path = model_file()
    if not path.exists():
        raise ModelUnavailableError(
            f"The trained model file was not found ({path.name}). Run `python -m ml.train` to create it."
        )
    try:
        bundle = joblib.load(path)
    except Exception as exc:  # noqa: BLE001 - any load failure means the artifact is unusable
        _LOG.exception("Model artifact could not be loaded from %s", path)
        raise ModelUnavailableError(
            "The trained model file could not be read. Retrain it with `python -m ml.train`."
        ) from exc
    if not isinstance(bundle, dict) or "pipeline" not in bundle or list(bundle.get("features", [])) != FEATURES:
        _LOG.error("Model artifact at %s does not match the feature contract", path)
        raise ModelUnavailableError(
            "The trained model does not match the current input schema. Retrain it with `python -m ml.train`."
        )
    _CACHE = bundle
    return bundle


def model_info() -> dict:
    bundle = load_bundle()
    return {
        "algorithm": bundle["algorithm"],
        "trained_at": bundle["trained_at"],
        "version": f"{bundle['algorithm']}:{bundle['trained_at']}",
        "features": list(bundle["features"]),
    }


def load_metrics() -> dict | None:
    """Verified evaluation report written by ml.train. None when no report exists."""
    if not metrics_file().exists():
        return None
    return json.loads(metrics_file().read_text(encoding="utf-8"))


def risk_category(probability: float) -> str:
    if probability >= RISK_HIGH:
        return "HIGH"
    if probability >= RISK_MEDIUM:
        return "MEDIUM"
    return "LOW"


def verdict(probability: float) -> str:
    return "POTENTIAL_FRAUD" if probability >= CLASSIFICATION_CUTOFF else "LEGITIMATE"


def score_rows(feature_rows: list[dict]) -> list[float]:
    """Batch scoring. Single transactions and CSV uploads both go through this function."""
    bundle = load_bundle()
    frame = to_frame(feature_rows)
    probabilities = bundle["pipeline"].predict_proba(frame)[:, 1]
    return [max(0.0, min(1.0, float(value))) for value in probabilities]


def describe(features: dict, probability: float) -> dict:
    info = model_info()
    return {
        "probability": round(probability, 4),
        "risk_category": risk_category(probability),
        "verdict": verdict(probability),
        "indicators": explain(features),
        "model_version": info["version"][:120],
        "model_algorithm": info["algorithm"],
    }


def score_features(features: dict) -> dict:
    probability = score_rows([features])[0]
    return describe(features, probability)
