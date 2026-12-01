"""Train the behavioral model and, when present, a separate Kaggle benchmark."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import joblib
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from config import KAGGLE_CSV, SYNTHETIC_DIR, metrics_file, model_file
from ml.evaluate import evaluate_binary
from ml.preprocessing import FEATURES
from ml.synthetic import feature_matrix, generate_behavior_frame

DISCLAIMER = (
    "Scores come from a synthetic behavioral model. They are not evidence of real-world "
    "card-fraud accuracy. Kaggle PCA features are never mixed into this model."
)


def train_and_save(n_normal: int = 3500, n_fraud: int = 700) -> dict:
    frame = generate_behavior_frame(n_normal=n_normal, n_fraud=n_fraud)
    SYNTHETIC_DIR.mkdir(parents=True, exist_ok=True)
    frame.to_csv(SYNTHETIC_DIR / "behavior_training.csv", index=False)
    x, y = feature_matrix(frame)
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.25, random_state=42, stratify=y
    )
    algorithm, clf = _classifier(y_train)
    pipeline = Pipeline([("scaler", StandardScaler()), ("clf", clf)])
    pipeline.fit(x_train, y_train)
    metrics = evaluate_binary(pipeline, x_test, y_test)
    importance = _feature_importance(pipeline, x_test, y_test)
    trained_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    payload = {
        "pipeline": pipeline,
        "features": FEATURES,
        "algorithm": algorithm,
        "trained_at": trained_at,
        "disclaimer": DISCLAIMER,
    }
    path = model_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(payload, path)
    report = {
        "algorithm": algorithm,
        "trained_at": trained_at,
        "n_train": int(len(x_train)),
        "n_test": int(len(x_test)),
        "features": FEATURES,
        "feature_importance": importance,
        "disclaimer": DISCLAIMER,
        "kaggle": train_kaggle_benchmark(),
        **metrics,
    }
    metrics_file().write_text(json.dumps(report, indent=2), encoding="utf-8")
    from ml.predict import clear_model_cache

    clear_model_cache()
    return report


def _feature_importance(pipeline, x_test, y_test) -> list[dict]:
    """Model-agnostic permutation importance on the held-out split, ranked high to low."""
    result = permutation_importance(
        pipeline, x_test, y_test, scoring="average_precision", n_repeats=5, random_state=42
    )
    ranked = sorted(zip(FEATURES, result.importances_mean), key=lambda pair: pair[1], reverse=True)
    return [{"feature": name, "importance": round(float(value), 4)} for name, value in ranked]


def ensure_model() -> dict:
    if model_file().exists() and metrics_file().exists():
        return json.loads(metrics_file().read_text(encoding="utf-8"))
    return train_and_save()


def _classifier(y_train):
    positives = max(int((y_train == 1).sum()), 1)
    negatives = max(int((y_train == 0).sum()), 1)
    try:
        from xgboost import XGBClassifier

        clf = XGBClassifier(
            n_estimators=140,
            max_depth=4,
            learning_rate=0.08,
            subsample=0.9,
            colsample_bytree=0.9,
            objective="binary:logistic",
            eval_metric="logloss",
            random_state=42,
            scale_pos_weight=negatives / positives,
            n_jobs=1,
        )
        return "XGBoost", clf
    except Exception:
        clf = HistGradientBoostingClassifier(
            max_depth=6,
            learning_rate=0.08,
            max_iter=160,
            random_state=42,
        )
        return "HistGradientBoosting", clf


def train_kaggle_benchmark() -> dict:
    """Independent benchmark. V1–V28 stay anonymous PCA inputs and are not given invented meanings."""
    if not KAGGLE_CSV.exists():
        return {
            "available": False,
            "reason": "Place the ULB creditcard.csv at data/kaggle/creditcard.csv to train the separate benchmark.",
        }
    frame = pd.read_csv(KAGGLE_CSV)
    required = ["Time", "Amount", "Class"] + [f"V{i}" for i in range(1, 29)]
    missing = [column for column in required if column not in frame.columns]
    if missing:
        return {"available": False, "reason": f"Kaggle file is missing columns: {missing}"}
    fraud = frame[frame["Class"] == 1]
    normal_pool = frame[frame["Class"] == 0]
    normal = normal_pool.sample(n=min(len(normal_pool), 40000), random_state=42)
    sample = pd.concat([normal, fraud], ignore_index=True)
    features = [column for column in required if column != "Class"]
    x_train, x_test, y_train, y_test = train_test_split(
        sample[features], sample["Class"].astype(int), test_size=0.25, random_state=42, stratify=sample["Class"]
    )
    model = HistGradientBoostingClassifier(max_depth=6, learning_rate=0.08, max_iter=80, random_state=42)
    model.fit(x_train, y_train)
    metrics = evaluate_binary(model, x_test, y_test)
    return {
        "available": True,
        "algorithm": "HistGradientBoosting",
        "rows_used": int(len(sample)),
        "note": "Benchmark only. These PCA features are not used to score simulated customer transactions.",
        **metrics,
    }


if __name__ == "__main__":
    report = train_and_save()
    print(json.dumps({k: report[k] for k in ("algorithm", "precision", "recall", "f1", "pr_auc")}, indent=2))
