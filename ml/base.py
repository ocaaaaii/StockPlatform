"""
模型抽象基底
============
所有預測模型 (RF / LSTM / MLP) 統一介面，方便 UI 切換。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional

import numpy as np
import pandas as pd


@dataclass
class ModelResult:
    """模型訓練 / 預測的結果容器。"""
    y_true: np.ndarray
    y_pred: np.ndarray                       # 0/1 (分類) 或實數 (迴歸)
    y_proba: Optional[np.ndarray] = None     # 0~1 機率 (分類用)
    feature_importance: Optional[dict[str, float]] = None
    extras: dict[str, Any] = field(default_factory=dict)


class BaseModel(ABC):
    """所有模型的共同介面。"""

    name: str = "base"
    task: str = "classification"   # 'classification' / 'regression'

    def __init__(self, **params: Any) -> None:
        self.params = params
        self._fitted = False
        self.feature_cols: list[str] = []

    # ------------------------------------------------------------------
    # 訓練 / 預測
    # ------------------------------------------------------------------
    @abstractmethod
    def fit(self, X: pd.DataFrame, y: pd.Series) -> None:
        ...

    @abstractmethod
    def predict(self, X: pd.DataFrame) -> np.ndarray:
        ...

    def predict_proba(self, X: pd.DataFrame) -> Optional[np.ndarray]:
        """分類模型回傳 (n, 2) 機率；迴歸模型回 None。"""
        return None

    def is_fitted(self) -> bool:
        return self._fitted

    def describe(self) -> str:
        ps = ", ".join(f"{k}={v}" for k, v in self.params.items())
        return f"{self.name}({ps})"
