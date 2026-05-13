"""
XGBoost 分類器
==============
比 Random Forest 通常準確率高 2-4%，但需要 pip install xgboost。
無 xgboost 時 HAS_XGB = False，UI 可以優雅降級。
"""

from __future__ import annotations

from typing import Any, Optional

import numpy as np
import pandas as pd

from .base import BaseModel


try:
    import xgboost as xgb
    HAS_XGB = True
except ImportError:
    xgb = None  # type: ignore
    HAS_XGB = False


class XGBoostModel(BaseModel):
    """xgboost.XGBClassifier 的薄包裝。"""

    name = "XGBoost"
    task = "classification"

    DEFAULTS = {
        "n_estimators": 300,
        "max_depth": 5,
        "learning_rate": 0.05,
        "subsample": 0.85,
        "colsample_bytree": 0.85,
        "min_child_weight": 3,
        "random_state": 42,
        "n_jobs": -1,
        "use_label_encoder": False,
        "eval_metric": "logloss",
    }

    def __init__(self, **params: Any) -> None:
        merged = {**self.DEFAULTS, **params}
        super().__init__(**merged)
        self._model = None

    def _check(self):
        if not HAS_XGB:
            raise RuntimeError("需要 xgboost。請執行：pip install xgboost")

    def fit(self, X: pd.DataFrame, y: pd.Series) -> None:
        self._check()
        self.feature_cols = list(X.columns)
        # 處理 class imbalance
        y_arr = y.values.astype(int)
        n_neg = (y_arr == 0).sum()
        n_pos = (y_arr == 1).sum()
        scale_pos_weight = (n_neg / n_pos) if n_pos > 0 else 1.0

        params = {k: v for k, v in self.params.items()
                  if k not in ("use_label_encoder",)}
        params["scale_pos_weight"] = scale_pos_weight
        self._model = xgb.XGBClassifier(**params)
        self._model.fit(X.values, y_arr)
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
        booster = self._model.get_booster()
        # 用 gain (對提升最大的)
        score = booster.get_score(importance_type="gain")
        # XGBoost 用 f0, f1, ... 命名，轉回原欄位
        out = {}
        for k, v in score.items():
            try:
                idx = int(k[1:])
                if idx < len(self.feature_cols):
                    out[self.feature_cols[idx]] = float(v)
            except (ValueError, IndexError):
                continue
        return out
