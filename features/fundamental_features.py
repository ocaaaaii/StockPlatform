"""
基本面特徵
==========
從 SQLite 讀基本面快照 / 月營收，產生機器學習特徵欄：
    - pe_ratio            本益比
    - pb_ratio            股價淨值比
    - roe / dividend_yield
    - revenue_yoy         最新月營收 YoY%
    - revenue_mom         月增率
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd


class FundamentalFeatures:
    """從 SQLite 撈基本面特徵。"""

    @staticmethod
    def enrich(features: pd.DataFrame, code: str, conn=None) -> pd.DataFrame:
        new_cols = [
            "pe_ratio", "pb_ratio", "roe", "dividend_yield",
            "revenue_yoy", "revenue_mom",
        ]
        out = features.copy()
        for c in new_cols:
            if c not in out.columns:
                out[c] = np.nan

        if conn is None:
            return out

        # 取最新基本面快照 (跨日填充)
        try:
            row = conn.execute(
                "SELECT pe_ratio, pb_ratio, roe, dividend_yield "
                "FROM fundamentals WHERE code = ? ORDER BY snapshot_date DESC LIMIT 1",
                (code,)
            ).fetchone()
        except Exception:
            row = None

        if row:
            d = dict(row)
            # 全部 row 都填同個快照 (靜態特徵)
            for k, v in d.items():
                if k in out.columns and v is not None:
                    out[k] = float(v)

        # 月營收：找最新一筆
        try:
            rev = conn.execute(
                "SELECT yoy_pct, mom_pct FROM monthly_revenue "
                "WHERE code = ? ORDER BY period DESC LIMIT 1",
                (code,)
            ).fetchone()
        except Exception:
            rev = None

        if rev:
            d = dict(rev)
            if d.get("yoy_pct") is not None:
                out["revenue_yoy"] = float(d["yoy_pct"])
            if d.get("mom_pct") is not None:
                out["revenue_mom"] = float(d["mom_pct"])

        return out
