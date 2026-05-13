"""布林通道突破策略。"""

from __future__ import annotations

import pandas as pd

from utils.indicators import TechnicalIndicators
from .base import Signal, Strategy, register


@register
class BollingerBreakoutStrategy(Strategy):
    """布林通道突破 / 跌破。

    Long signal :  收盤價向上突破 BB 上軌 → 追多
    Exit signal :  收盤價跌破 BB 中軌 (退守均線)
    """

    name = "布林通道突破"
    description = "突破上軌追多、跌破中軌出場。趨勢盤捕捉大波段，震盪盤容易兩面挨打。"
    param_schema = {
        "window":   {"type": "int", "default": 20, "min": 10, "max": 60,
                     "help": "布林通道計算窗格"},
        "num_std":  {"type": "float", "default": 2.0, "min": 1.0, "max": 3.5,
                     "help": "標準差倍數"},
    }

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.params["window"])
        num_std = float(self.params["num_std"])
        bb = TechnicalIndicators.bollinger(df["Close"], window=window, num_std=num_std)

        close = df["Close"]
        signals = pd.Series(Signal.HOLD, index=df.index, dtype="int64")

        # 收盤價由下穿過上軌 → 買
        breakout = (close > bb["Upper"]) & (close.shift(1) <= bb["Upper"].shift(1))
        # 收盤價由上跌破中軌 → 賣 (退守中線)
        breakdown = (close < bb["Mid"]) & (close.shift(1) >= bb["Mid"].shift(1))

        signals[breakout] = Signal.BUY
        signals[breakdown] = Signal.SELL
        return signals
