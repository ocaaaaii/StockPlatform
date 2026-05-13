"""
技術面特徵
==========
從 OHLCV + 已 enrich 的技術指標 DataFrame 萃取機器學習用的特徵。

設計：
    * 所有特徵均為「過去 N 日已知」的形式 (避免使用未來資料)
    * 包含原始指標值與其變化率 / 標準化版本
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from utils.indicators import TechnicalIndicators


# 直接從 enrich 後的欄位中挑哪些當特徵
RAW_INDICATOR_COLS = [
    "RSI14",
    "MACD",
    "MACD_Signal",
    "MACD_Hist",
    "Bias20",
    "K",
    "D",
    "ATR14",
]


class TechnicalFeatures:
    """技術面特徵建構器。"""

    @staticmethod
    def from_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
        """從 OHLCV (可能尚未 enrich) 產生特徵矩陣。

        Args:
            df: 必須含 Open / High / Low / Close / Volume，index = 時間
        Returns:
            pd.DataFrame，特徵欄位齊全 (但仍可能含 NaN，請 caller dropna)
        """
        if "RSI14" not in df.columns:
            df = TechnicalIndicators.enrich(df)

        out = pd.DataFrame(index=df.index)
        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        volume = df["Volume"]

        # ----- 基本報酬序列 -----
        ret_1 = close.pct_change(1)
        ret_5 = close.pct_change(5)
        ret_20 = close.pct_change(20)
        out["ret_1d"] = ret_1
        out["ret_5d"] = ret_5
        out["ret_20d"] = ret_20

        # ----- 波動度 -----
        out["vol_5d"] = ret_1.rolling(5).std()
        out["vol_20d"] = ret_1.rolling(20).std()
        out["range_pct"] = (high - low) / close

        # ----- 均線相對位置 -----
        for window in (5, 10, 20, 60):
            ma = close.rolling(window=window, min_periods=1).mean()
            out[f"close_to_ma{window}"] = close / ma - 1.0

        # ----- 量能 -----
        out["vol_change"] = volume.pct_change(1)
        out["vol_ratio_20"] = volume / volume.rolling(20).mean()

        # ----- 高低區間位置 -----
        roll_high_20 = high.rolling(20).max()
        roll_low_20 = low.rolling(20).min()
        rng_20 = (roll_high_20 - roll_low_20).replace(0, np.nan)
        out["pos_in_range_20"] = (close - roll_low_20) / rng_20

        # ----- 直接帶入 enrich 後的指標 -----
        for col in RAW_INDICATOR_COLS:
            if col in df.columns:
                out[col] = df[col]

        # ----- 衍生：MACD Hist 變化 -----
        if "MACD_Hist" in df.columns:
            out["MACD_Hist_chg"] = df["MACD_Hist"].diff()
        if "K" in df.columns and "D" in df.columns:
            out["KD_diff"] = df["K"] - df["D"]

        return out

    @staticmethod
    def list_feature_cols(df_features: pd.DataFrame) -> list[str]:
        """回傳所有「應該餵給模型」的欄位。"""
        return list(df_features.columns)
