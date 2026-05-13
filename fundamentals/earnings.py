"""
季報 EPS / 毛利率 (yfinance)
============================
yfinance.Ticker.quarterly_financials 與 .quarterly_earnings 提供季報資料。
台股部分可能不完整，best-effort 抓取。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd
import yfinance as yf


@dataclass
class QuarterlyEarning:
    code: str
    period: str               # 'YYYY-Qn'
    eps: Optional[float] = None
    revenue: Optional[float] = None
    gross_margin: Optional[float] = None
    op_margin: Optional[float] = None
    net_margin: Optional[float] = None
    revenue_yoy_pct: Optional[float] = None


class QuarterlyEarningsFetcher:
    """從 yfinance 撈季報資料。"""

    @staticmethod
    def _normalize(code: str) -> str:
        code = code.strip().upper()
        if "." in code:
            return code
        if code.isdigit():
            return f"{code}.TW"
        return code

    @staticmethod
    def _to_period(date) -> str:
        """pandas Timestamp → 'YYYY-Qn'"""
        ts = pd.Timestamp(date)
        return f"{ts.year}-Q{(ts.month - 1) // 3 + 1}"

    @classmethod
    def fetch(cls, code: str, limit: int = 8) -> list[QuarterlyEarning]:
        """抓最近 N 季的 EPS / 毛利率。"""
        symbol = cls._normalize(code)
        try:
            ticker = yf.Ticker(symbol)
            qf = ticker.quarterly_financials  # DataFrame，columns=季別
        except Exception:
            return []

        if qf is None or qf.empty:
            return []

        # qf rows: Total Revenue / Cost Of Revenue / Gross Profit / Operating Income / Net Income
        out: list[QuarterlyEarning] = []
        cols = list(qf.columns)[:limit]  # 最近 N 季
        for col in cols:
            try:
                rev = qf.at["Total Revenue", col] if "Total Revenue" in qf.index else None
                gp = qf.at["Gross Profit", col] if "Gross Profit" in qf.index else None
                op = qf.at["Operating Income", col] if "Operating Income" in qf.index else None
                ni = qf.at["Net Income", col] if "Net Income" in qf.index else None

                gm = (float(gp) / float(rev) * 100) if rev and gp and float(rev) != 0 else None
                opm = (float(op) / float(rev) * 100) if rev and op and float(rev) != 0 else None
                nm = (float(ni) / float(rev) * 100) if rev and ni and float(rev) != 0 else None

                out.append(QuarterlyEarning(
                    code=code,
                    period=cls._to_period(col),
                    revenue=float(rev) if rev else None,
                    gross_margin=round(gm, 2) if gm else None,
                    op_margin=round(opm, 2) if opm else None,
                    net_margin=round(nm, 2) if nm else None,
                ))
            except Exception:
                continue

        return out
