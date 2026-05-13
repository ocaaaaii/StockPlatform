"""
台股資料抓取模組 (Phase 1)
---------------------------
封裝 yfinance 對台灣股市的呼叫，處理：
  1. 代號自動加上 .TW / .TWO 後綴
  2. 上市 / 上櫃自動 fallback
  3. Streamlit cache 加速重複查詢

用法:
    fetcher = TWStockFetcher()
    df = fetcher.history("2330", period="6mo")
    info = fetcher.info("2330")
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

import pandas as pd
import streamlit as st
import yfinance as yf


# ---------------------------------------------------------------
# 內建台股常用名稱對照 (可後續改成 CSV / DB)
# ---------------------------------------------------------------
TW_STOCK_NAMES: dict[str, str] = {
    "2330": "台積電",
    "2317": "鴻海",
    "2454": "聯發科",
    "2308": "台達電",
    "2382": "廣達",
    "2881": "富邦金",
    "2882": "國泰金",
    "2891": "中信金",
    "2412": "中華電",
    "3008": "大立光",
    "3017": "奇鋐",
    "3231": "緯創",
    "3711": "日月光投控",
    "3034": "聯詠",
    "2603": "長榮",
    "2609": "陽明",
    "1101": "台泥",
    "1216": "統一",
    "1303": "南亞",
    "1301": "台塑",
    "6505": "台塑化",
    "2002": "中鋼",
    "0050": "元大台灣50",
    "0056": "元大高股息",
    "00878": "國泰永續高股息",
    "00919": "群益台灣精選高息",
}


@dataclass
class StockSnapshot:
    """單一股票的即時快照。"""
    symbol: str
    name: str
    last_price: float
    prev_close: float
    change: float
    change_pct: float
    volume: int
    currency: str


class TWStockFetcher:
    """台股 yfinance 包裝器。"""

    LISTED_SUFFIX = ".TW"   # 上市
    OTC_SUFFIX = ".TWO"     # 上櫃

    # ------------------------------------------------------------------
    # Symbol 正規化
    # ------------------------------------------------------------------
    @classmethod
    def normalize(cls, code: str) -> str:
        """把使用者輸入轉成 yfinance 可接受的格式。

        Examples:
            "2330"      -> "2330.TW"
            "2330.TW"   -> "2330.TW"
            "6488.TWO"  -> "6488.TWO"
            "AAPL"      -> "AAPL"  (非全數字保留原樣)
        """
        code = code.strip().upper()
        if "." in code:
            return code
        # 全數字 → 預設為上市
        if code.isdigit():
            return f"{code}{cls.LISTED_SUFFIX}"
        return code

    @classmethod
    def name_of(cls, code: str) -> str:
        """嘗試取得中文簡稱：先查 SQLite master，再查內建表，最後回原代號。"""
        bare = code.replace(cls.LISTED_SUFFIX, "").replace(cls.OTC_SUFFIX, "")

        # 1) 優先查 stocks_master (全市場代號表)
        try:
            from storage import get_db, MasterRepo
            db = get_db()
            name = MasterRepo(db).name_of(bare)
            if name:
                return name
        except Exception:
            pass

        # 2) Fallback 到內建小表
        return TW_STOCK_NAMES.get(bare, bare)

    @classmethod
    def search(cls, query: str, limit: int = 20):
        """模糊搜尋：輸入「台積」或「2330」都能找到台積電。
        回傳 list of (code, name, industry, market) tuples。
        """
        try:
            from storage import get_db, MasterRepo
            db = get_db()
            results = MasterRepo(db).search(query, limit=limit)
            return [(s.code, s.name, s.industry or "", s.market) for s in results]
        except Exception:
            # 沒 DB 就在內建表搜尋
            q = query.upper()
            out = []
            for c, name in TW_STOCK_NAMES.items():
                if q in c or q in name.upper():
                    out.append((c, name, "", "TWSE"))
                    if len(out) >= limit:
                        break
            return out

    # ------------------------------------------------------------------
    # 歷史價量
    # ------------------------------------------------------------------
    @staticmethod
    @st.cache_data(ttl=300, show_spinner=False)
    def _cached_history(symbol: str, period: str, interval: str) -> pd.DataFrame:
        """Streamlit 快取層 (5 分鐘 TTL)。"""
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period, interval=interval, auto_adjust=False)
        return df

    def history(
        self,
        code: str,
        period: str = "6mo",
        interval: str = "1d",
        try_otc_fallback: bool = True,
    ) -> pd.DataFrame:
        """抓取歷史 K 線。

        Args:
            code:      股票代號 (e.g. "2330")
            period:    yfinance period (1mo, 3mo, 6mo, 1y, 2y, 5y, max)
            interval:  1d / 1wk / 1mo
            try_otc_fallback: 上市抓不到時自動嘗試上櫃
        """
        symbol = self.normalize(code)
        df = self._cached_history(symbol, period, interval)

        if df.empty and try_otc_fallback and symbol.endswith(self.LISTED_SUFFIX):
            otc_symbol = symbol.replace(self.LISTED_SUFFIX, self.OTC_SUFFIX)
            df = self._cached_history(otc_symbol, period, interval)
            symbol = otc_symbol

        if not df.empty:
            df.attrs["symbol"] = symbol
            df.attrs["name"] = self.name_of(symbol)
        return df

    # ------------------------------------------------------------------
    # 即時快照
    # ------------------------------------------------------------------
    def snapshot(self, code: str) -> Optional[StockSnapshot]:
        """回傳當前報價快照，使用近兩日資料計算漲跌。"""
        df = self.history(code, period="5d", interval="1d")
        if df.empty or len(df) < 1:
            return None

        last = df["Close"].iloc[-1]
        prev = df["Close"].iloc[-2] if len(df) >= 2 else last
        change = float(last - prev)
        change_pct = float(change / prev * 100) if prev else 0.0

        symbol = df.attrs.get("symbol", self.normalize(code))
        return StockSnapshot(
            symbol=symbol,
            name=self.name_of(symbol),
            last_price=float(last),
            prev_close=float(prev),
            change=change,
            change_pct=change_pct,
            volume=int(df["Volume"].iloc[-1]),
            currency="TWD",
        )

    # ------------------------------------------------------------------
    # 批次快照 (給 watchlist 用)
    # ------------------------------------------------------------------
    def snapshots(self, codes: list[str]) -> list[StockSnapshot]:
        results: list[StockSnapshot] = []
        for c in codes:
            try:
                snap = self.snapshot(c)
                if snap:
                    results.append(snap)
            except Exception:
                # 單檔失敗不影響其他
                continue
            time.sleep(0.05)  # 避免 yfinance 被頻控
        return results
