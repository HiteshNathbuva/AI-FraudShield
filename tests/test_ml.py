"""Model contract, scoring bands, and training report."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ml import predict
from ml.preprocessing import FEATURES, explain, merchant_code, to_frame
from ml.synthetic import feature_matrix, generate_behavior_frame


def test_feature_contract_has_no_label_column():
    frame = generate_behavior_frame(n_normal=200, n_fraud=50, seed=1)
    x, y = feature_matrix(frame)
    assert list(x.columns) == FEATURES
    assert "fraud_label" not in x.columns
    assert set(y.unique()) <= {0, 1}


def test_to_frame_refuses_label_fields():
    record = {name: 1 for name in FEATURES}
    record["fraud_label"] = 1
    with pytest.raises(ValueError):
        to_frame([record])


def test_unknown_merchant_category_maps_to_zero():
    assert merchant_code("Not a category") == 0
    assert merchant_code("Travel") == 7


def test_explain_reports_no_anomaly_for_typical_purchase():
    features = {
        "amount": 1000,
        "hour": 12,
        "amount_to_avg": 1.0,
        "unusual_hour": 0,
        "unfamiliar_location": 0,
        "new_device": 0,
        "recent_count": 0,
        "merchant_code": 0,
    }
    assert explain(features) == ["No behavioral anomaly versus this customer’s profile"]


def test_explain_lists_each_anomaly():
    features = {
        "amount": 90000,
        "hour": 2,
        "amount_to_avg": 9.0,
        "unusual_hour": 1,
        "unfamiliar_location": 1,
        "new_device": 1,
        "recent_count": 4,
        "merchant_code": 7,
    }
    notes = " ".join(explain(features))
    for fragment in ("9.0×", "outside", "does not match", "new for this customer", "short window", "Travel"):
        assert fragment in notes


class _FakePipeline:
    def __init__(self, probability: float):
        self.probability = probability

    def predict_proba(self, frame):
        return np.array([[1 - self.probability, self.probability] for _ in range(len(frame))])


@pytest.mark.parametrize(
    ("probability", "risk", "prediction"),
    [(0.10, "LOW", "LIKELY_LEGITIMATE"), (0.55, "MEDIUM", "SUSPICIOUS"), (0.95, "HIGH", "SUSPICIOUS")],
)
def test_risk_bands_follow_thresholds(monkeypatch, probability, risk, prediction):
    features = {name: 0 for name in FEATURES}
    features["amount"] = 100.0
    monkeypatch.setattr(predict, "load_bundle", lambda: {"pipeline": _FakePipeline(probability), "algorithm": "fake", "trained_at": "now"})
    result = predict.score_features(features, medium=0.40, high=0.70)
    assert result["risk_category"] == risk
    assert result["model_prediction"] == prediction
    assert 0.0 <= result["probability"] <= 1.0


def test_trained_model_report_is_complete_and_useful(seeded):
    report = predict.load_metrics()
    for key in ("precision", "recall", "f1", "pr_auc", "roc_auc", "confusion_matrix", "feature_importance"):
        assert key in report
    assert report["pr_auc"] > 0.6
    assert report["roc_auc"] > 0.85
    assert report["recall"] > 0.5
    assert [row["feature"] for row in report["feature_importance"]] and len(report["feature_importance"]) == len(FEATURES)
    importances = [row["importance"] for row in report["feature_importance"]]
    assert importances == sorted(importances, reverse=True)
    assert report["kaggle"]["available"] is False


def test_synthetic_fraud_is_separable_by_ratio():
    frame = generate_behavior_frame(n_normal=500, n_fraud=200, seed=3)
    fraud = frame[frame["fraud_label"] == 1]["amount_to_avg"].median()
    normal = frame[frame["fraud_label"] == 0]["amount_to_avg"].median()
    assert fraud > normal * 3
    assert isinstance(frame, pd.DataFrame)


def _fake_kaggle_csv(path, rows=1500, fraud_every=30):
    rng = np.random.default_rng(0)
    data = {"Time": np.arange(rows, dtype=float), "Amount": rng.uniform(1, 500, rows)}
    for index in range(1, 29):
        data[f"V{index}"] = rng.normal(size=rows)
    frame = pd.DataFrame(data)
    labels = np.zeros(rows, dtype=int)
    labels[::fraud_every] = 1
    frame["V1"] = frame["V1"] + labels * 3.0
    frame["Class"] = labels
    frame.to_csv(path, index=False)


def test_kaggle_benchmark_is_reported_separately(tmp_path, monkeypatch):
    import ml.train as train

    csv = tmp_path / "creditcard.csv"
    _fake_kaggle_csv(csv)
    monkeypatch.setattr(train, "KAGGLE_CSV", csv)
    result = train.train_kaggle_benchmark()
    assert result["available"] is True
    assert result["algorithm"] == "HistGradientBoosting"
    assert "not used to score simulated customer transactions" in result["note"]
    assert 0.0 <= result["pr_auc"] <= 1.0


def test_kaggle_benchmark_rejects_missing_columns(tmp_path, monkeypatch):
    import ml.train as train

    csv = tmp_path / "creditcard.csv"
    pd.DataFrame({"Time": [1.0], "Class": [0]}).to_csv(csv, index=False)
    monkeypatch.setattr(train, "KAGGLE_CSV", csv)
    result = train.train_kaggle_benchmark()
    assert result["available"] is False
    assert "missing columns" in result["reason"]


def test_ensure_model_reuses_existing_artifacts(seeded):
    from ml.train import ensure_model

    report = ensure_model()
    assert report["algorithm"] in {"XGBoost", "HistGradientBoosting"}
    assert report["n_test"] > 0
