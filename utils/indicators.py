"""
技術指標模組 (Phase 1 ~ Phase 2)
--------------------------------
全部使用 NumPy / pandas 純運算，不依賴 TA-Lib，方便跨平台。

包含：
    - SMA  (簡單移動平均)
    - EMA  (指數移動平均)
    - RSI  (相對強弱指標)
    - MACD (異同移動平均)
    - Bollinger Bands (布林通道)
    - Bias (乖離率)
    - KD   (隨機指標, 9-3-3)
    - ATR  (真實波幅)
    - OBV  (量能)
    - K 線型態：跳空缺口、多頭/空頭排列
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd


class TechnicalIndicators:
    """技術指標計算工具集 (static methods)。"""

    # ---------- 移動平均 ----------
    @staticmethod
    def sma(close: pd.Series, window: int) -> pd.Series:
        return close.rolling(window=window, min_periods=1).mean()

    @staticmethod
    def ema(close: pd.Series, window: int) -> pd.Series:
        return close.ewm(span=window, adjust=False).mean()

    # ---------- RSI ----------
    @staticmethod
    def rsi(close: pd.Series, window: int = 14) -> pd.Series:
        delta = close.diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)
        avg_gain = gain.rolling(window=window, min_periods=window).mean()
        avg_loss = loss.rolling(window=window, min_periods=window).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        return 100 - (100 / (1 + rs))

    # ---------- MACD ----------
    @staticmethod
    def macd(
        close: pd.Series,
        fast: int = 12,
        slow: int = 26,
        signal: int = 9,
    ) -> pd.DataFrame:
        ema_fast = TechnicalIndicators.ema(close, fast)
        ema_slow = TechnicalIndicators.ema(close, slow)
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal, adjust=False).mean()
        hist = macd_line - signal_line
        return pd.DataFrame({"MACD": macd_line, "Signal": signal_line, "Hist": hist})

    # ---------- 布林通道 ----------
    @staticmethod
    def bollinger(close: pd.Series, window: int = 20, num_std: float = 2.0) -> pd.DataFrame:
        mid = close.rolling(window=window, min_periods=1).mean()
        std = close.rolling(window=window, min_periods=1).std(ddof=0)
        return pd.DataFrame({
            "Mid": mid,
            "Upper": mid + num_std * std,
            "Lower": mid - num_std * std,
        })

    # ---------- Bias ----------
    @staticmethod
    def bias(close: pd.Series, window: int = 20) -> pd.Series:
        ma = close.rolling(window=window, min_periods=1).mean()
        return (close - ma) / ma * 100

    # ---------- K 線型態：缺口 ----------
    @staticmethod
    def detect_gaps(df: pd.DataFrame, min_pct: float = 1.5) -> pd.DataFrame:
        prev_high = df["High"].shift(1)
        prev_low = df["Low"].shift(1)
        gap_up = (df["Low"] > prev_high) & ((df["Low"] - prev_high) / prev_high * 100 >= min_pct)
        gap_down = (df["High"] < prev_low) & ((prev_low - df["High"]) / prev_low * 100 >= min_pct)
        out = df.copy()
        out["GapType"] = np.where(gap_up, "gap_up", np.where(gap_down, "gap_down", None))
        return out[out["GapType"].notna()]

    # ---------- KD (Stochastic) ----------
    @staticmethod
    def kd(df: pd.DataFrame, n: int = 9, m1: int = 3, m2: int = 3) -> pd.DataFrame:
        low_min = df["Low"].rolling(window=n, min_periods=1).min()
        high_max = df["High"].rolling(window=n, min_periods=1).max()
        rng = (high_max - low_min).replace(0, np.nan)
        rsv = (df["Close"] - low_min) / rng * 100
        k = rsv.ewm(alpha=1 / m1, adjust=False).mean()
        d = k.ewm(alpha=1 / m2, adjust=False).mean()
        return pd.DataFrame({"K": k, "D": d})

    # ---------- ATR ----------
    @staticmethod
    def atr(df: pd.DataFrame, window: int = 14) -> pd.Series:
        high, low, close = df["High"], df["Low"], df["Close"]
        prev_close = close.shift(1)
        tr = pd.concat([
            (high - low),
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ], axis=1).max(axis=1)
        return tr.rolling(window=window, min_periods=1).mean()

    # ---------- OBV ----------
    @staticmethod
    def obv(df: pd.DataFrame) -> pd.Series:
        close = df["Close"]
        volume = df["Volume"]
        direction = np.sign(close.diff().fillna(0))
        return (direction * volume).cumsum()

    # ---------- 多頭/空頭排列 ----------
    @staticmethod
    def trend_alignment(close: pd.Series) -> pd.Series:
        ma5 = TechnicalIndicators.sma(close, 5)
        ma10 = TechnicalIndicators.sma(close, 10)
        ma20 = TechnicalIndicators.sma(close, 20)
        ma60 = TechnicalIndicators.sma(close, 60)
        bull = (ma5 > ma10) & (ma10 > ma20) & (ma20 > ma60)
        bear = (ma5 < ma10) & (ma10 < ma20) & (ma20 < ma60)
        return np.where(bull, "bull", np.where(bear, "bear", "mixed"))

    # ---------- 一鍵套用所有指標 ----------
    @classmethod
    def enrich(cls, df: pd.DataFrame) -> pd.DataFrame:
        out = df.copy()
        close = out["Close"]
        out["MA5"] = cls.sma(close, 5)
        out["MA10"] = cls.sma(close, 10)
        out["MA20"] = cls.sma(close, 20)
        out["MA60"] = cls.sma(close, 60)
        out["RSI14"] = cls.rsi(close, 14)
        macd_df = cls.macd(close)
        out["MACD"] = macd_df["MACD"]
        out["MACD_Signal"] = macd_df["Signal"]
        out["MACD_Hist"] = macd_df["Hist"]
        boll = cls.bollinger(close)
        out["BB_Upper"] = boll["Upper"]
        out["BB_Mid"] = boll["Mid"]
        out["BB_Lower"] = boll["Lower"]
        out["Bias20"] = cls.bias(close, 20)
        out["Trend"] = cls.trend_alignment(close)
        kd_df = cls.kd(out)
        out["K"] = kd_df["K"]
        out["D"] = kd_df["D"]
        out["ATR14"] = cls.atr(out, 14)
        out["OBV"] = cls.obv(out)
        return out


@dataclass
class IndicatorSummary:
    """單一時點的指標摘要 (給 Dashboard 顯示用)。"""
    rsi: Optional[float]
    macd_hist: Optional[float]
    bias20: Optional[float]
    trend: str
    above_ma20: bool
    bb_position: str  # 'upper' / 'middle' / 'lower'

    @classmethod
    def from_enriched(cls, df: pd.DataFrame) -> "IndicatorSummary":
        last = df.iloc[-1]
        close = last["Close"]
        bb_pos = "middle"
        if pd.notna(last.get("BB_Upper")) and close >= last["BB_Upper"]:
            bb_pos = "upper"
        elif pd.notna(last.get("BB_Lower")) and close <= last["BB_Lower"]:
            bb_pos = "lower"
        return cls(
            rsi=float(last["RSI14"]) if pd.notna(last["RSI14"]) else None,
            macd_hist=float(last["MACD_Hist"]) if pd.notna(last["MACD_Hist"]) else None,
            bias20=float(last["Bias20"]) if pd.notna(last["Bias20"]) else None,
            trend=str(last["Trend"]),
            above_ma20=bool(close > last["MA20"]) if pd.notna(last["MA20"]) else False,
            bb_position=bb_pos,
        )
