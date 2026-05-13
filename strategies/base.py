"""
策略抽象基底類別
================
所有策略繼承 Strategy，必須實作：
    generate_signals(df) -> pd.Series

訊號定義：
    1  = 進場做多 (買進)
    0  = 維持目前部位 / 觀望
    -1 = 出場 (賣出)

設計理念：
    * 策略只負責「產生訊號」，不負責「下單 / 算錢」 — 那是 BacktestEngine 的事。
    * 策略的參數透過 __init__ 收集，存在 self.params (dict) 給 UI / 報告引用。
    * 用 STRATEGY_REGISTRY 自動註冊，UI 可以直接列出所有可用策略。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, ClassVar

import pandas as pd


# ---------------------------------------------------------------
# 訊號常數
# ---------------------------------------------------------------
class Signal:
    BUY = 1
    HOLD = 0
    SELL = -1


# ---------------------------------------------------------------
# 策略註冊表 (給 UI 自動列出)
# ---------------------------------------------------------------
STRATEGY_REGISTRY: dict[str, type["Strategy"]] = {}


def register(cls: type["Strategy"]) -> type["Strategy"]:
    """@register 裝飾器：把策略類別加入註冊表。"""
    STRATEGY_REGISTRY[cls.name] = cls
    return cls


# ---------------------------------------------------------------
# 抽象基底
# ---------------------------------------------------------------
@dataclass
class StrategyMeta:
    """每個策略的中繼資料 (給 UI 顯示用)。"""
    name: str
    description: str
    param_schema: dict[str, dict[str, Any]]  # {param: {type, default, min, max, help}}


class Strategy(ABC):
    """所有策略的抽象基底。

    子類別必須定義 class attribute:
        name        : str    (用於 registry key)
        description : str
        param_schema: dict   (給 Streamlit slider 用)

    並實作 generate_signals(df) -> pd.Series
    """

    name: ClassVar[str] = "abstract"
    description: ClassVar[str] = ""
    param_schema: ClassVar[dict[str, dict[str, Any]]] = {}

    def __init__(self, **params: Any) -> None:
        # 套用預設值，再讓使用者覆蓋
        self.params: dict[str, Any] = {
            k: v["default"] for k, v in self.param_schema.items()
        }
        self.params.update(params)

    @abstractmethod
    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        """根據 OHLCV + 指標 DataFrame 產生訊號序列。

        Args:
            df: enriched DataFrame (來自 TechnicalIndicators.enrich)
        Returns:
            pd.Series with values in {1, 0, -1}, index 對齊 df
        """
        ...

    # --- 共用工具 ---
    @staticmethod
    def _crossover(a: pd.Series, b: pd.Series) -> pd.Series:
        """a 由下穿越上 b 的 bool 序列。"""
        return (a > b) & (a.shift(1) <= b.shift(1))

    @staticmethod
    def _crossunder(a: pd.Series, b: pd.Series) -> pd.Series:
        """a 由上穿越下 b 的 bool 序列。"""
        return (a < b) & (a.shift(1) >= b.shift(1))

    def describe(self) -> str:
        """回傳「策略名 + 目前參數」的可讀字串。"""
        params_str = ", ".join(f"{k}={v}" for k, v in self.params.items())
        return f"{self.name}({params_str})"

    def __repr__(self) -> str:
        return f"<{self.describe()}>"
