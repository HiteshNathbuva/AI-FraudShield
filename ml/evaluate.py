"""Held-out metrics. Accuracy is recorded only as a secondary figure."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def evaluate_binary(model, x_test, y_test, cutoff: float = 0.5) -> dict:
    probabilities = model.predict_proba(x_test)[:, 1]
    predictions = (probabilities >= cutoff).astype(int)
    matrix = confusion_matrix(y_test, predictions, labels=[0, 1])
    return {
        "precision": round(float(precision_score(y_test, predictions, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, predictions, zero_division=0)), 4),
        "f1": round(float(f1_score(y_test, predictions, zero_division=0)), 4),
        "pr_auc": round(float(average_precision_score(y_test, probabilities)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, probabilities)), 4),
        "accuracy_not_for_decision": round(float(accuracy_score(y_test, predictions)), 4),
        "confusion_matrix": matrix.astype(int).tolist(),
        "cutoff": cutoff,
        "test_positives": int(np.sum(y_test)),
        "test_rows": int(len(y_test)),
    }
