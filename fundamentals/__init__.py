"""基本面模組 - Phase 5

用法:
    from fundamentals import FundamentalsFetcher
    f = FundamentalsFetcher()
    snap = f.valuation_snapshot("2330")     # P/E, P/B, ROE etc
    rev = f.monthly_revenue("2330")         # 月營收
    eps = f.quarterly_earnings("2330")      # 季報 EPS
"""
from .valuation import ValuationFetcher
from .revenue import MonthlyRevenueFetcher
from .earnings import QuarterlyEarningsFetcher
from .base import FundamentalsFetcher

__all__ = [
    "FundamentalsFetcher",
    "ValuationFetcher",
    "MonthlyRevenueFetcher",
    "QuarterlyEarningsFetcher",
]
