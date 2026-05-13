"""
估值 / 獲利指標 (P/E, P/B, ROE, 殖利率)
========================================
透過 yfinance.Ticker.info 取得。台股代碼自動加 .TW / .TWO。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import yfinance as yf


@dataclass
class ValuationSnapshot:
    code: str
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    roe: Optional[float] = None
    roa: Optional[float] = None
    dividend_yield: Optional[float] = None
    eps_ttm: Optional[float] = None
    book_value: Optional[float] = None
    market_cap: Optional[float] = None


class ValuationFetcher:
    """從 yfinance 撈估值 / 獲利指標。"""

    @staticmethod
    def _normalize(code: str) -> str:
        code = code.strip().upper()
        if "." in code:
            return code
        if code.isdigit():
            return f"{code}.TW"
        return code

    @staticmethod
    def _safe_float(v) -> Optional[float]:
        try:
            if v is None:
                return None
            f = float(v)
            if f != f:  # NaN
                return None
            return f
        except (TypeError, ValueError):
            return None

    @classmethod
    def fetch(cls, code: str) -> Optional[ValuationSnapshot]:
        """抓取單一個股的估值快照 (best-effort)。"""
        symbol = cls._normalize(code)
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info or {}
        except Exception:
            return None

        if not info or "regularMarketPrice" not in info and "currentPrice" not in info:
            # 真的沒抓到時 yfinance 會回空 dict
            pass

        return ValuationSnapshot(
            code=code,
            pe_ratio=cls._safe_float(info.get("trailingPE") or info.get("forwardPE")),
            pb_ratio=cls._safe_float(info.get("priceToBook")),
            roe=cls._safe_float(info.get("returnOnEquity")) and
                cls._safe_float(info.get("returnOnEquity")) * 100,
            roa=cls._safe_float(info.get("returnOnAssets")) and
                cls._safe_float(info.get("returnOnAssets")) * 100,
            dividend_yield=cls._safe_float(info.get("dividendYield")) and
                           cls._safe_float(info.get("dividendYield")) * 100,
            eps_ttm=cls._safe_float(info.get("trailingEps")),
            book_value=cls._safe_float(info.get("bookValue")),
            market_cap=cls._safe_float(info.get("marketCap")),
        )
