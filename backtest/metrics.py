"""
績效指標
========
給回測結果計算常見績效指標：
    * 總報酬 / 年化報酬
    * 年化波動率
    * Sharpe Ratio
    * 最大回檔 (MDD) 與回檔期間
    * 勝率 / 平均盈虧比 / Profit Factor
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Optional

import numpy as np
import pandas as pd

from .engine import BacktestResult


TRADING_DAYS_PER_YEAR = 252


@dataclass
class PerformanceReport:
    total_return_pct: float
    annual_return_pct: float
    annual_volatility_pct: float
    sharpe_ratio: float
    max_drawdown_pct: float
    mdd_peak_date: Optional[pd.Timestamp]
    mdd_trough_date: Optional[pd.Timestamp]
    num_trades: int
    win_rate_pct: float
    avg_win_pct: float
    avg_loss_pct: float
    profit_factor: float
    buy_hold_return_pct: Optional[float] = None
    excess_return_pct: Optional[float] = None  # 策略 vs 買入持有

    def to_dict(self) -> dict:
        d = asdict(self)
        # Timestamp 轉字串方便顯示
        for k in ("mdd_peak_date", "mdd_trough_date"):
            if d[k] is not None:
                d[k] = pd.Timestamp(d[k]).strftime("%Y-%m-%d")
        return d


def _annualize_return(equity: pd.Series, periods_per_year: int = TRADING_DAYS_PER_YEAR) -> float:
    if len(equity) < 2 or equity.iloc[0] == 0:
        return 0.0
    total_periods = len(equity)
    total_return = equity.iloc[-1] / equity.iloc[0]
    if total_return <= 0:
        return -100.0
    years = total_periods / periods_per_year
    if years <= 0:
        return 0.0
    return (total_return ** (1 / years) - 1) * 100


def _annual_volatility(returns: pd.Series, periods_per_year: int = TRADING_DAYS_PER_YEAR) -> float:
    if returns.std(ddof=0) == 0 or returns.empty:
        return 0.0
    return float(returns.std(ddof=0) * np.sqrt(periods_per_year) * 100)


def _sharpe(returns: pd.Series, risk_free: float = 0.0,
            periods_per_year: int = TRADING_DAYS_PER_YEAR) -> float:
    if returns.std(ddof=0) == 0 or returns.empty:
        return 0.0
    excess = returns - (risk_free / periods_per_year)
    return float(excess.mean() / returns.std(ddof=0) * np.sqrt(periods_per_year))


def _max_drawdown(equity: pd.Series) -> tuple[float, Optional[pd.Timestamp], Optional[pd.Timestamp]]:
    """傳回 (MDD%, 高峰日, 低谷日)。"""
    if equity.empty:
        return 0.0, None, None
    rolling_max = equity.cummax()
    drawdown = (equity - rolling_max) / rolling_max
    trough_idx = drawdown.idxmin()
    mdd = float(drawdown.min() * 100)
    # 對應高峰：trough 之前的最大值
    peak_idx = equity.loc[:trough_idx].idxmax()
    return mdd, peak_idx, trough_idx


def performance_metrics(result: BacktestResult, risk_free: float = 0.0) -> PerformanceReport:
    """從 BacktestResult 計算完整績效報告。"""
    equity = result.equity
    returns = equity.pct_change().dropna()

    total_return = (equity.iloc[-1] / equity.iloc[0] - 1) * 100 if len(equity) else 0.0
    annual_return = _annualize_return(equity)
    annual_vol = _annual_volatility(returns)
    sharpe = _sharpe(returns, risk_free=risk_free)
    mdd, peak, trough = _max_drawdown(equity)

    # 交易層級指標
    closed = [t for t in result.trades if t.is_closed]
    num_trades = len(closed)
    wins = [t for t in closed if t.pnl > 0]
    losses = [t for t in closed if t.pnl <= 0]
    win_rate = (len(wins) / num_trades * 100) if num_trades else 0.0
    avg_win = float(np.mean([t.return_pct for t in wins])) if wins else 0.0
    avg_loss = float(np.mean([t.return_pct for t in losses])) if losses else 0.0
    total_win_amt = sum(t.pnl for t in wins)
    total_loss_amt = abs(sum(t.pnl for t in losses))
    profit_factor = (total_win_amt / total_loss_amt) if total_loss_amt > 0 else float("inf") if total_win_amt > 0 else 0.0

    # 買入持有對照
    bh_return = None
    excess = None
    if result.buy_hold_equity is not None and len(result.buy_hold_equity) > 0:
        bh_return = (result.buy_hold_equity.iloc[-1] / result.buy_hold_equity.iloc[0] - 1) * 100
        excess = total_return - bh_return

    return PerformanceReport(
        total_return_pct=round(total_return, 2),
        annual_return_pct=round(annual_return, 2),
        annual_volatility_pct=round(annual_vol, 2),
        sharpe_ratio=round(sharpe, 3),
        max_drawdown_pct=round(mdd, 2),
        mdd_peak_date=peak,
        mdd_trough_date=trough,
        num_trades=num_trades,
        win_rate_pct=round(win_rate, 2),
        avg_win_pct=round(avg_win, 2),
        avg_loss_pct=round(avg_loss, 2),
        profit_factor=round(profit_factor, 2) if np.isfinite(profit_factor) else profit_factor,
        buy_hold_return_pct=round(bh_return, 2) if bh_return is not None else None,
        excess_return_pct=round(excess, 2) if excess is not None else None,
    )
