"""View model for the Model Performance page. Reads only the verified report written by ml.train."""

from __future__ import annotations

from ml.predict import load_metrics, model_info

NOT_AVAILABLE = "Not available"


def _metric(report: dict, key: str, digits: int = 3) -> str:
    value = report.get(key)
    return NOT_AVAILABLE if value is None else f"{float(value):.{digits}f}"


def build_view() -> dict:
    report = load_metrics()
    if report is None:
        return {"available": False}
    kaggle = report.get("kaggle") or {}
    try:
        info = model_info()
        live_algorithm = info["algorithm"]
        live_trained_at = info["trained_at"]
        artifact_matches = live_trained_at == report.get("trained_at")
    except Exception:  # noqa: BLE001 - the page should explain the problem instead of failing
        live_algorithm = NOT_AVAILABLE
        live_trained_at = NOT_AVAILABLE
        artifact_matches = False
    return {
        "available": True,
        "algorithm": report.get("algorithm", NOT_AVAILABLE),
        "trained_at": report.get("trained_at", NOT_AVAILABLE),
        "live_algorithm": live_algorithm,
        "live_trained_at": live_trained_at,
        "artifact_matches": artifact_matches,
        "cutoff": report.get("cutoff", 0.5),
        "synthetic": {
            "precision": _metric(report, "precision"),
            "recall": _metric(report, "recall"),
            "f1": _metric(report, "f1"),
            "pr_auc": _metric(report, "pr_auc"),
            "roc_auc": _metric(report, "roc_auc"),
            "accuracy": _metric(report, "accuracy_not_for_decision"),
            "confusion_matrix": report.get("confusion_matrix"),
            "test_rows": report.get("test_rows", NOT_AVAILABLE),
            "test_positives": report.get("test_positives", NOT_AVAILABLE),
            "n_train": report.get("n_train", NOT_AVAILABLE),
            "n_test": report.get("n_test", NOT_AVAILABLE),
            "feature_importance": report.get("feature_importance", []),
            "dataset": report.get("dataset", {}),
        },
        "real_benchmark": {
            "available": bool(kaggle.get("available")),
            "reason": kaggle.get("reason", ""),
            "precision": _metric(kaggle, "precision"),
            "recall": _metric(kaggle, "recall"),
            "f1": _metric(kaggle, "f1"),
            "pr_auc": _metric(kaggle, "pr_auc"),
            "roc_auc": _metric(kaggle, "roc_auc"),
            "rows_used": kaggle.get("rows_used", NOT_AVAILABLE),
            "algorithm": kaggle.get("algorithm", NOT_AVAILABLE),
        },
    }
