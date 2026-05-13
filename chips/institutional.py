"""
三大法人買賣超 (TWSE 公開 API)
==============================
端點:
    https://www.twse.com.tw/rwd/zh/fund/T86?date=YYYYMMDD&selectType=ALLBUT0999&response=json

回傳 fields 包含 (順序固定)：
    證券代號, 證券名稱, 外陸資買進股數(不含外資自營商),
    外陸資賣出股數(不含外資自營商), 外陸資買賣超股數(不含外資自營商),
    外資自營商買進股數, 外資自營商賣出股數, 外資自營商買賣超股數,
    投信買進股數, 投信賣出股數, 投信買賣超股數,
    自營商買賣超股數, 自營商買進股數(自行買賣), 自營商賣出股數(自行買賣), 自營商買賣超股數(自行買賣),
    自營商買進股數(避險), 自營商賣出股數(避險), 自營商買賣超股數(避險),
    三大法人買賣超股數
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import requests


@dataclass
class InstitutionalRow:
    code: str
    trade_date: str           # ISO YYYY-MM-DD
    foreign_net: Optional[float]
    inv_trust_net: Optional[float]
    dealer_net: Optional[float]
    total_net: Optional[float]


class InstitutionalFetcher:
    """每日三大法人買賣超 (全市場一次撈)。"""

    URL = "https://www.twse.com.tw/rwd/zh/fund/T86"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 stock-research-tool/1.0",
        "Accept": "application/json",
    }

    @staticmethod
    def _safe_int(s) -> Optional[float]:
        if s is None or s == "":
            return None
        try:
            return float(str(s).replace(",", ""))
        except (ValueError, TypeError):
            return None

    @classmethod
    def fetch_date(cls, date_yyyymmdd: str) -> dict[str, InstitutionalRow]:
        """抓取指定日期全市場的三大法人。
        date 格式：YYYYMMDD (西元)
        """
        params = {
            "date": date_yyyymmdd,
            "selectType": "ALLBUT0999",
            "response": "json",
        }
        try:
            r = requests.get(cls.URL, params=params, headers=cls.HEADERS, timeout=30)
            if r.status_code != 200:
                return {}
            data = r.json()
        except Exception:
            return {}

        if data.get("stat") != "OK":
            return {}

        rows = data.get("data", []) or []
        fields = data.get("fields", []) or []
        # 找關鍵欄位索引
        def idx_of(*names):
            for n in names:
                if n in fields:
                    return fields.index(n)
            return -1

        i_code = idx_of("證券代號")
        i_foreign = idx_of("外陸資買賣超股數(不含外資自營商)", "外陸資買賣超股數")
        i_inv = idx_of("投信買賣超股數")
        i_dealer = idx_of("自營商買賣超股數")
        i_total = idx_of("三大法人買賣超股數")

        # 轉成 ISO 日期
        iso = f"{date_yyyymmdd[:4]}-{date_yyyymmdd[4:6]}-{date_yyyymmdd[6:8]}"

        out: dict[str, InstitutionalRow] = {}
        for row in rows:
            if i_code < 0 or i_code >= len(row):
                continue
            code = str(row[i_code]).strip()
            out[code] = InstitutionalRow(
                code=code,
                trade_date=iso,
                foreign_net=cls._safe_int(row[i_foreign]) if i_foreign >= 0 else None,
                inv_trust_net=cls._safe_int(row[i_inv]) if i_inv >= 0 else None,
                dealer_net=cls._safe_int(row[i_dealer]) if i_dealer >= 0 else None,
                total_net=cls._safe_int(row[i_total]) if i_total >= 0 else None,
            )
        return out
