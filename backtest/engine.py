"""
回測引擎 (BacktestEngine)
==========================
事件序列式回測：依訊號買進 / 賣出，含台股交易成本。

簡化假設：
    1. 一次只持有一檔，全進全出 (all-in / all-out)
    2. 訊號日「次日開盤」以 Open 成交，避免使用未來資料
    3. 整數張 / 整股可選 (預設整股)
    4. 不考慮滑價 (可後續擴充)

台股交易成本 (預設值)：
    * 買進：手續費 0.1425% (券商可打折，這裡可調)
    * 賣出：手續費 0.1425% + 證交稅 0.3%
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd


# ---------------------------------------------------------------
# 交易紀錄
# ---------------------------------------------------------------
@dataclass
class Trade:
    """一次「進場 + 出場」的成對紀錄。"""
    entry_date: pd.Timestamp
    entry_price: float
    exit_date: Optional[pd.Timestamp]
    exit_price: Optional[float]
    shares: int
    pnl: float = 0.0          # 含手續費後實際損益 (TWD)
    return_pct: float = 0.0   # 含手續費後報酬率 (%)
    holding_days: int = 0

    @property
    def is_closed(self) -> bool:
        return self.exit_date is not None


# ---------------------------------------------------------------
# 回測結果容器
# ---------------------------------------------------------------
@dataclass
class BacktestResult:
    equity: pd.Series              # 每日總資產 (現金 + 持股市值)
    cash: pd.Series                # 每日現金
    position: pd.Series            # 每日持股數
    trades: list[Trade] = field(default_factory=list)
    buy_hold_equity: Optional[pd.Series] = None   # 對照組：買入持有
    initial_cash: float = 0.0

    @property
    def final_equity(self) -> float:
        return float(self.equity.iloc[-1])

    @property
    def total_return_pct(self) -> float:
        return (self.final_equity / self.initial_cash - 1) * 100 if self.initial_cash else 0.0


# ---------------------------------------------------------------
# 引擎
# ---------------------------------------------------------------
class BacktestEngine:
    """事件序列式回測引擎。"""

    def __init__(
        self,
        initial_cash: float = 1_000_000,
        commission: float = 0.001425,     # 0.1425%
        tax: float = 0.003,               # 0.3% (賣出)
        commission_discount: float = 1.0, # 1.0 = 不打折；0.5 = 五折
        execute_on: str = "next_open",    # "next_open" 或 "close"
        round_lot: bool = False,          # True = 整張 (1000 股)，False = 整股
    ) -> None:
        self.initial_cash = float(initial_cash)
        self.commission = commission * commission_discount
        self.tax = tax
        self.execute_on = execute_on
        self.lot_size = 1000 if round_lot else 1

    # ------------------------------------------------------------------
    # 主入口
    # ------------------------------------------------------------------
    def run(self, df: pd.DataFrame, signals: pd.Series) -> BacktestResult:
        """執行回測。

        Args:
            df:      OHLCV DataFrame，index 為日期
            signals: index 對齊 df 的訊號序列 (1 / 0 / -1)
        Returns:
            BacktestResult
        """
        if not df.index.equals(signals.index):
            signals = signals.reindex(df.index, fill_value=0)

        # 取「進場使用的價格」: 通常為訊號日的下一根開盤
        if self.execute_on == "next_open":
            exec_price = df["Open"].shift(-1)
        else:  # close
            exec_price = df["Close"]

        cash = self.initial_cash
        shares = 0
        cash_curve: list[float] = []
        pos_curve: list[int] = []
        equity_curve: list[float] = []
        trades: list[Trade] = []
        open_trade: Optional[Trade] = None

        # 用 iterrows 雖然慢但邏輯清晰；資料量大可改向量化
        for i, (date, row) in enumerate(df.iterrows()):
            sig = int(signals.iat[i])
            price = exec_price.iat[i]
            today_close = float(row["Close"])

            # 跳過最後一根 (沒有「明日開盤」可成交)
            executable = pd.notna(price)

            # ---- 處理訊號 ----
            if executable and sig == 1 and shares == 0:
                # 進場買
                buy_price = float(price)
                # 全押：依 lot_size 取整
                max_shares = int(cash // (buy_price * (1 + self.commission)))
                max_shares = (max_shares // self.lot_size) * self.lot_size
                if max_shares > 0:
                    cost = buy_price * max_shares
                    fee = cost * self.commission
                    cash -= (cost + fee)
                    shares = max_shares
                    open_trade = Trade(
                        entry_date=date,
                        entry_price=buy_price,
                        exit_date=None,
                        exit_price=None,
                        shares=shares,
                    )

            elif executable and sig == -1 and shares > 0:
                # 出場賣
                sell_price = float(price)
                proceeds = sell_price * shares
                fee = proceeds * self.commission
                tax = proceeds * self.tax
                cash += (proceeds - fee - tax)

                if open_trade is not None:
                    entry_cost = open_trade.entry_price * shares * (1 + self.commission)
                    exit_net = proceeds - fee - tax
                    pnl = exit_net - entry_cost
                    open_trade.exit_date = date
                    open_trade.exit_price = sell_price
                    open_trade.pnl = pnl
                    open_trade.return_pct = pnl / entry_cost * 100 if entry_cost else 0.0
                    open_trade.holding_days = (date - open_trade.entry_date).days
                    trades.append(open_trade)
                    open_trade = None
                shares = 0

            # ---- 紀錄當日權益 (以收盤計市值) ----
            equity = cash + shares * today_close
            cash_curve.append(cash)
            pos_curve.append(shares)
            equity_curve.append(equity)

        # 若回測結束仍有未平倉，視為最後一日收盤強制平倉 (僅紀錄，不再扣費)
        if open_trade is not None and shares > 0:
            last_date = df.index[-1]
            last_price = float(df["Close"].iat[-1])
            entry_cost = open_trade.entry_price * shares * (1 + self.commission)
            exit_value = last_price * shares
            pnl = exit_value - entry_cost
            open_trade.exit_date = last_date
            open_trade.exit_price = last_price
            open_trade.pnl = pnl
            open_trade.return_pct = pnl / entry_cost * 100 if entry_cost else 0.0
            open_trade.holding_days = (last_date - open_trade.entry_date).days
            open_trade_marker = open_trade
            open_trade_marker.exit_date = last_date  # 標註強平
            trades.append(open_trade)

        result = BacktestResult(
            equity=pd.Series(equity_curve, index=df.index, name="equity"),
            cash=pd.Series(cash_curve, index=df.index, name="cash"),
            position=pd.Series(pos_curve, index=df.index, name="position"),
            trades=trades,
            initial_cash=self.initial_cash,
        )

        # 對照組：買入並持有
        first_close = float(df["Close"].iat[0])
        bh_shares = int((self.initial_cash // (first_close * (1 + self.commission)))
                        // self.lot_size) * self.lot_size
        bh_cost = first_close * bh_shares * (1 + self.commission)
        bh_cash = self.initial_cash - bh_cost
        result.buy_hold_equity = bh_cash + df["Close"] * bh_shares
        result.buy_hold_equity.name = "buy_hold"

        return result
