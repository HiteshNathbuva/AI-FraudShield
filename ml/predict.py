"""Load the behavioral pipeline and score feature dicts. Labels are rejected."""

from __future__ import annotations

import json

import joblib

from config import metrics_file, model_file
from ml.preprocessing import explain, to_frame

_CACHE: dict | None = None


def clear_model_cache() -> None:
    global _CACHE
    _CACHE = None


def load_bundle() -> dict:
    global _CACHE
    if _CACHE is None:
        if not model_file().exists():
            raise RuntimeError("Fraud model is not trained yet.")
        _CACHE = joblib.load(model_file())
    return _CACHE


def load_metrics() -> dict:
    if not metrics_file().exists():
        return {"disclaimer": "Model metrics are not available until training runs."}
    return json.loads(metrics_file().read_text(encoding="utf-8"))


def score_features(features: dict, medium: float, high: float) -> dict:
    bundle = load_bundle()
    frame = to_frame([features])
    probability = float(bundle["pipeline"].predict_proba(frame)[0, 1])
    probability = max(0.0, min(1.0, probability))
    if probability >= high:
        risk = "HIGH"
    elif probability >= medium:
        risk = "MEDIUM"
    else:
        risk = "LOW"
    prediction = "SUSPICIOUS" if probability >= medium else "LIKELY_LEGITIMATE"
    return {
        "probability": round(probability, 4),
        "risk_category": risk,
        "model_prediction": prediction,
        "indicators": explain(features),
        "model_version": f"{bundle['algorithm']}:{bundle['trained_at']}",
        "disclaimer": bundle.get("disclaimer", ""),
    }
