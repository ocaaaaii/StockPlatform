"""策略模組 - Phase 2

所有策略繼承 base.Strategy，提供統一介面：
    strat = MACrossStrategy(short=5, long=20)
    signals = strat.generate_signals(df)   # Series of {1, 0, -1}
"""
from .base import Strategy, Signal, STRATEGY_REGISTRY
from .ma_cross import MACrossStrategy
from .rsi_reversal import RSIReversalStrategy
from .bollinger_break import BollingerBreakoutStrategy
from .macd_cross import MACDCrossStrategy

__all__ = [
    "Strategy",
    "Signal",
    "STRATEGY_REGISTRY",
    "MACrossStrategy",
    "RSIReversalStrategy",
    "BollingerBreakoutStrategy",
    "MACDCrossStrategy",
]
