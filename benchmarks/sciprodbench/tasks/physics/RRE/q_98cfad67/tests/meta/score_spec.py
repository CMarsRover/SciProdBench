"""Continuous score used by this training-strategy task's verifier (Harbor q_98cfad67)."""
from __future__ import annotations

import math


def setting_score(pr_auc: float, balanced_accuracy: float, log_loss: float) -> float:
    calibration = max(1e-8, 1.0 - min(1.0, log_loss))
    return (max(pr_auc, 1e-8) * max(balanced_accuracy, 1e-8) * calibration) ** (1 / 3)


def combined_score(settings: list[float]) -> float:
    return math.prod(settings) ** (1 / len(settings))
