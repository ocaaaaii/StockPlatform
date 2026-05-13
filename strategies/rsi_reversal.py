"""RSI 超賣反彈策略。"""

from __future__ import annotations

import pandas as pd

from utils.indicators import TechnicalIndicators
from .base import Signal, Strategy, register


@register
class RSIReversalStrategy(Strategy):
    """RSI 由超賣區彈回 / 由超買區回落。

    Long signal :  RSI 由下穿越 oversold (例如從 28 → 32)
    Exit signal :  RSI 由上穿越 overbought (例如從 72 → 68 反向)
                   或 RSI 跌破中線 (50) — 訊號二選一，預設用前者
    """

    name = "RSI 超賣反彈"
    description = "RSI 跌入超賣後反彈進場，漲入超買後反轉出場。震盪盤表現較好。"
    param_schema = {
        "window":      {"type": "int", "default": 14, "min": 5,  "max": 30,
                        "help": "RSI 計算窗格"},
        "oversold":    {"type": "int", "default": 30, "min": 10, "max": 40,
                        "help": "超賣門檻"},
        "overbought":  {"type": "int", "default": 70, "min": 60, "max": 90,
                        "help": "超買門檻"},
    }

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.params["window"])
        oversold = float(self.params["oversold"])
        overbought = float(self.params["overbought"])

        rsi = TechnicalIndicators.rsi(df["Close"], window=window)

        signals = pd.Series(Signal.HOLD, index=df.index, dtype="int64")
        # RSI 由超賣往上彈出
        buy = (rsi > oversold) & (rsi.shift(1) <= oversold)
        # RSI 由超買往下回落
        sell = (rsi < overbought) & (rsi.shift(1) >= overbought)

        signals[buy] = Signal.BUY
        signals[sell] = Signal.SELL
        return signals
