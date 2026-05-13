"""黃金交叉 / 死亡交叉策略。"""

from __future__ import annotations

import pandas as pd

from utils.indicators import TechnicalIndicators
from .base import Signal, Strategy, register


@register
class MACrossStrategy(Strategy):
    """短期均線穿越長期均線。

    Long signal :  短均上穿長均  (黃金交叉)
    Exit signal :  短均下穿長均  (死亡交叉)
    """

    name = "MA Cross (均線交叉)"
    description = "經典入門策略：短均線穿越長均線為買訊，反向穿越為賣訊。適合趨勢明顯的標的。"
    param_schema = {
        "short": {"type": "int", "default": 5, "min": 2, "max": 30,
                  "help": "短期均線天期"},
        "long":  {"type": "int", "default": 20, "min": 10, "max": 120,
                  "help": "長期均線天期"},
    }

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        short_n = int(self.params["short"])
        long_n = int(self.params["long"])
        close = df["Close"]
        ma_short = TechnicalIndicators.sma(close, short_n)
        ma_long = TechnicalIndicators.sma(close, long_n)

        signals = pd.Series(Signal.HOLD, index=df.index, dtype="int64")
        signals[self._crossover(ma_short, ma_long)] = Signal.BUY
        signals[self._crossunder(ma_short, ma_long)] = Signal.SELL
        return signals
