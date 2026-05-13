"""
Walk-Forward 回測
=================
滾動視窗訓練 + 預測，比單次 80/20 切分更貼近實戰交易環境。

步驟：
    1. 設定起始訓練窗 (例如前 60%)
    2. 在這個窗訓練模型，預測下 step_size 筆
    3. 訓練窗往前滾動 step_size，重複
    4. 集合所有預測 → 評估整體準確率
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from .base import BaseModel
from .evaluator import EvalReport, ModelEvaluator


@dataclass
class WalkForwardResult:
    y_true: np.ndarray
    y_pred: np.ndarray
    y_proba: np.ndarray
    dates: pd.Index
    overall: EvalReport
    fold_reports: list


def walk_forward_classification(
    X: pd.DataFrame,
    y: pd.Series,
    model_factory: Callable[[], BaseModel],
    train_window: int = 252,        # 1 年訓練窗
    step_size: int = 21,            # 每月重訓
    min_train: int = 120,
) -> WalkForwardResult:
    """執行 Walk-Forward 二分類回測。

    Args:
        X: 特徵矩陣 (時間序對齊)
        y: 標籤 (0/1)
        model_factory: 每次重訓時建一個新模型
        train_window: 訓練視窗大小
        step_size: 每次往前推幾天
    """
    n = len(X)
    all_preds: list = []
    all_probas: list = []
    all_trues: list = []
    all_dates: list = []
    fold_reports: list = []

    start = max(min_train, train_window)
    cursor = start
    while cursor < n:
        train_end = cursor
        train_start = max(0, train_end - train_window)
        test_end = min(cursor + step_size, n)

        X_tr = X.iloc[train_start:train_end]
        y_tr = y.iloc[train_start:train_end]
        X_te = X.iloc[train_end:test_end]
        y_te = y.iloc[train_end:test_end]

        if len(X_tr) < min_train or len(X_te) == 0:
            cursor = test_end
            continue

        try:
            model = model_factory()
            model.fit(X_tr, y_tr)
            pred = model.predict(X_te)
            proba = model.predict_proba(X_te)

            all_preds.extend(pred.tolist())
            all_probas.extend(proba.tolist() if proba is not None else [[0.5, 0.5]] * len(X_te))
            all_trues.extend(y_te.values.tolist())
            all_dates.extend(X_te.index.tolist())

            # 單個 fold 的小型報告
            rep = ModelEvaluator.evaluate_classification(
                y_te.values, pred, proba
            )
            fold_reports.append({
                "train_start": str(X_tr.index[0]),
                "train_end": str(X_tr.index[-1]),
                "test_start": str(X_te.index[0]),
                "test_end": str(X_te.index[-1]),
                "accuracy": rep.accuracy,
                "n_test": rep.n_samples,
            })
        except Exception:
            pass

        cursor = test_end

    if not all_preds:
        # 沒跑成功
        return WalkForwardResult(
            y_true=np.array([]), y_pred=np.array([]), y_proba=np.array([]),
            dates=pd.Index([]),
            overall=EvalReport(task="classification", n_samples=0),
            fold_reports=[],
        )

    y_true = np.array(all_trues)
    y_pred = np.array(all_preds)
    y_proba = np.array(all_probas)
    overall = ModelEvaluator.evaluate_classification(y_true, y_pred, y_proba)

    return WalkForwardResult(
        y_true=y_true, y_pred=y_pred, y_proba=y_proba,
        dates=pd.Index(all_dates),
        overall=overall,
        fold_reports=fold_reports,
    )
