"""
月營收 (TWSE 公開資訊觀測站)
=============================
資料來源：
    TWSE OpenAPI - 上市上櫃公司月營業收入
    https://openapi.twse.com.tw/v1/opendata/t187ap05_L
    https://openapi.twse.com.tw/v1/opendata/t187ap05_O

回傳格式 (JSON list of dict)：
    {
        "出表日期": "1140513",
        "資料年月": "11404",
        "公司代號": "2330",
        "公司名稱": "台積電",
        "營業收入-當月營收": "...",
        "營業收入-上月營收": "...",
        "營業收入-去年當月營收": "...",
        "上月比較增減(%)": "...",
        "去年同月增減(%)": "...",
        "當月累計營收": "...",
        ...
    }
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

import requests


@dataclass
class RevenueRow:
    code: str
    period: str          # YYYY-MM
    revenue: Optional[float]
    yoy_pct: Optional[float]
    mom_pct: Optional[float]
    cumulative: Optional[float]
    cumulative_yoy_pct: Optional[float]


class MonthlyRevenueFetcher:
    """TWSE 月營收抓取器。"""

    URL_LISTED = "https://openapi.twse.com.tw/v1/opendata/t187ap05_L"   # 上市
    URL_OTC    = "https://openapi.twse.com.tw/v1/opendata/t187ap05_O"   # 上櫃

    HEADERS = {
        "User-Agent": "Mozilla/5.0 stock-research-tool/1.0",
        "Accept": "application/json",
    }

    @staticmethod
    def _safe_float(s) -> Optional[float]:
        if s is None or s == "":
            return None
        try:
            return float(str(s).replace(",", ""))
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _roc_to_period(roc_ym: str) -> Optional[str]:
        """民國 11404 → 西元 2025-04"""
        if not roc_ym or len(roc_ym) < 5:
            return None
        try:
            roc_year = int(roc_ym[:-2])
            month = int(roc_ym[-2:])
            return f"{roc_year + 1911:04d}-{month:02d}"
        except (ValueError, TypeError):
            return None

    @classmethod
    def fetch_all(cls) -> dict[str, RevenueRow]:
        """抓取「整月所有上市櫃公司」的月營收。
        回傳 dict[code] = RevenueRow。
        """
        results: dict[str, RevenueRow] = {}
        for url in (cls.URL_LISTED, cls.URL_OTC):
            try:
                r = requests.get(url, headers=cls.HEADERS, timeout=20)
                if r.status_code != 200:
                    continue
                data = r.json()
            except Exception:
                continue

            for item in data:
                code = item.get("公司代號", "")
                if not code:
                    continue
                period = cls._roc_to_period(item.get("資料年月", ""))
                if not period:
                    continue
                results[code] = RevenueRow(
                    code=code,
                    period=period,
                    revenue=cls._safe_float(item.get("營業收入-當月營收")),
                    yoy_pct=cls._safe_float(item.get("去年同月增減(%)")),
                    mom_pct=cls._safe_float(item.get("上月比較增減(%)")),
                    cumulative=cls._safe_float(item.get("當月累計營收")),
                    cumulative_yoy_pct=cls._safe_float(item.get("前期比較增減(%)")),
                )
        return results

    @classmethod
    def fetch_one(cls, code: str) -> Optional[RevenueRow]:
        """抓單一個股最新月營收。"""
        all_data = cls.fetch_all()
        return all_data.get(code)
