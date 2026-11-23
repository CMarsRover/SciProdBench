"""MLS-Bench scaffold: robust classifier training on frozen VGG16 features."""
from __future__ import annotations

import base64
import io
import json
import os
import warnings

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.metrics import average_precision_score, log_loss
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore")


# ================================================================
# FIXED -- do not modify above this line
# ================================================================

# ================================================================
# EDITABLE -- agent modifies this section
# ================================================================


class CustomTrainingStrategy(BaseEstimator, ClassifierMixin):
    """Training and checkpoint-selection strategy for an imbalanced classifier.

    Required contract:
      fit(X, y) -> self
      predict_proba(X) -> array of shape (n_samples, 2)

    ``history_`` must be a list of dictionaries containing at least
    ``epoch``, ``train_loss``, ``val_loss`` and ``val_pr_auc``.
    """

    def __init__(self, random_state=42):
        self.random_state = random_state
        self.history_ = []
        self._model = None

    def fit(self, X, y):
        # Strong, deterministic starting point; improve the training and
        # model-selection algorithm rather than dataset-specific constants.
        from sklearn.linear_model import LogisticRegression

        x_train, x_val, y_train, y_val = train_test_split(
            X,
            y,
            test_size=0.2,
            stratify=y,
            random_state=self.random_state,
        )
        self._model = LogisticRegression(
            C=1.0,
            class_weight="balanced",
            max_iter=500,
            random_state=self.random_state,
        )
        self._model.fit(x_train, y_train)
        p_train = self._model.predict_proba(x_train)[:, 1]
        p_val = self._model.predict_proba(x_val)[:, 1]
        self.history_ = [
            {
                "epoch": 1,
                "train_loss": float(log_loss(y_train, p_train)),
                "val_loss": float(log_loss(y_val, p_val)),
                "val_pr_auc": float(average_precision_score(y_val, p_val)),
            }
        ]
        return self

    def predict_proba(self, X):
        if self._model is None:
            raise RuntimeError("fit must be called before predict_proba")
        return self._model.predict_proba(X)


# ================================================================
# FIXED -- do not modify below this line
# ================================================================


def _load_input():
    path = os.environ.get("SETI_INPUT")
    if not path:
        raise SystemExit("SETI_INPUT not set")
    with np.load(path) as data:
        return data["X_train"], data["y_train"], data["X_test"]


def main():
    seed = int(os.environ.get("SEED", "42"))
    env = os.environ.get("ENV", "unknown")
    x_train, y_train, x_test = _load_input()
    print(
        f"ENV={env} seed={seed} train={x_train.shape} test={x_test.shape}",
        flush=True,
    )
    model = CustomTrainingStrategy(random_state=seed)
    model.fit(x_train, y_train)
    prob = np.asarray(model.predict_proba(x_test), dtype=np.float64)
    if prob.shape != (len(x_test), 2):
        raise ValueError(f"predict_proba returned invalid shape {prob.shape}")
    if not np.isfinite(prob).all() or np.any(prob < 0) or np.any(prob > 1):
        raise ValueError("predict_proba returned invalid probabilities")
    payload = base64.b64encode(np.ascontiguousarray(prob[:, 1]).tobytes()).decode()
    history = base64.b64encode(json.dumps(model.history_).encode()).decode()
    print(f"SETI_PRED env={env} seed={seed} n={len(prob)} values={payload}", flush=True)
    print(f"TRAIN_HISTORY values={history}", flush=True)


if __name__ == "__main__":
    main()
