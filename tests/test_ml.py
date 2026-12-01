"""Model contract, feature derivation, verdict thresholds, and the verified report."""

from __future__ import annotations

import json

import numpy as np
import pytest

from config import CLASSIFICATION_CUTOFF, RISK_HIGH, RISK_MEDIUM
from ml.predict import ModelUnavailableError, load_bundle, load_metrics, risk_category, score_features, score_rows, verdict
from ml.preprocessing import FEATURES, MERCHANT_CATEGORIES, build_features, explain, merchant_code, to_frame


def _features(**overrides):
    base = dict(
        amount=850, customer_avg_amount=900, hour_ist=13, usual_hour_start=9, usual_hour_end=21,
        transaction_city="Pune", home_city="Pune", channel="Mobile App", usual_channel="Mobile App",
        recent_count=0, merchant_category="Groceries",
    )
    base.update(overrides)
    return build_features(**base)


def test_feature_contract_is_the_eight_behavioural_features():
    assert FEATURES == [
        "amount", "hour", "amount_to_avg", "unusual_hour", "unfamiliar_location",
        "new_device", "recent_count", "merchant_code",
    ]
    assert len(MERCHANT_CATEGORIES) == 8


def test_trained_bundle_matches_the_feature_contract():
    bundle = load_bundle()
    assert list(bundle["features"]) == FEATURES
    assert bundle["algorithm"] in {"XGBoost", "HistGradientBoosting"}


def test_build_features_derivations():
    row = _features(amount=1800, customer_avg_amount=900, hour_ist=23, transaction_city="  mumbai ", home_city="Mumbai",
                    channel="Web", usual_channel="Mobile App", recent_count=4, merchant_category="Electronics")
    assert row["amount_to_avg"] == 2.0
    assert row["unusual_hour"] == 1
    assert row["unfamiliar_location"] == 0  # case and spacing do not count as a different city
    assert row["new_device"] == 1
    assert row["recent_count"] == 4
    assert row["merchant_code"] == MERCHANT_CATEGORIES.index("Electronics")


def test_build_features_normal_case():
    row = _features()
    assert row["unusual_hour"] == 0 and row["unfamiliar_location"] == 0 and row["new_device"] == 0
    assert row["amount_to_avg"] == round(850 / 900, 4)


def test_unknown_merchant_is_an_error_not_a_silent_default():
    with pytest.raises(ValueError):
        merchant_code("Casino")


def test_to_frame_keeps_order_and_rejects_label_fields():
    record = _features()
    frame = to_frame([record])
    assert list(frame.columns) == FEATURES
    assert all(frame.dtypes == "float64")
    with pytest.raises(ValueError):
        to_frame([{**record, "fraud_label": 1}])


def test_verdict_and_risk_thresholds_are_documented_values():
    assert CLASSIFICATION_CUTOFF == 0.5 and RISK_MEDIUM == 0.5 and RISK_HIGH == 0.7
    assert verdict(0.49) == "LEGITIMATE" and verdict(0.50) == "POTENTIAL_FRAUD"
    assert risk_category(0.49) == "LOW"
    assert risk_category(0.50) == "MEDIUM"
    assert risk_category(0.69) == "MEDIUM"
    assert risk_category(0.70) == "HIGH"


def test_scoring_returns_probabilities_and_is_deterministic():
    rows = [_features(), _features(amount=95000, customer_avg_amount=1200, hour_ist=3, transaction_city="Mumbai",
                                  channel="Web", recent_count=5, merchant_category="Electronics")]
    first = score_rows(rows)
    second = score_rows(rows)
    assert first == second
    assert all(0.0 <= p <= 1.0 for p in first)
    assert first[1] > first[0]


def test_risk_and_typical_examples_get_the_expected_verdicts():
    typical = score_features(_features())
    risky = score_features(_features(amount=95000, customer_avg_amount=1200, hour_ist=3, transaction_city="Mumbai",
                                    channel="Web", recent_count=5, merchant_category="Electronics"))
    assert typical["verdict"] == "LEGITIMATE"
    assert risky["verdict"] == "POTENTIAL_FRAUD"


def test_explanations_describe_inputs_without_claiming_fraud():
    notes = explain(_features(amount=95000, customer_avg_amount=1200, hour_ist=3, transaction_city="Mumbai", channel="Web", recent_count=5, merchant_category="Electronics", usual_hour_start=9, usual_hour_end=21))
    joined = " ".join(notes).lower()
    assert "fraud" not in joined
    assert "outside the customer" in joined


def test_report_is_internally_consistent():
    report = load_metrics()
    assert report is not None
    cm = np.array(report["confusion_matrix"])
    assert cm.sum() == report["test_rows"]
    tn, fp, fn, tp = cm.ravel()
    assert report["precision"] == pytest.approx(tp / (tp + fp), abs=1e-4)
    assert report["recall"] == pytest.approx(tp / (tp + fn), abs=1e-4)
    assert report["test_positives"] == fn + tp
    assert report["dataset"]["contains_real_transactions"] is False
    assert report["cutoff"] == CLASSIFICATION_CUTOFF


def test_training_is_reproducible_and_writes_a_matching_report(tmp_path, model_env):
    monkeypatch = model_env
    import ml.train as train

    monkeypatch.setattr(train, "SYNTHETIC_DIR", tmp_path / "synthetic")
    monkeypatch.setenv("FRAUDSHIELD_MODEL", str(tmp_path / "m.joblib"))
    first = train.train_and_save(n_normal=600, n_fraud=150)
    second = train.train_and_save(n_normal=600, n_fraud=150)
    assert first["confusion_matrix"] == second["confusion_matrix"]
    assert first["pr_auc"] == second["pr_auc"]
    written = json.loads((tmp_path / "m.json").read_text())
    assert written["trained_at"] == second["trained_at"]
    assert (tmp_path / "synthetic" / "behavior_training.csv").exists()


def test_missing_model_is_a_clear_error_never_a_substitute(model_env, tmp_path):
    model_env.setenv("FRAUDSHIELD_MODEL", str(tmp_path / "absent.joblib"))
    with pytest.raises(ModelUnavailableError, match="not found"):
        score_rows([_features()])


def test_corrupt_model_is_rejected(model_env, tmp_path):
    bad = tmp_path / "bad.joblib"
    bad.write_bytes(b"not a model")
    model_env.setenv("FRAUDSHIELD_MODEL", str(bad))
    with pytest.raises(ModelUnavailableError):
        load_bundle()
