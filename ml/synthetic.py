"""Synthetic behavioral transactions. Labels are generated separately from features."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ml.preprocessing import FEATURES, MERCHANT_CATEGORIES


LABEL_NOISE_RATE = 0.04  # share of rows whose label is flipped to keep the task realistic


def generate_behavior_frame(n_normal: int = 3500, n_fraud: int = 700, seed: int = 42) -> pd.DataFrame:
    """Build a labeled frame. Callers must drop fraud_label before training."""
    rng = np.random.default_rng(seed)
    rows = [_normal(rng) for _ in range(n_normal)] + [_fraud(rng) for _ in range(n_fraud)]
    frame = pd.DataFrame(rows)
    flip = rng.random(len(frame)) < LABEL_NOISE_RATE
    frame.loc[flip, "fraud_label"] = 1 - frame.loc[flip, "fraud_label"]
    return frame.sample(frac=1.0, random_state=seed).reset_index(drop=True)


def feature_matrix(frame: pd.DataFrame):
    if "fraud_label" not in frame.columns:
        raise ValueError("Synthetic frame is missing fraud_label for evaluation only.")
    x = frame[FEATURES].astype(float)
    y = frame["fraud_label"].astype(int)
    return x, y


def _normal(rng: np.random.Generator) -> dict:
    ratio = float(rng.uniform(0.25, 2.2))
    avg = float(rng.uniform(400, 20000))
    unusual = int(rng.random() < 0.08)
    return {
        "amount": round(avg * ratio, 2),
        "hour": int(rng.integers(9, 21) if not unusual else rng.integers(0, 6)),
        "amount_to_avg": round(ratio, 4),
        "unusual_hour": unusual,
        "unfamiliar_location": int(rng.random() < 0.07),
        "new_device": int(rng.random() < 0.06),
        "recent_count": int(rng.integers(0, 3)),
        "merchant_code": int(rng.integers(0, len(MERCHANT_CATEGORIES))),
        "fraud_label": 0,
    }


def _fraud(rng: np.random.Generator) -> dict:
    ratio = float(rng.uniform(4.0, 55.0))
    avg = float(rng.uniform(800, 15000))
    return {
        "amount": round(min(avg * ratio, 200000), 2),
        "hour": int(rng.choice([0, 1, 2, 3, 4, 23])),
        "amount_to_avg": round(ratio, 4),
        "unusual_hour": int(rng.random() < 0.75),
        "unfamiliar_location": int(rng.random() < 0.8),
        "new_device": int(rng.random() < 0.75),
        "recent_count": int(rng.integers(0, 7)),
        "merchant_code": int(rng.choice([6, 7, 5, 6, 7])),
        "fraud_label": 1,
    }
