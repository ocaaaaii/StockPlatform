"""
FundamentalsFetcher：整合三個子模組的高層 API
=============================================
"""

from __future__ import annotations

from typing import Optional

from .valuation import ValuationFetcher, ValuationSnapshot
from .revenue import MonthlyRevenueFetcher, RevenueRow
from .earnings import QuarterlyEarningsFetcher, QuarterlyEarning


class FundamentalsFetcher:
    """基本面資料一站式取得。"""

    def valuation_snapshot(self, code: str) -> Optional[ValuationSnapshot]:
        return ValuationFetcher.fetch(code)

    def monthly_revenue(self, code: str) -> Optional[RevenueRow]:
        return MonthlyRevenueFetcher.fetch_one(code)

    def monthly_revenue_all(self) -> dict:
        """一次抓全市場，給每日更新腳本用。"""
        return MonthlyRevenueFetcher.fetch_all()

    def quarterly_earnings(self, code: str, limit: int = 8) -> list[QuarterlyEarning]:
        return QuarterlyEarningsFetcher.fetch(code, limit=limit)
