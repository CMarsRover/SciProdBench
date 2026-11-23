#!/bin/bash
# MLS-Bench oracle: apply a regularized, prior-corrected reference strategy.
set -euo pipefail

WORKSPACE="${WORKSPACE:-/workspace}"
export WORKSPACE
python3 - <<'PY'
import os
from pathlib import Path

path = (
    Path(os.environ["WORKSPACE"])
    / "torchvision"
    / "references"
    / "seti_mls"
    / "custom_training.py"
)
text = path.read_text()
start = "# EDITABLE -- agent modifies this section\n# ================================================================\n"
end = "# ================================================================\n# FIXED -- do not modify below this line\n# ================================================================\n"
prefix, rest = text.split(start, 1)
_, suffix = rest.split(end, 1)
editable = r'''


class CustomTrainingStrategy(BaseEstimator, ClassifierMixin):
    """Regularized linear head with leakage-free calibration diagnostics."""

    def __init__(self, random_state=42):
        self.random_state = random_state
        self.history_ = []
        self._model = None
        self._prior = 0.5

    def fit(self, X, y):
        from sklearn.linear_model import LogisticRegression

        x_train, x_val, y_train, y_val = train_test_split(
            X, y, test_size=0.2, stratify=y, random_state=self.random_state
        )
        diagnostic = LogisticRegression(
            C=3e-5, class_weight="balanced", max_iter=1000,
            random_state=self.random_state,
        ).fit(x_train[:, :3072], y_train)
        p_train = diagnostic.predict_proba(x_train[:, :3072])[:, 1]
        p_val = diagnostic.predict_proba(x_val[:, :3072])[:, 1]
        self.history_ = [{
            "epoch": 1,
            "train_loss": float(log_loss(y_train, p_train)),
            "val_loss": float(log_loss(y_val, p_val)),
            "val_pr_auc": float(average_precision_score(y_val, p_val)),
        }]
        self._prior = float(np.mean(y))
        self._model = LogisticRegression(
            C=3e-5, class_weight="balanced", max_iter=1000,
            random_state=self.random_state,
        ).fit(X[:, :3072], y)
        return self

    def predict_proba(self, X):
        p = np.clip(
            self._model.predict_proba(X[:, :3072])[:, 1], 1e-7, 1 - 1e-7
        )
        log_odds = np.log(p / (1 - p))
        prior_odds = np.log(self._prior / (1 - self._prior))
        calibrated = 1.0 / (1.0 + np.exp(-(log_odds + prior_odds)))
        return np.column_stack((1 - calibrated, calibrated))
'''
path.write_text(prefix + start + editable + "\n" + end + suffix)
PY
