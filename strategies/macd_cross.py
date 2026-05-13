"""MACD 黃金交叉策略。"""

from __future__ import annotations

import pandas as pd

from utils.indicators import TechnicalIndicators
from .base import Signal, Strategy, register


@register
class MACDCrossStrategy(Strategy):
    """MACD 線穿越 Signal 線。

    Long signal :  MACD 線上穿 Signal 線 (柱由綠翻紅)
    Exit signal :  MACD 線下穿 Signal 線 (柱由紅翻綠)
    """

    name = "MACD 黃金交叉"
    description = "MACD 線穿越 Signal 線進出場。延遲較久但訊號乾淨，適合中長期持有。"
    param_schema = {
        "fast":    {"type": "int", "default": 12, "min": 5,  "max": 30,
                    "help": "快線 EMA 天期"},
        "slow":    {"type": "int", "default": 26, "min": 15, "max": 60,
                    "help": "慢線 EMA 天期"},
        "signal":  {"type": "int", "default": 9,  "min": 5,  "max": 20,
                    "help": "Signal 線天期"},
    }

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        fast = int(self.params["fast"])
        slow = int(self.params["slow"])
        signal = int(self.params["signal"])

        macd_df = TechnicalIndicators.macd(df["Close"], fast=fast, slow=slow, signal=signal)
        macd = macd_df["MACD"]
        signal_line = macd_df["Signal"]

        signals = pd.Series(Signal.HOLD, index=df.index, dtype="int64")
        signals[self._crossover(macd, signal_line)] = Signal.BUY
        signals[self._crossunder(macd, signal_line)] = Signal.SELL
        return signals
