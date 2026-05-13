"""回測模組 - Phase 2

用法:
    from backtest import BacktestEngine, BacktestResult, performance_metrics

    engine = BacktestEngine(initial_cash=1_000_000)
    result = engine.run(price_df, signals)
    metrics = performance_metrics(result)
"""

from .engine import BacktestEngine, BacktestResult, Trade
from .metrics import performance_metrics, PerformanceReport

__all__ = [
    "BacktestEngine",
    "BacktestResult",
    "Trade",
    "performance_metrics",
    "PerformanceReport",
]
