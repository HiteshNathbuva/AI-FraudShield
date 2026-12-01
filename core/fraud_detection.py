"""Score behavioral features. Ground-truth labels are not accepted here."""

from __future__ import annotations

from ml.predict import load_metrics, score_features
from ml.preprocessing import merchant_code


def build_features(profile, *, amount: float, hour: int, location: str, device: str, category: str, recent_count: int) -> dict:
    avg = float(profile.avg_amount)
    start = int(profile.typical_hour_start)
    end = int(profile.typical_hour_end)
    return {
        "amount": round(float(amount), 2),
        "hour": int(hour),
        "amount_to_avg": round(float(amount) / avg, 4) if avg else 0.0,
        "unusual_hour": 0 if start <= int(hour) <= end else 1,
        "unfamiliar_location": 0 if location == profile.home_city else 1,
        "new_device": 0 if device == profile.usual_device else 1,
        "recent_count": int(recent_count),
        "merchant_code": merchant_code(category),
    }


def score_profile(profile, medium: float, high: float, **kwargs) -> dict:
    return score_features(build_features(profile, **kwargs), medium, high)


def model_report() -> dict:
    return load_metrics()
