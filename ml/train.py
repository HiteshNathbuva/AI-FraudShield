"""Train the behavioral model and write a verified evaluation report.

Run with `python -m ml.train`. The report written next to the model records the
dataset, split, and held-out metrics. The Model Performance page reads only that report.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

import joblib
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from config import CLASSIFICATION_CUTOFF, KAGGLE_CSV, SYNTHETIC_DIR, metrics_file, model_file
from ml.evaluate import evaluate_binary
from ml.preprocessing import FEATURES
from ml.synthetic import LABEL_NOISE_RATE, feature_matrix, generate_behavior_frame

_LOG = logging.getLogger("fraudshield.train")

DISCLAIMER = (
    "Scores come from a model trained on SYNTHETIC behavioral data generated in this repository. "
    "They are not evidence of real-world card-fraud accuracy. The optional public benchmark "
    "(Kaggle PCA features) is a separate model and is never used to score transactions."
)
SEED = 42


def train_and_save(n_normal: int = 3500, n_fraud: int = 700) -> dict:
    frame = generate_behavior_frame(n_normal=n_normal, n_fraud=n_fraud, seed=SEED)
    SYNTHETIC_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = SYNTHETIC_DIR / "behavior_training.csv"
    frame.to_csv(csv_path, index=False)
    x, y = feature_matrix(frame)
    x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=0.25, random_state=SEED, stratify=y)
    algorithm, clf = _classifier(y_train)
    pipeline = Pipeline([("scaler", StandardScaler()), ("clf", clf)])
    pipeline.fit(x_train, y_train)
    metrics = evaluate_binary(pipeline, x_test, y_test, cutoff=CLASSIFICATION_CUTOFF)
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
        "dataset": {
            "source": "Synthetic behavioral generator (ml/synthetic.py). No real transactions are used.",
            "contains_real_transactions": False,
            "generator_seed": SEED,
            "normal_rows_generated": int(n_normal),
            "fraud_rows_generated": int(n_fraud),
            "label_noise_rate": LABEL_NOISE_RATE,
            "total_rows": int(len(frame)),
            "fraud_rows": int(frame["fraud_label"].sum()),
            "split": "75% train / 25% held-out test, stratified, random_state=42",
            "csv_file": "data/synthetic/behavior_training.csv",
        },
        "kaggle": train_kaggle_benchmark(),
        **metrics,
    }
    metrics_file().write_text(json.dumps(report, indent=2), encoding="utf-8")
    from ml.predict import clear_model_cache

    clear_model_cache()
    _LOG.info("Trained %s model; held-out PR-AUC %.4f", algorithm, metrics["pr_auc"])
    return report


def ensure_model() -> dict:
    """Train only when an artifact or report is missing. A broken artifact is reported, not replaced."""
    if model_file().exists() and metrics_file().exists():
        return json.loads(metrics_file().read_text(encoding="utf-8"))
    return train_and_save()


def _feature_importance(pipeline, x_test, y_test) -> list[dict]:
    """Model-agnostic permutation importance on the held-out split, ranked high to low."""
    result = permutation_importance(
        pipeline, x_test, y_test, scoring="average_precision", n_repeats=5, random_state=SEED
    )
    ranked = sorted(zip(FEATURES, result.importances_mean), key=lambda pair: pair[1], reverse=True)
    return [{"feature": name, "importance": round(float(value), 4)} for name, value in ranked]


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
            random_state=SEED,
            scale_pos_weight=negatives / positives,
            n_jobs=1,
        )
        return "XGBoost", clf
    except Exception:  # noqa: BLE001 - training-time only; the chosen algorithm is recorded in the report
        clf = HistGradientBoostingClassifier(max_depth=6, learning_rate=0.08, max_iter=160, random_state=SEED)
        return "HistGradientBoosting", clf


def train_kaggle_benchmark() -> dict:
    """Optional, separate benchmark on the public Kaggle file. PCA inputs stay anonymous."""
    if not KAGGLE_CSV.exists():
        return {
            "available": False,
            "reason": "Dataset not present. Place the Kaggle creditcard.csv at data/kaggle/creditcard.csv to run this benchmark.",
        }
    from sklearn.model_selection import train_test_split as split

    frame = pd.read_csv(KAGGLE_CSV)
    required = ["Time", "Amount", "Class"] + [f"V{i}" for i in range(1, 29)]
    missing = [column for column in required if column not in frame.columns]
    if missing:
        return {"available": False, "reason": f"Kaggle file is missing columns: {missing}"}
    fraud = frame[frame["Class"] == 1]
    normal_pool = frame[frame["Class"] == 0]
    normal = normal_pool.sample(n=min(len(normal_pool), 40000), random_state=SEED)
    sample = pd.concat([normal, fraud], ignore_index=True)
    features = [column for column in required if column != "Class"]
    x_train, x_test, y_train, y_test = split(
        sample[features], sample["Class"].astype(int), test_size=0.25, random_state=SEED, stratify=sample["Class"]
    )
    model = HistGradientBoostingClassifier(max_depth=6, learning_rate=0.08, max_iter=80, random_state=SEED)
    model.fit(x_train, y_train)
    metrics = evaluate_binary(model, x_test, y_test, cutoff=CLASSIFICATION_CUTOFF)
    return {
        "available": True,
        "algorithm": "HistGradientBoosting",
        "rows_used": int(len(sample)),
        "note": "Separate benchmark on the public Kaggle dataset. Not used to score simulated transactions.",
        **metrics,
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    report = train_and_save()
    print(json.dumps({k: report[k] for k in ("algorithm", "precision", "recall", "f1", "pr_auc", "roc_auc")}, indent=2))
