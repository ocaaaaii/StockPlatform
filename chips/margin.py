"""
融資融券餘額 (TWSE 公開 API)
=============================
端點:
    https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN?date=YYYYMMDD&selectType=ALL&response=json
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import requests


@dataclass
class MarginRow:
    code: str
    trade_date: str
    margin_used: Optional[float]
    margin_chg: Optional[float]
    short_used: Optional[float]
    short_chg: Optional[float]
    margin_short_ratio: Optional[float]


class MarginFetcher:
    """融資融券每日餘額 (全市場一次撈)。"""

    URL = "https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN"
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
    def fetch_date(cls, date_yyyymmdd: str) -> dict[str, MarginRow]:
        params = {
            "date": date_yyyymmdd,
            "selectType": "ALL",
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

        # tables[1] 是個股部分
        tables = data.get("tables") or []
        if len(tables) < 2:
            # 舊版 schema：data["data"]
            rows = data.get("data", []) or []
            fields = data.get("fields", []) or []
        else:
            rows = tables[1].get("data", [])
            fields = tables[1].get("fields", [])

        def idx_of(*names):
            for n in names:
                if n in fields:
                    return fields.index(n)
            return -1

        i_code = idx_of("股票代號", "證券代號")
        i_mg_buy = idx_of("融資-買進")
        i_mg_sell = idx_of("融資-賣出")
        i_mg_last = idx_of("融資-今日餘額", "融資-本日餘額")
        i_mg_prev = idx_of("融資-前日餘額")
        i_sh_buy = idx_of("融券-買進")
        i_sh_sell = idx_of("融券-賣出")
        i_sh_last = idx_of("融券-今日餘額", "融券-本日餘額")
        i_sh_prev = idx_of("融券-前日餘額")

        iso = f"{date_yyyymmdd[:4]}-{date_yyyymmdd[4:6]}-{date_yyyymmdd[6:8]}"
        out: dict[str, MarginRow] = {}
        for row in rows:
            if i_code < 0 or i_code >= len(row):
                continue
            code = str(row[i_code]).strip()
            mg_used = cls._safe_int(row[i_mg_last]) if i_mg_last >= 0 else None
            mg_prev = cls._safe_int(row[i_mg_prev]) if i_mg_prev >= 0 else None
            sh_used = cls._safe_int(row[i_sh_last]) if i_sh_last >= 0 else None
            sh_prev = cls._safe_int(row[i_sh_prev]) if i_sh_prev >= 0 else None

            mg_chg = (mg_used - mg_prev) if (mg_used is not None and mg_prev is not None) else None
            sh_chg = (sh_used - sh_prev) if (sh_used is not None and sh_prev is not None) else None
            ratio = (sh_used / mg_used * 100) if (mg_used and sh_used and mg_used > 0) else None

            out[code] = MarginRow(
                code=code,
                trade_date=iso,
                margin_used=mg_used,
                margin_chg=mg_chg,
                short_used=sh_used,
                short_chg=sh_chg,
                margin_short_ratio=ratio,
            )
        return out
