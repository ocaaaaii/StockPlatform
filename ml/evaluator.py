"""
模型評估
========
分類：準確率、Precision、Recall、F1、混淆矩陣、AUC
迴歸：MAE、RMSE、方向命中率
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

import numpy as np
import pandas as pd


@dataclass
class EvalReport:
    task: str
    # classification
    accuracy: Optional[float] = None
    precision: Optional[float] = None
    recall: Optional[float] = None
    f1: Optional[float] = None
    auc: Optional[float] = None
    confusion: Optional[list[list[int]]] = None
    # regression
    mae: Optional[float] = None
    rmse: Optional[float] = None
    direction_hit_pct: Optional[float] = None
    # 共用
    n_samples: int = 0
    extras: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v is not None}


class ModelEvaluator:
    """評估分類 / 迴歸模型。"""

    @staticmethod
    def evaluate_classification(
        y_true: np.ndarray,
        y_pred: np.ndarray,
        y_proba: Optional[np.ndarray] = None,
    ) -> EvalReport:
        from sklearn.metrics import (
            accuracy_score, precision_score, recall_score, f1_score,
            confusion_matrix, roc_auc_score,
        )
        y_true = np.asarray(y_true).astype(int)
        y_pred = np.asarray(y_pred).astype(int)

        auc = None
        if y_proba is not None and len(set(y_true)) == 2:
            proba_pos = y_proba[:, 1] if y_proba.ndim == 2 else y_proba
            try:
                auc = float(roc_auc_score(y_true, proba_pos))
            except Exception:
                auc = None

        cm = confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist()

        return EvalReport(
            task="classification",
            accuracy=float(accuracy_score(y_true, y_pred)),
            precision=float(precision_score(y_true, y_pred, zero_division=0)),
            recall=float(recall_score(y_true, y_pred, zero_division=0)),
            f1=float(f1_score(y_true, y_pred, zero_division=0)),
            auc=auc,
            confusion=cm,
            n_samples=int(len(y_true)),
        )

    @staticmethod
    def evaluate_regression(y_true: np.ndarray, y_pred: np.ndarray) -> EvalReport:
        y_true = np.asarray(y_true, dtype=float)
        y_pred = np.asarray(y_pred, dtype=float)
        mask = ~np.isnan(y_true) & ~np.isnan(y_pred)
        y_true, y_pred = y_true[mask], y_pred[mask]
        if len(y_true) == 0:
            return EvalReport(task="regression", n_samples=0)

        mae = float(np.mean(np.abs(y_true - y_pred)))
        rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
        # 方向命中率：兩者同號比例 (排除 0)
        sign_true = np.sign(y_true)
        sign_pred = np.sign(y_pred)
        nonzero = sign_true != 0
        hit_pct = (float((sign_true[nonzero] == sign_pred[nonzero]).mean()) * 100
                   if nonzero.any() else 0.0)

        return EvalReport(
            task="regression",
            mae=mae,
            rmse=rmse,
            direction_hit_pct=hit_pct,
            n_samples=int(len(y_true)),
        )

    @staticmethod
    def time_split(X: pd.DataFrame, y: pd.Series, test_ratio: float = 0.2) -> tuple:
        """時間序列切分：前 80% 訓練 / 後 20% 測試。"""
        n = len(X)
        split = int(n * (1 - test_ratio))
        return (X.iloc[:split], X.iloc[split:],
                y.iloc[:split], y.iloc[split:])
