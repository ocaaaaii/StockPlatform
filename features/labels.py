"""
標籤生成
=========
從股價序列產生監督式學習用的標籤 (y)。

兩類標籤：
    1. 分類 — 隔日漲 / 跌 (1 / 0)
    2. 迴歸 — 未來 N 日報酬率
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def make_direction_label(close: pd.Series, horizon: int = 1) -> pd.Series:
    """分類標籤：未來 `horizon` 日相對今日是否上漲。

    Args:
        close:    收盤價序列
        horizon:  預測時間視窗 (1 = 隔日)
    Returns:
        pd.Series of {0, 1}, 對齊原 index；尾端 horizon 筆為 NaN
    """
    future = close.shift(-horizon)
    label = (future > close).astype(float)
    # 尾端無未來資料，標 NaN 讓後續 dropna 處理
    label.iloc[-horizon:] = np.nan
    return label.rename(f"label_dir_{horizon}d")


def make_return_label(close: pd.Series, horizon: int = 5) -> pd.Series:
    """迴歸標籤：未來 `horizon` 日累積報酬率 (%)。"""
    future = close.shift(-horizon)
    ret = (future / close - 1.0) * 100.0
    ret.iloc[-horizon:] = np.nan
    return ret.rename(f"label_ret_{horizon}d")
