"""
Random Forest 分類器 (含 class_weight 平衡)
============================================
"""

from __future__ import annotations

from typing import Any, Optional

import numpy as np
import pandas as pd

from .base import BaseModel


class RandomForestModel(BaseModel):
    """sklearn RandomForestClassifier 包裝，含類別權重平衡。"""

    name = "Random Forest"
    task = "classification"

    DEFAULTS = {
        "n_estimators": 200,
        "max_depth": 8,
        "min_samples_split": 8,
        "min_samples_leaf": 4,
        "class_weight": "balanced",
        "random_state": 42,
        "n_jobs": -1,
    }

    def __init__(self, **params: Any) -> None:
        merged = {**self.DEFAULTS, **params}
        super().__init__(**merged)
        self._model = None
        self._classes: Optional[np.ndarray] = None

    def fit(self, X: pd.DataFrame, y: pd.Series) -> None:
        from sklearn.ensemble import RandomForestClassifier
        self._model = RandomForestClassifier(**self.params)
        self.feature_cols = list(X.columns)
        self._model.fit(X.values, y.values.astype(int))
        self._classes = self._model.classes_
        self._fitted = True

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if not self._fitted or self._model is None:
            raise RuntimeError("model not fitted")
        return self._model.predict(X[self.feature_cols].values)

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        if not self._fitted or self._model is None:
            raise RuntimeError("model not fitted")
        return self._model.predict_proba(X[self.feature_cols].values)

    def feature_importance(self) -> dict[str, float]:
        if not self._fitted or self._model is None:
            return {}
        importances = self._model.feature_importances_
        return dict(zip(self.feature_cols, [float(v) for v in importances]))
