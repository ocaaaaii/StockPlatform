"""
全市場代號表抓取
================
資料來源：
    上市 (TWSE):
        https://openapi.twse.com.tw/v1/opendata/t187ap03_L
        欄位：出表日期 / 公司代號 / 公司名稱 / 公司簡稱 / 產業別 / ...

    上櫃 (TPEx):
        https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O
        欄位類似上市

備援端點 (證交所行情中心)：
    https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_AVG_ALL
    https://openapi.twse.com.tw/v1/opendata/t187ap04_L  (產業別代號)
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

import requests


HEADERS = {
    "User-Agent": "Mozilla/5.0 stock-research-tool/1.0",
    "Accept": "application/json",
}

TWSE_URL = "https://openapi.twse.com.tw/v1/opendata/t187ap03_L"
TPEX_URL = "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O"

# 備援：證交所「上市公司基本資料」(較穩，欄位簡單)
TWSE_FALLBACK = "https://openapi.twse.com.tw/v1/opendata/t187ap04_L"


@dataclass
class StockInfo:
    code: str
    name: str
    industry: Optional[str] = None
    market: str = "TWSE"


def _safe_get(url: str, timeout: int = 30):
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        if r.status_code != 200:
            return None
        return r.json()
    except Exception:
        return None


def _pick(item: dict, *keys: str) -> Optional[str]:
    """從 dict 找第一個非空的值，欄位名稱可能因 API 而異。"""
    for k in keys:
        v = item.get(k)
        if v and str(v).strip():
            return str(v).strip()
    return None


def fetch_listed() -> list[StockInfo]:
    """撈上市公司清單。"""
    data = _safe_get(TWSE_URL)
    out: list[StockInfo] = []

    if data:
        for item in data:
            code = _pick(item, "公司代號", "證券代號")
            name = _pick(item, "公司簡稱", "公司名稱", "證券名稱")
            industry = _pick(item, "產業別", "產業類別")
            if code and name:
                out.append(StockInfo(code=code, name=name,
                                     industry=industry, market="TWSE"))

    # 備援
    if not out:
        data = _safe_get(TWSE_FALLBACK)
        if data:
            for item in data:
                code = _pick(item, "公司代號", "證券代號")
                name = _pick(item, "公司簡稱", "公司名稱")
                industry = _pick(item, "產業別")
                if code and name:
                    out.append(StockInfo(code=code, name=name,
                                         industry=industry, market="TWSE"))
    return out


def fetch_otc() -> list[StockInfo]:
    """撈上櫃公司清單。"""
    data = _safe_get(TPEX_URL)
    out: list[StockInfo] = []
    if not data:
        return out

    for item in data:
        code = _pick(item, "SecuritiesCompanyCode", "公司代號", "證券代號")
        name = _pick(item, "CompanyAbbreviation", "公司簡稱", "公司名稱")
        industry = _pick(item, "Industry", "產業別")
        if code and name:
            out.append(StockInfo(code=code, name=name,
                                 industry=industry, market="TPEX"))
    return out


class MarketRegistry:
    """全市場代號表的高層 API。"""

    @staticmethod
    def fetch_all() -> list[StockInfo]:
        """一次撈上市 + 上櫃。"""
        return fetch_listed() + fetch_otc()

    @staticmethod
    def refresh_db(conn) -> dict:
        """撈最新清單 → 寫入 stocks_master。回傳統計。"""
        from storage.repository import MasterRepo, StockMaster

        repo = MasterRepo(conn)
        listed = fetch_listed()
        otc = fetch_otc()

        for s in listed:
            repo.upsert(StockMaster(
                code=s.code, name=s.name,
                industry=s.industry, market="TWSE",
            ))
        for s in otc:
            repo.upsert(StockMaster(
                code=s.code, name=s.name,
                industry=s.industry, market="TPEX",
            ))
        conn.commit()
        return {
            "listed": len(listed),
            "otc": len(otc),
            "total": len(listed) + len(otc),
        }
